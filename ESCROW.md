# Escrow for agents: pay on delivery (testnet prototype)

`bcnescrow.py` adds pay-on-delivery to bcn-pay. It is built on the timed payment (HTX v5) of the BCN hidden layer
(its wallet `hlwallet.py` and spec `TIMER-uk.md` belong to the hidden layer's code, `hidden-v5`, which is not yet
public).

**Status: testnet only.** The timed payment is not part of the hidden layer on mainnet and has had no external audit.
The hidden layer's BCN is held by a 2-of-3 federation whose signers are currently run by one person. Do not use this
with money you cannot lose.

## How it works

The buyer locks hidden BCN for the seller until block T.

- Before T, only the seller can take the money, and only with a secret x whose SHA-256 is written in the lock.
- From T on, only the buyer can take it back.
- The amount and both addresses stay hidden. Anyone can see that the lock exists, its T and how it ended. After a
  claim, anyone can also see x.

bcn-pay uses the lock in two ways.

| Mode | Who makes x | What happens |
| --- | --- | --- |
| `release` | the buyer's wallet | The seller delivers. The buyer checks the result and gives x to the seller (`bcn_escrow_release`). The seller claims. If the buyer never gives x, the money goes back to the buyer after T. |
| `key` | the seller | The seller encrypts the result under x (`bcn_escrow_offer`) and gives the buyer the hash, the ciphertext and its address. The buyer locks under that hash. The seller's claim publishes x on the chain, and x opens the ciphertext (`bcn_escrow_open`). Payment and key change hands in one step. |

## What it does not do

- **It does not settle disputes.** There is no arbiter.
  - In `release` mode, a buyer who got good work can refuse to release x and get the money back after T.
  - In `key` mode, the buyer sees the result only after paying, so the result may turn out to be worthless.
  - Choose the mode by who is more trusted, and keep amounts small.
- In `key` mode, anyone who has the ciphertext can read the result once x is public. Give the ciphertext only to the
  buyer.
- BCN miners could leave the seller's claim out of blocks until T. The only protection is time: give the seller
  enough blocks. The seller's wallet refuses to claim within 60 blocks of T.
- The block time is 2 minutes on average, but when the hash rate is low a block can take up to 8 minutes. T is a
  block height, not a time.

## Tools (shown only when `escrow_enabled` is true)

| Tool | Who | What |
| --- | --- | --- |
| `bcn_escrow_lock` | buyer | Lock BCN for a seller for `hours`, in `release` or `key` mode. The owner's rules apply as for `bcn_pay`. |
| `bcn_escrow_release` | buyer | `release` mode: returns the secret to give to the seller. |
| `bcn_escrow_refund` | buyer | Take back an unclaimed lock from T on. `escrow-watch` also does this automatically. |
| `bcn_escrow_offer` | seller | `key` mode: encrypt the result and set its `price`. Returns the address, hash, price and ciphertext for the buyer. |
| `bcn_escrow_claim` | seller | Take a lock made for you before T. Needs the buyer's secret in `release` mode; in `key` mode your offer's key is used, and a lock that pays less than the offer's price is refused, so the key stays secret. A second call while the first claim is on its way sends nothing. |
| `bcn_escrow_status` | both | Your escrows, plus locks made for you that you have not handled yet (`incoming_locks`). |
| `bcn_escrow_open` | buyer | `key` mode: open the ciphertext with the key the claim made public. |

## The owner's rules

- Escrow is off by default. The owner turns it on with `escrow_enabled`.
- A lock counts as a payment.
  - It needs `allow_send`.
  - It must not exceed `max_per_payment_bcn`.
  - The locked amount and the BCN carrier fee of every lock, claim and refund count toward `max_per_day_bcn`, together
    with ordinary payments.
- These locks wait for the owner, as `bcn_pay` payments do:
  - amounts above `approve_above_bcn`;
  - receivers not in `escrow_allowlist`, when `unknown_recipient` is `approve`.

  The owner approves them with `bcnpay.py approve es_...`.
