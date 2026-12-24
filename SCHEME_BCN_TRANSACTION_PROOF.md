# Scheme: `exact` on Bytecoin (BCN), `transaction-proof` binding

Status: draft, 24.12.2026. **Not implemented and not submitted to x402.** Built on the x402 document [`scheme_exact_transaction_proof.md`](https://github.com/x402-foundation/x402/blob/main/specs/schemes/exact/scheme_exact_transaction_proof.md) v1.0 (merged 16.12.2026). What `bcn402.py` runs today is [SCHEME_BCN.md](SCHEME_BCN.md); the last section compares the two.

## Summary

The client broadcasts an ordinary BCN transfer whose Payment ID is a 32-byte commitment, then reveals the secret behind it. The facilitator recognises the transfer with a **view-only wallet** of `payTo`: it sees incoming coins and cannot spend them. It submits nothing and pays no fee.

This document only defines the network items the parent asks for. Payload, binding object, settle order, consumption key and error codes are those of the parent.

## Network bindings

| Item | Bytecoin |
| --- | --- |
| `network` | `bytecoin:mainnet` or `bytecoin:testnet`. Both fit the CAIP-2 syntax; the `bytecoin` namespace is not registered yet |
| `asset` | `BCN`, the native coin. `amount` is in atomic units: 1 BCN = 100000000 |
| `transactionId` | transaction hash, 64 lowercase hex characters |
| `payTo` | Base58 address exactly as the wallet prints it. Case matters; it MUST NOT be changed |
| `payer` | not available, see below |
| Binding modes | `commitment` only |
| Commitment carrier | the Payment ID: 32 bytes in the transaction's `extra` nonce field (nonce tag `0x00`). Its bytes are the SHA-256 digest in order, so the hex form equals the commitment's hex form |
| Transfer | the sum of the transaction's outputs that belong to `payTo` |
| Finality | the transaction is in the main chain with at least the facilitator's number of confirmations; 1 is the minimum. A block takes about 120 seconds |
| Block time | the timestamp of the including block |
| Accounts | none needed: any address can receive at once |

`signature` is not supported, because ring signatures hide the debited account: there is no payer key to check. `instrument` is not defined by this version.

## Client

1. Check the offer as the parent requires, and skip a `bindingMode` other than `commitment`. The default is `signature`, so an offer that names no mode is not payable in BCN.
2. Generate a fresh 32-byte secret, compute the commitment and **store both before broadcasting**. Without the secret the payment cannot be proved in this mode.
3. Send at least `amount` to `payTo` in one transaction with Payment ID = commitment. The transaction MUST NOT be time-locked.
4. After it is in a block, send `{"transactionId", "secret"}`.

If a person must approve the payment, ask before step 3. The proof's age counts from the block time, so waiting for approval does not use it up.

## Facilitator

In step 3 of the parent's `/settle` the facilitator MUST also check:

1. **Transfer:** a view-only wallet of `payTo` finds the transaction, and the outputs to `payTo` add up to at least `amount`. Outputs to other addresses, change included, do not count.
2. **No time lock:** `unlock_block_or_timestamp` is 0. Otherwise the payer can "pay" with coins that stay locked for years. Refuse with `invalid_exact_transaction_proof_transfer_mismatch`.
3. **Not a mining reward:** the transaction is not a coinbase transaction.
4. **Commitment:** exactly one Payment ID is present and equals `expectedCommitment`.

A transaction still in the pool is not included yet: return `invalid_exact_transaction_proof_transaction_not_found`, which the client may retry. Included with too few confirmations is `settlement_pending`.

The view-only wallet SHOULD follow a node its operator trusts. Several nodes run by different people reduce the risk of a node that shows a false chain.

`maxTimeoutSeconds`: 7200 is a reasonable start. Blocks are about two minutes apart, and miners set their timestamps within the network's limits, so a short bound would refuse honest payments.

## Test vector

```
binding     {"amount":"50000000","asset":"BCN","domain":"x402:exact:transaction-proof:commit:1","network":"bytecoin:testnet","payTo":"bcnZAn9eu5nY9yFhFsHNUTcCQrbw2JHMjTBWdyBhGJmnKRj4ZWSgvJG8s3SrLUH4UcZkrMoSp7qRhPhQtQzFPv4P1m9GzXJCz5","requestHash":""}
secret      000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f
commitment  7277377bbf18a3220f4567eb475c6caf11b757ac7669586c9089b1e9a5ab01ab
```

`commitment = SHA-256(UTF8(binding) || secret bytes)`, and it goes into the Payment ID as is.

## Security and privacy

- **View key:** the facilitator's wallet shows every incoming payment of the seller's wallet. Use a separate wallet for x402 sales, and export it without `--view-outgoing-addresses`. A third-party facilitator would learn the seller's whole income in that wallet.
- **Public Payment ID:** the commitment looks random and names nobody, but the transaction visibly carries a Payment ID. Amounts are public in this layer.
- **Copied Payment ID:** anyone can put the same Payment ID in another transaction. It gives them nothing without the secret, and `transactionId` is part of the consumption key.
- **Bearer secret:** until it is used, whoever has `transactionId` and `secret` can take the resource. Send them only over HTTPS. With `requestHash` they buy only the bound request.
- **Reorganisation:** with 1 confirmation a reorganisation can remove a payment after the resource was served. Raise the depth with the price.

## Open questions for the x402 maintainers

1. **`payer`.** The parent returns the debited account in the receipt. On Bytecoin nobody but the payer knows it. Proposal: allow `"payer": ""` where a network hides senders. Zcash and Monero need the same.
2. **Proof instead of a view key.** A Bytecoin **sendproof** lets any node confirm the amount and the recipient, so the seller needs no wallet and shows no view key to anyone. The parent's payload has no field for it, and a binding must not add one. Proposal: an optional `transferProof` string for networks where the recipient is not visible.
3. **Prepaid calls.** One transaction buys one request, and overpayment gives no credit. With 2-minute blocks that is slow for cheap calls.

## Compared with SCHEME_BCN.md

| | SCHEME_BCN.md (running) | this binding |
| --- | --- | --- |
| Payment ID | the seller's HMAC nonce | the client's commitment |
| Proof | sendproof, checked by nodes | secret plus the seller's view-only wallet |
| Seller needs | node URLs only | a synchronised view-only `walletd` |
| Calls per transaction | up to `maxUnits` | 1 |
| Offer | per buyer, signed, 48 h | static |
| Fits the common x402 scheme | no | yes, apart from the open questions |

A seller can list both in `accepts[]`: `transaction-proof` for general x402 clients and prepaid units for bcn-pay.

## What was checked

- The carrier, recipient detection, amount, time-lock field and missing payer were read in the source of `walletd` 3.5.1.
- That a sendproof stays valid for a time-locked payment: confirmed on a private test network with a real node, 24.12.2026.
- The facilitator's side with a real view-only `walletd` 3.5.1-p3 on a private test network, 24.12.2026 (`viewonly_test.py`): it sees the exact amount, the commitment, the block, its time and depth; a copied Payment ID paid to someone else gives nothing; the payer's address is not visible; the wallet cannot spend.
- Not done: a server that settles this scheme over HTTP.