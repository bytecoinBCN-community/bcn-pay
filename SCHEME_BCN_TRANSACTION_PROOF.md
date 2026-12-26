# Scheme: `exact` on Bytecoin (BCN), `transaction-proof` binding

Status: draft, 24.12.2026. Implemented by `bcn402.py` (seller) and `bcn_fetch` in `bcnpay.py` (buyer), tested on private test networks only. Proposed to x402 for discussion in [issue 4914](https://github.com/x402-foundation/x402/issues/4914) on 25.12.2026; not reviewed or accepted by x402. Built on the x402 document [`scheme_exact_transaction_proof.md`](https://github.com/x402-foundation/x402/blob/main/specs/schemes/exact/scheme_exact_transaction_proof.md) v1.0 (merged 16.12.2026, with the note on lost answers of 22.12.2026). The older prepaid scheme is [SCHEME_BCN.md](SCHEME_BCN.md); a section below compares the two.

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
| `payer` | not available: the receipt leaves the field out, see below |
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
4. **Commitment:** the Payment ID, as `bytecoind` reports it, equals `expectedCommitment`.
5. **Transaction version:** `raw_transaction.version` is 4 (Amethyst) or later. The chain still accepts version 1, where output keys do not depend on the inputs. A payer can repeat such a key; a view-only wallet counts every copy, and the seller can spend only one. Refuse with `invalid_exact_transaction_proof_transfer_mismatch`.

A transaction still in the pool is not included yet: return `invalid_exact_transaction_proof_transaction_not_found`, which the client may retry. Included with too few confirmations is `settlement_pending`.

A wallet that does not list the transaction proves nothing while it follows another branch. Before the final answer `transfer_mismatch`, check that the wallet's top block is in the main chain of the nodes; until then the answer is `settlement_pending`.

The view-only wallet SHOULD follow a node its operator trusts. Several nodes run by different people reduce the risk of a node that shows a false chain.

`extra.minConfirmations` (integer, optional, informative) tells the client how many confirmations the facilitator waits for.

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

1. **`payer`.** The parent's text reads as if the debited account is always observed on chain. On Bytecoin nobody but the payer knows it. `payer` is optional in the x402 core specification, so this binding leaves it out of the `SettlementResponse`; earlier versions of this draft returned `"payer": ""`. Asked in [x402 issue 4914](https://github.com/x402-foundation/x402/issues/4914), 25.12.2026: a reviewer there suggested omitting the field and adding "or omitted when the network does not expose the debited account" to three sentences of the parent. That change to the parent is not made yet.
2. **Proof instead of a view key.** A Bytecoin **sendproof** lets any node confirm the amount and the recipient, so the seller needs no wallet and shows no view key to anyone. The parent's payload has no field for it, and a binding must not add one. This would be a change to the core, so it is not part of this proposal.
3. **Prepaid calls.** One transaction buys one request, and overpayment gives no credit. With 2-minute blocks that is slow for cheap calls.

## Compared with SCHEME_BCN.md

| | SCHEME_BCN.md | this binding |
| --- | --- | --- |
| Payment ID | the seller's HMAC nonce | the client's commitment |
| Proof | sendproof, checked by nodes | secret plus the seller's view-only wallet |
| Seller needs | node URLs only | a synchronised view-only `walletd` |
| Calls per transaction | up to `maxUnits` | 1 |
| Offer | per buyer, signed, 48 h | static |
| Fits the common x402 scheme | no | yes, apart from the open questions |

A seller can list both in `accepts[]`: `transaction-proof` for general x402 clients and prepaid units for bcn-pay.

## Running it with bcn402

`bcn402.py` is the resource server and its own facilitator in one process.

1. Make a separate wallet for x402 sales and keep it offline. Export a view-only copy: `walletd --wallet-file=shop.wallet --export-view-only=shop-view.wallet`. Do not add `--view-outgoing-addresses`.
2. On the server, run `walletd` with `shop-view.wallet` only, on 127.0.0.1.
3. In `server.json` set `pay_to` to the address of that wallet and `view_wallet_url` to `http://127.0.0.1:8070/json_rpc` (`view_wallet_auth`: `user:password`, if the wallet has one). `public_url` must be the exact address buyers use.

- **Two offers:** every 402 then lists the prepaid units first and `transaction-proof` second.
- **Wallet trouble:** the second offer is left out while the wallet is down, out of sync, on another network or not the owner of `pay_to`. The server does not start with a wallet that can spend.
- **Who checks what:** the nodes in `nodes` must agree on the block, its time, the Payment ID and the lock (`quorum`). The wallet finds the seller's coins, and it must see them in the same block.
- **Request binding:** on by default, profile `http:1` with the header `content-type`. The payment buys only the request it was made for: method, full address, body. `"bind_request": false` on a route turns it off. Such a payment names no address: two bcn402 servers with the same `pay_to` and price would each accept it once. Give every server with unbound routes a `pay_to` of its own.
- **Long addresses:** the offer repeats the full address in a header. Above `max_offer_bytes` (3000) the second offer is left out, because nginx answers 502 when the headers do not fit into `proxy_buffer_size` (4 KB by default). For long queries raise both.
- **Floods:** a payment that the view wallet recognises has its own budget of node checks. Unknown transactions get a quarter of `max_checks_per_minute`.
- **Failed resource:** after a 5xx or 4xx answer the same payload may be presented again for the same request. This is the server's own rule on top of x402; the payment is still recorded once.
- **Lost answer:** `payment-identifier` works as in SCHEME_BCN.md, and the stored answer needs the secret too.
- **Changing a price** or `pay_to` refuses payments already made on the old terms. Stop offering the route for `proof_max_age_seconds` first.

## Buying with bcn_fetch

- **Choice:** prepaid units are preferred when a seller offers both. `transaction-proof` is used with sellers that offer nothing else in BCN.
- **Before paying:** the terms, the address and the request hash are checked against the request the agent really makes. An offer that does not fit is not paid. The owner's limits and approval apply as to any payment. An offer without request binding does not name the site, so on a new site it waits for the owner even if the address is known (`x402_trusted_hosts`).
- **Secret:** it is stored with the payment before anything is broadcast. It is not shown to the agent or written to the audit log.
- **One payment, one request:** to continue a payment, the agent repeats the same method, body and content type. Another request needs another payment.
- **Time:** the agent must come back within `maxTimeoutSeconds` after the block. A payment that waits for the owner expires when its terms are older than that, less `x402_min_offer_minutes`.
- **Refusal:** if the seller refuses the proof, the agent gets an error; a second payment never follows within the same call. The payment is written off only after a final answer (`expired`, `commitment`, `insufficient_amount`, `transfer_mismatch`, `duplicate_settlement`) or an hour after its time limit. After any other refusal it is kept, and the same call presents it again.

## What was checked

- The carrier, recipient detection, amount, time-lock field and missing payer were read in the source of `walletd` 3.5.1.
- That a sendproof stays valid for a time-locked payment: confirmed on a private test network with a real node, 24.12.2026.
- The facilitator's side with a real view-only `walletd` 3.5.1-p3 on a private test network, 24.12.2026 (`viewonly_test.py`): it sees the exact amount, the commitment, the block, its time and depth; a copied Payment ID paid to someone else gives nothing; the payer's address is not visible; the wallet cannot spend.
- `bcn402.py` selling over HTTP with that wallet and a real node, same day: one payment gave one answer. Refused: a payment still in the pool, too few confirmations, another request, too little, paid to someone else, time-locked, a wrong secret, a second use, an expired proof.
- `bcn_fetch` buying from that server with a real wallet, same day: one payment, one answer.
- After the review fixes, 25.12.2026: both private-network tests passed again with a real node and `walletd` 3.5.1-p5. The refusal of version 1 transactions, the wallet on another branch and the flood limits were tested offline only.
- With the official x402 libraries 2.35.0 (`interop/`), 25.12.2026, private test network, real node and wallets: the buyer `@x402/fetch` bought from `bcn402.py`, and `bcn_fetch` bought from the seller `@x402/express`, each with GET and POST. The libraries do not know this method yet, so the BCN part for them (`interop/bcn.mjs`) is ours, written separately from the Python code. This checks the HTTP side and that two programs agree on the binding.
- Not done: a purchase from or by an implementation of `transaction-proof` written by someone else (we found none on 25.12.2026 that uses mode `commitment`), and any run on the main network.