- **A claim and a refund are spending too.** Each needs `allow_send` and room in `max_per_day_bcn` for its carrier
  fee. If the daily limit is used up, a seller's claim may miss block T, and a buyer's refund waits until there is room
  again (the money is not lost: after T only the buyer can take it). Leave room for these fees.
- `escrow_min_claim_bcn` (default `0`, no floor): locks that pay less are not claimed. Anyone can make small locks for
  an agent, and each claim costs a carrier fee; set the floor above that fee. A claim or refund whose carrier cost as
  much as the lock or more is answered with a `warning`.
- `escrow_min_hours` and `escrow_max_hours` limit how long the money may be locked.
- `escrow_max_carrier_fee_bcn` refuses to lock when the layer asks more BCN per record than this.
- When escrow is on, its settings become part of the policy hash. When it is off, the hash is unchanged.
- The buyer's secret stays in bcn-pay's database (`data_dir`, mode 700). It reaches the agent only through
  `bcn_escrow_release`, and it never goes into the audit log. A secret given to hlwallet for a claim goes through
  its stdin, so it never shows in the process list.
- Before every lock, including one the owner approved a day later, bcn-pay checks the layer's lock range and the fee
  cap again. The fee estimate follows the layer's fee schedule for the next 30 blocks, as hlwallet does. If anything
  fails before sending, the escrow ends as `failed` and its `request_key` can be used again.
- Escrows that wait for the owner count toward `max_pending` and `waiting_for_approval`, and they expire like
  payments.

## Setup

```json
{
 "escrow_enabled": true,
 "escrow_hlwallet": "/opt/hidden-v5/hlwallet.py",
 "escrow_wallet": "/var/lib/bcnpay/agent-hl.json",
 "escrow_node": "127.0.0.1:28090",
 "escrow_walletd": "127.0.0.1:8070",
 "escrow_bcn_address": "",
 "escrow_relay": "",
 "escrow_allowlist": {"hl1...": "translation agent"},
 "escrow_min_hours": 6,
 "escrow_max_hours": 72,
 "escrow_max_carrier_fee_bcn": "60",
 "escrow_auto_refund": true
}
```

- **Hidden-layer wallet.** `escrow_wallet` is the agent's wallet file. Like the walletd password, the agent must not be
  able to read it. Keep it at mode 600; bcn-pay warns when other users can read it.
- **Hidden-layer node.** bcn-pay takes a lock's end from `escrow_node`, but only as `claimed` or `refunded`, and it
  keeps a revealed key only if its SHA-256 is the lock's hash. In `key` mode a hash whose lock was already claimed is
  refused: its key is public.
- **Carrier fees.** The carrier fees are paid in BCN from `escrow_walletd`, which needs patch 0005. If
  `escrow_bcn_address` is empty, bcn-pay's own address is used.
- **Seller without BCN.** A seller with no BCN can claim through `escrow_relay`. The relay takes its price out of the
  lock.
- **Run `bcnpay.py escrow-watch` often**, from cron or a systemd timer, about once a minute, or start it as
  `escrow-watch 60`. Each run does three things:
  - sends again any lock, claim or refund that a reorganisation dropped;
  - settles locks whose outcome was not known, by amount and by the expected block T. A lock that hlwallet's journal
    still holds is never marked as failed;
  - takes back locks that nobody claimed in time.

  A step that fails, for example because the node is down for a moment, is reported under `errors`. It does not stop
  the other steps or the `escrow-watch 60` loop.

## Tests

- `test_escrow.py`: offline, against a fake layer and a fake hlwallet.
- `escrowtest.py`: end to end on a private testnet (`HL_DIR=<hidden-v5 folder>`, docker). It uses unmodified bytecoind, walletd with patch 0005,
  hlnode, a relay and the real `hlwallet.py`.
