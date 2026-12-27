# Scheme: `exact` on Bytecoin (BCN), upfront flow

Status: draft, 28.11.2026, updated 24.12.2026. `bcn402.py` can also offer the common x402 method `transaction-proof`, see [SCHEME_BCN_TRANSACTION_PROOF.md](SCHEME_BCN_TRANSACTION_PROOF.md). Implemented by `bcn402.py` (resource server) and `bcn_fetch` in `bcnpay.py` (client). Tested on the BCN test network only.

## Summary

A way to pay for an HTTP resource in Bytecoin under x402 version 2. Bytecoin has no way for a server to pull a payment that the client signed in advance. So the client broadcasts an ordinary transaction itself and then proves it with a **sendproof**. The server checks the proof on one or more Bytecoin nodes, consumes it and only then serves the resource. This is the x402 `upfront` flow.

The server needs no wallet and no keys: a node checks the proof. Outsiders see a transaction on the chain, but not that it paid this server.

Typical use: an agent buys a batch of API calls, data, inference or a document; one transaction pays for 1 to `maxUnits` calls.

## Identifiers

| Field | Value |
| --- | --- |
| `scheme` | `exact` |
| `network` | `bytecoin:mainnet` or `bytecoin:testnet` (CAIP-2 style; no registered namespace yet) |
| `asset` | `BCN` (the native coin) |
| `amount` | price of one unit, atomic units as a decimal string (1 BCN = 100000000) |
| `payTo` | the server's BCN address |
| `extra.paymentFlow` | `upfront` (required) |

## PaymentRequirements (`accepts[]` entry)

```json
{
  "scheme": "exact",
  "network": "bytecoin:testnet",
  "amount": "50000000",
  "asset": "BCN",
  "payTo": "bcnZAn9eu5nY9yFhFsHN...",
  "maxTimeoutSeconds": 172800,
  "extra": {
    "paymentFlow": "upfront",
    "nonce": "3f1c...64 hex...",
    "issued": 1795891764,
    "salt": "9a0b1c2d3e4f50619a0b1c2d3e4f5061",
    "maxUnits": 100,
    "minConfirmations": 1
  }
}
```

- `nonce` = HMAC-SHA256(server secret, `bcn-x402-v1|network|payTo|amount|resource.url|issued|salt|maxUnits|minConfirmations`), hex. The server keeps no state for an unpaid offer: it recomputes the nonce from `accepted` and rejects any change to price, address or limits.
- `maxTimeoutSeconds` is how long the nonce stays valid. It is long (48 h by default) so that a payment can wait for a person's approval.
- `minConfirmations` is at least 1: nodes verify a sendproof only for a transaction already in a block.

## Paying

0. The client MUST NOT pay an offer whose `issued + maxTimeoutSeconds` is less than its safety margin away (bcn-pay: 30 minutes), and it must check this again if a person approves the payment later.
1. The client chooses `units` from 1 to `maxUnits` and sends `amount × units` atomic units to `payTo` in one transaction, with **Payment ID = `nonce`**.
2. It creates a sendproof for that transaction and `payTo` with **message = `nonce`** (walletd `create_sendproof`).
3. It sends `PAYMENT-SIGNATURE: base64(PaymentPayload)`:

```json
{
  "x402Version": 2,
  "resource": {"url": "https://api.example.org/demo/quote"},
  "accepted": { "...": "the accepts[] entry exactly as received" },
  "payload": {"transaction": "<64 hex tx hash>", "sendproof": "bcn1PRoof..."}
}
```

The same header is sent again for each further unit until the credit is used up.

## Verification and settlement (server)

The server MUST:

1. Recompute `nonce` from `accepted` and `resource.url`. Check the deadline against the server's **own** offer lifetime plus a grace period for a transaction still waiting for its block. `maxTimeoutSeconds` in the payload is not covered by the nonce, so the server must never trust it. A stored credit can still be used after the deadline.
2. Call `check_sendproof` on every configured node and require `quorum` identical answers: the same `transaction_hash` as `payload.transaction`, `address == payTo`, `message == nonce`, and `amount ≥ accepted.amount`.
   Also read the transaction with `get_raw_transaction` and refuse it unless its **Payment ID equals `nonce`**: the message in a sendproof is written by the payer when the proof is made, for any transaction of theirs, so the message alone does not tie the transaction to this offer. Refuse it unless `unlock_block_or_timestamp` is 0: a sendproof is valid for time-locked coins too, and does not mention the lock. Refuse a transaction whose `raw_transaction.version` is below 4: in old transactions the payer can repeat an output key, and the seller can spend only one of the copies.
3. Require `-depth ≥ minConfirmations`. A node answers error -202 while the transaction is still in the pool. That is `settlement_pending`, not a failure.
4. Settle by atomically recording the transaction with `units = min(maxUnits, floor(amount / accepted.amount))`, consuming one unit, and refusing the same transaction under any other nonce.
5. Serve the resource and return `PAYMENT-RESPONSE: base64(SettlementResponse)`.

```json
{"success": true, "transaction": "<tx hash>", "network": "bytecoin:testnet", "amount": "50000000",
 "extensions": {"bcn-credit": {"units": 10, "remaining": 9}}}
```

`payer` is left out (the field is optional in x402): the payer's address is not revealed by the protocol.

A unit is charged only for an answer. If the resource fails (5xx) or refuses the request (4xx), the unit goes back; a seller can charge for 4xx answers of a route with `charge_errors`. Every response carries `Cache-Control: no-store`, and a request with more than one `PAYMENT-SIGNATURE` header is refused with 400.

## Lost answers

The server supports the x402 extension `payment-identifier`. The client names each call with an `id` of 16 to 128 characters. If the answer is lost, it repeats the same request with the same `id` within `replay_hours` (24 h) and gets the stored answer with `"replayed": true` in `bcn-credit`, without using a unit. The `id` counts only together with the transaction it was paid with. The same `id` with another method, path, query, `Content-Type` or body gives 409, and so does a call that is still running (with `Retry-After`).

## Errors

| Case | HTTP | Response |
| --- | --- | --- |
| No payment | 402 | `PAYMENT-REQUIRED` |
| Malformed header or payload | 400 | `PAYMENT-REQUIRED`, error `invalid_payload` |
| Wrong network, scheme or asset | 402 | error `invalid_network` / `unsupported_scheme` |
| Nonce forged or expired | 402 | error `invalid_payment_requirements` |
| The nodes cannot read the proof (node error -201) | 402 | error `invalid_exact_bcn_payload_proof_unreadable` |
| The proof was altered or does not match its transaction (node error -203) | 402 | error `invalid_exact_bcn_payload_proof_mismatch` |
| The nodes accept the proof and nothing in it was changed, but it is not for this offer: another transaction, recipient, message or Payment ID | 402 | error `invalid_exact_bcn_payload_proof_not_for_offer` |
| Locked coins, a block reward, an old transaction version, nodes refuse for different reasons, a transaction already recorded for another offer (the proof is not read then) | 402 | error `invalid_payload` |
| Too little paid | 402 | error `insufficient_funds` |
| Transaction not in a block yet, or too few confirmations | 402 | `PAYMENT-RESPONSE` with `success: false`, `errorReason: settlement_pending`, `transaction` set; header `Retry-After` |
| The payment is recorded and its credit is used up | 402 | a new `PAYMENT-REQUIRED`, error `duplicate_settlement` (it was `insufficient_funds` until 27.12.2026). Nothing about the payment is returned: whoever presents it may not be the payer. To get a lost answer again, repeat the request with its `payment-identifier` within the replay window (`replay_hours`) |
| Nodes disagree or are unreachable | 503 | — |

The three named proof errors are given only when `quorum` nodes lead to the same one, and only at the first check of a payment: once a transaction is recorded, its proof is not read again (see "Bearer credit" below).

## Security

- **Replay:** a transaction is recorded once with the nonce it was paid for. Its units are consumed in one SQLite transaction, so parallel requests cannot use one unit twice.
- **Binding:** the nonce is both the Payment ID on the chain and the message sealed in the sendproof. The server checks both: the message alone would not do, because the payer can make a proof with any message for an old transaction. An old payment to the same address, made for something else, does not match.
- **Price tampering:** the nonce is an HMAC over price, address, limits and resource, so the client cannot change them.
- **Bearer credit:** whoever holds the `PAYMENT-SIGNATURE` value can use the remaining units. Send it only over HTTPS.
- **Reorganisations:** with 1 confirmation a reorganisation can remove a payment after the resource was served. A server should raise `minConfirmations` for valuable resources.
- **Node trust:** a lying node could confirm a fake payment. A server should query nodes run by different people and require `quorum ≥ 2` on the main network.
- **Privacy:** Bytecoin output amounts are public, but the recipient of each output is not. Only the payer and the holder of the proof know which output paid the server. The Payment ID is also public: it is random for each offer, so it does not name the server or the payer, but it does mark the transaction as a payment of some kind.
