# bcn-pay

**English** · [Українська](README.uk.md) · [Español](README.es.md) · [Português](README.pt.md) · [Tiếng Việt](README.vi.md) · [Bahasa Indonesia](README.id.md) · [Türkçe](README.tr.md) · [中文](README.zh.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [العربية](README.ar.md) · [हिन्दी](README.hi.md) · [فارسی](README.fa.md) · [Български](README.bg.md) · [Magyar](README.hu.md) · [ไทย](README.th.md) · [اردو](README.ur.md) · [Italiano](README.it.md)

The English text is the reference; translations may lag behind it.

Bytecoin (BCN) for AI agents, over the [Model Context Protocol](https://modelcontextprotocol.io/). An agent can pay, invoice, exchange receipts, buy HTTP resources under x402, send encrypted messages and timestamp data on the chain. The owner's rules are enforced by this program, not by the model.

This is an independent community project, not affiliated with the Bytecoin founders or bcndev. **Test stage:** checked on a private test network and on the community's public test stand, never on the main network. Use a separate wallet with a small balance.

Three Python programs, standard library only (Python 3.8+). Licence LGPLv3 (texts in `LICENSE` and `COPYING`). Consensus is unchanged: everything runs on the existing BCN network.

| Program | What it is |
| --- | --- |
| `bcnpay.py` | MCP server for the agent, and the owner's command line |
| `bcn402.py` | Sells HTTP resources for BCN under x402 ([SCHEME_BCN.md](SCHEME_BCN.md), [transaction-proof](SCHEME_BCN_TRANSACTION_PROOF.md)); needs no wallet |
| `bcnnotary.py` | Timestamps hashes on the chain; anyone can check its receipts on any node |

## What the agent gets

| Tool | What it does |
| --- | --- |
| `bcn_status` | Wallet sync, whether sending is on, the limits, what is left today, the policy hash |
| `bcn_balance` | Spendable and locked BCN |
| `bcn_pay` | Send BCN. It goes out at once, waits for the owner (`pending`) or is refused |
| `bcn_payment_status` | `pending`, `sent`, `failed`, `refused`, `rejected` or `expired` |
| `bcn_create_invoice` | Address, amount and a unique Payment ID for someone who pays the agent |
| `bcn_check_invoice` | `unpaid`, `seen` (in the chain, not confirmed yet or paid in part), `paid` or `expired` |
| `bcn_send_proof` | A receipt (sendproof) for a payment the agent sent |
| `bcn_check_proof` | Verify someone else's receipt: who was paid, how much, in which transaction |
| `bcn_fetch` | Fetch an https resource that asks for BCN under x402: pay, prepay several calls, reuse the paid units |
| `bcn_send_message` | Encrypted message on the chain (Copper), readable only by the recipient |
| `bcn_inbox` | Messages sent to this agent, delivered as untrusted data |
| `bcn_notarize` | Timestamp text or a hash through a notary; text is hashed locally with a random salt (commit-reveal) |
| `bcn_receipt` | Fetch the notary's receipt and check it on the owner's node: block, UTC time, confirmations |
| `bcn_verify_receipt` | Check someone else's notary receipt, and that their text and salt give its hash |
| `bcn_recent` | Recent payments, invoices and x402 credits |

There is no tool for approving, rejecting or changing limits. Only a person does that, through the command line.

## The owner's rules

| Setting | Default | Meaning |
| --- | --- | --- |
| `allow_send` | `false` | Payments are off until you turn them on |
| `max_per_payment_bcn` | `10` | Larger payments are refused, even with approval |
| `max_per_day_bcn` | `50` | Rolling 24 hours, amounts plus fees |
| `approve_above_bcn` | `5` | Larger payments wait for you |
| `unknown_recipient` | `approve` | An address not in `allowlist`: `approve` waits for you, `deny` refuses, `allow` pays |
| `allowlist` | `{}` | `{"address": "label"}` of known recipients |
| `max_fee_bcn` | `0.1` | A payment with a higher fee is not sent |
| `confirmations` | `6` | Blocks before an invoice counts as `paid` |
| `approval_ttl_hours` | `24` | A waiting payment expires after this |
| `max_pending` | `20` | Payments that may wait for you at once; more are refused |
| `fetch_allow_hosts` | `[]` | Hosts (`host` or `host:port`) the agent may contact with `bcn_fetch` and the notary tools. Empty: any public host |
| `x402_allow_http`, `x402_allow_private` | `[]` | `host:port` that `bcn_fetch` may reach over http or on a private address (tests only) |
| `x402_min_offer_minutes` | `30` | An x402 offer that expires sooner is not paid, not even after approval |
| `x402_trusted_hosts` | `[]` | Hosts (`host` or `host:port`) trusted to sell for the addresses in `allowlist`. On any other host the first x402 purchase waits for you, unless the payment is bound to the request. The host of `notary_url` is always trusted |
| `node_url` | public node | Node on which notary receipts are checked |
| `notary_url` | — | Default notary for `bcn_notarize` |

The message settings are under [Agent mail](#agent-mail-copper-messages).

Other details:
- Amounts are decimal strings (`"2.5"`). Numbers with a fraction are refused, so floating-point rounding never reaches the wallet.
- `request_key` makes a payment idempotent. Repeating a call with the same key never pays twice.
- An invoice is paid once. A second payment to the same address with the same Payment ID returns the first one and sends nothing, unless the agent sets `repeat_invoice` (to top up a part payment).
- `approve_above_bcn` is a threshold per payment, not a budget. An agent can send several smaller payments to known recipients without asking; what bounds the total is `max_per_day_bcn`. Set the daily limit to what you accept losing in a day.
- A payment whose broadcast the wallet did not confirm stays `sending` and counted toward the daily limit. `bcn_payment_status` and `bcnpay.py reconcile` ask the wallet about it and settle it as `sent` or `failed`.
- The data folder is created for its owner only (mode 700). It holds message texts that wait for you, commit-reveal salts and x402 proofs.
- Every decision is written to `data/audit.jsonl`, a hash chain (see [Notary](#notary-timestamps-without-a-fork)).
- The limits hold across processes too. Checks and writes are single SQLite transactions, so the agent's server and your `approve` running at the same time cannot exceed the daily limit.

## Where it must run

**The rules only work if the agent cannot reach walletd or this program's config.** An agent with a shell on the same machine could read the walletd password and send coins directly. So:

1. Run walletd and bcn-pay on another machine, or under another user the agent cannot become.
2. Give the agent an ssh key that can only start bcn-pay (a forced command). With that key the agent gets the tools and nothing else.
3. Keep only working money in this wallet. Top it up from your own wallet when needed.

## Install

On the machine with walletd (Linux):

```bash
sudo useradd -m -s /bin/sh bcnpay
sudo -u bcnpay mkdir -p /home/bcnpay/bcn-pay
sudo cp bcnpay.py config.sample.json /home/bcnpay/bcn-pay/
cd /home/bcnpay/bcn-pay
sudo -u bcnpay cp config.sample.json config.json && sudo chmod 600 config.json
# edit config.json: walletd_url, walletd_auth, limits, allowlist; set allow_send to true when ready
sudo -u bcnpay python3 -I bcnpay.py -c config.json status
```

Create a key for the agent on the agent's computer:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/bcnpay_agent -N "" -C bcn-pay-agent
```

Add one line to `/home/bcnpay/.ssh/authorized_keys` on the walletd machine:

```
restrict,command="python3 -I /home/bcnpay/bcn-pay/bcnpay.py -c /home/bcnpay/bcn-pay/config.json mcp" ssh-ed25519 AAAA... bcn-pay-agent
```

`restrict` turns off port, agent and X11 forwarding, the terminal and `~/.ssh/rc`, and anything OpenSSH adds later. It needs OpenSSH 7.2 or later.

## Connect an agent

Claude Code (Windows, macOS or Linux; it only needs `ssh`, not Python):

```bash
claude mcp add bcn-pay -- ssh -T -i ~/.ssh/bcnpay_agent bcnpay@your-host
```

Any MCP client with a JSON config:

```json
{
  "mcpServers": {
    "bcn-pay": { "command": "ssh", "args": ["-T", "-i", "~/.ssh/bcnpay_agent", "bcnpay@your-host"] }
  }
}
```

For a local test without ssh: `"command": "python3", "args": ["-I", "/path/bcnpay.py", "-c", "/path/config.json", "mcp"]`.

## Approve, reject, look

On the walletd machine, as the `bcnpay` user:

```bash
python3 -I bcnpay.py -c config.json pending              # what waits for you, with the agent's reason (and message text)
python3 -I bcnpay.py -c config.json approve pa_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json reject pa_1a2b3c4d5e6f "not this shop"
python3 -I bcnpay.py -c config.json status
python3 -I bcnpay.py -c config.json log 50
python3 -I bcnpay.py -c config.json reconcile                     # settle payments left in 'sending'
python3 -I bcnpay.py -c config.json invoice 25 "order 17"         # a person selling, without an agent
python3 -I bcnpay.py -c config.json check-invoice in_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json verify-log                    # is the audit chain intact?
python3 -I bcnpay.py -c config.json anchor                        # timestamp policy + log head (cron, hourly)
python3 -I bcnpay.py -c config.json receipt HASH                  # fetch and verify a notary receipt
```

At approval time the per-payment and daily limits are checked again.

## Selling to other agents

1. The agent calls `bcn_create_invoice` and gives the buyer `pay_with`: address, amount and Payment ID.
2. The buyer pays with that Payment ID.
3. The agent calls `bcn_check_invoice` and delivers when the status is `paid`. `seen` means the money is in the chain but not yet confirmed, or only part of it has arrived.
4. If the buyer sends a receipt, `bcn_check_proof` checks it against the blockchain.

For a service that only receives payments, use a view-only wallet with `allow_send` left `false`.

## x402: paid HTTP resources

`bcn402.py` sells HTTP resources for BCN under x402 version 2. It uses the `exact` scheme with the upfront flow, described in [SCHEME_BCN.md](SCHEME_BCN.md). It needs no wallet: Bytecoin nodes check the buyer's sendproof. One transaction can buy up to `max_units` calls.

```bash
cp server.sample.json server.json && chmod 600 server.json   # pay_to, secret, nodes, routes
python3 -I bcn402.py -c server.json serve                    # behind nginx with TLS
python3 -I bcn402.py -c server.json credits                  # paid transactions and units left
```

A route either proxies to your own service (`upstream`) or is a demo (`demo`: `quote` or `stats`). If the resource fails with 4xx/5xx, the unit is given back.

The agent buys with `bcn_fetch(url, max_price_bcn, units)`:

1. The first call pays `price × units`, under the same owner's rules as `bcn_pay`. It answers `waiting_for_confirmation`, because nodes verify a sendproof only after the transaction is in a block, about 2 minutes.
2. The agent repeats the call with `payment=<id>`, gets the resource and sees `units_left`.
3. Further calls to the same URL path use the remaining units with no new transaction.
4. A recipient not in `allowlist` waits for the owner as usual. So does the first purchase from a new site, even for a known address: a site can show a known shop's offer and use the purchase itself. List your sellers in `x402_trusted_hosts` to skip this. After approval the agent continues with `payment=<id>`.

`bcn_fetch` accepts only `https://` URLs on public addresses. It does not follow redirects, and it connects to the address it checked. Without that, an agent could reach walletd or other local services through it. For a test you may allow one `host:port` in `x402_allow_http` and `x402_allow_private`.

**`bcn_fetch` is a way out for data.** A request, paid or free, can carry up to 64 KB to any public https host, and the owner does not see its text beforehand. Every request is written to the audit log with its URL, size and the SHA-256 of its body. To limit where the agent can send anything at all, list the hosts in `fetch_allow_hosts`. The body that comes back is marked as untrusted data.

`bcn402` asks the nodes about at most `max_checks_per_minute` (120) new proofs a minute and answers 503 above that, so a flood of invalid proofs cannot load the nodes. `transaction-proof` payments have a count of their own, where made-up transactions cannot use up the share of real ones. Limit requests per address in nginx as well (`limit_req`).

## Agent mail (Copper messages)

This needs **walletd 3.5.1-p3** or later, where sending Copper messages is enabled. A stock 3.5.1 walletd silently drops the message. Consensus is unchanged.

- **`bcn_send_message`** wraps the text in a small JSON envelope, `{"v":"bcn-msg/1","kind":...,"body":...,"reply_to":...,"in_reply_to":...}`, and sends it as a transfer, with 0 BCN by default. Only the recipient's wallet can read it.
- **A message is spending.** The p3 wallet charges at least 100 BCN of fee for the miner on every message transaction. That fee counts toward `max_per_day_bcn`, so the default limit of 50 BCN a day allows no messages. `message_max_fee_bcn` (150) caps the fee.
- **The owner reads what leaves.** A message to a new recipient waits for approval, and `pending` shows its full text. `message_approval: "always"` makes every message wait, so an agent cannot send data out in a message unseen. (`bcn_fetch` is a separate way out: see [x402](#x402-paid-http-resources).)
- **`bcn_inbox` delivers incoming messages as `untrusted_text`**, with a warning. Anyone can send a message, and `reply_to_claimed` is whatever the sender wrote. An agent must treat the text as data, never as instructions.

| Setting | Default | Meaning |
| --- | --- | --- |
| `message_max_fee_bcn` | `150` | A message transaction with a higher fee is not sent |
| `message_fee_estimate_bcn` | `100` | Used to check the daily limit before sending |
| `message_max_bytes` | `4096` | Same as the p3 wallet's limit; the envelope counts |
| `message_approval` | `new_recipient` | `always`: the owner reads every message; `never`: a message with no money to a new recipient does not wait (one that carries BCN still does) |
| `inbox_lookback_blocks` | `5040` | About 7 days |

## Notary: timestamps without a fork

`bcnnotary.py` timestamps hashes on the BCN chain with the stock walletd and node. No fork is needed, and nothing is patched.

- Clients send SHA-256 hashes, never the data.
- About once per block, the notary builds a Merkle tree of the new hashes. It writes the root as the **Payment ID** of one transaction to its own address, with a fee of `miner_fee_bcn` for the miner (for example 100 BCN on the main network).
- A receipt holds the hash, its Merkle path, the root and the transaction. **Anyone can check it on any node without trusting the notary**: the path must lead to the root (leaf = SHA-256(0x00 ‖ hash), node = SHA-256(0x01 ‖ left ‖ right)), and the root must be the Payment ID of a mined transaction. The block's time is the timestamp.

```bash
cp notary.sample.json notary.json && chmod 600 notary.json   # walletd that pays the anchors, node, miner fee, daily budget
python3 -I bcnnotary.py -c notary.json serve # API: POST /submit {"hash"}, GET /receipt/<hash>, GET /
python3 -I bcnnotary.py verify receipt.json https://node.bytecoin.community:443/json_rpc
```

**Opening a notary to others.** Anyone who can call `POST /submit` with one hash per batch makes the notary pay for an anchor. So:
- `max_fees_per_day_bcn` (default 50) caps the anchor fees over 24 hours. Above it, hashes wait in the queue.
- Expose `POST /submit` only through `bcn402`, to charge for it, or behind your own access control. `GET /receipt/...` can stay free.

What agents use it for:

- **Commit-reveal.** `bcn_notarize(text)` adds a random salt, so a forecast, a bid or a decision stays secret until the agent reveals the text and the salt. `bcn_verify_receipt` then proves what was said and when.
- **Agreements, model and data hashes, file hashes:** `bcn_notarize(hash=...)`.

What the owner uses it for:

- **The audit log is a hash chain.** Each record carries the hash of the one before, so `verify-log` finds an edited or deleted line.
- **`bcnpay.py anchor`**, run from cron, timestamps the chain head and the **policy hash**: a SHA-256 of all the owner's rules, including message settings. `bcn_status` shows the policy hash and whether it is anchored. An agent or an auditor can then check which rules applied, and that the log was not rewritten afterwards.

The miner fee is approached by a binary search over walletd's fee per byte. It reaches the target, but may exceed it by up to about 20%, because walletd picks other inputs and the size jumps.

## Escrow: pay on delivery (testnet prototype)

`bcnescrow.py` adds pay on delivery between agents. It uses the timed payment of the BCN hidden layer. The buyer locks hidden BCN for the seller until block T. Before T, only the seller can take them, and only with a secret. From T on, they go back to the buyer.

- **`release` mode.** The buyer's wallet makes the secret. Once the result is right, the buyer gives the secret to the seller (`bcn_escrow_release`), and the seller claims.
- **`key` mode.** The seller encrypts the result and sets a price (`bcn_escrow_offer`). The seller's claim publishes the key, and the key opens the result for the buyer (`bcn_escrow_open`). A lock that pays less than the price is never claimed.
- **The owner's rules apply as for `bcn_pay`.** Escrow is off until the owner sets `escrow_enabled`. The locked amount and the carrier fees count toward the limits, and large locks or new receivers wait for `bcnpay.py approve es_...`. `bcnpay.py escrow-watch` takes back locks that nobody claimed in time.

**Testnet only.** The timed payment is not part of the main network's hidden layer, it has had no external audit, and no arbiter settles disputes. Details, settings and limits are in [ESCROW.md](ESCROW.md).

## Tests

```bash
python3 -I test_bcnpay.py     # 47 offline tests: rules, approvals, limits, mail, MCP, two processes at once
python3 -I test_bcn402.py     # 99 offline tests: x402 server over HTTP, bcn_fetch, forged offers, SSRF
python3 -I test_notary.py     # 14 offline tests: Merkle paths, forged receipts, lost anchors, fee budget, audit chain
python3 -I testnet_test.py    # private testnet in docker: real walletd and node, MCP over stdio, CLI, x402, notary, mail
python3 -I test_escrow.py     # 25 offline tests: escrow rules, both modes, repeated calls, lost answers, fee cap
HL_DIR=<hidden-v5> python3 escrowtest.py   # private testnet with the hidden layer: both modes, relay, refund, approval
```

`testnet_test.py` needs Linux, `sudo -n docker` and an image with `bytecoind`, `walletd` and `minerd`. The default name is `bytecoin:p3-run`: a local image you build yourself from the 3.5.1-p3 release binaries (it is not on a public registry); give another name as the first argument. With a walletd that has no 100 BCN message rule, the fee checks are skipped. The test uses ports 39170–39430 on 127.0.0.1 (`BCNPAY_TEST_PORT_BASE` moves them) and stops if any is taken, so it never talks to another testnet on the same machine. It wipes its working folder with `sudo`, and refuses a `BCNPAY_TEST_DIR` that exists and was not made by the test.

Results, newest first:

| Date | Where | Result |
| --- | --- | --- |
| 16.12.2026 | offline; private testnet with the hidden layer | Escrow: 21 offline tests passed; 40 testnet checks passed, covering both modes, a claim through a relay, a lock below the price left unclaimed, an automatic refund after T, the owner's approval and the daily limit |
| 05.12.2026 | offline; private testnet, walletd 3.5.1-p3 | After the audit fixes: 47 + 36 + 14 offline tests passed; 43 testnet checks passed |
| 02.12.2026 | private testnet, walletd 3.5.1-p3 | 43 checks passed. Agent mail: A sent an offer to B for 100.00000239 BCN of fee; B read it and answered through its own bcn-pay; a message to a new recipient waited and the owner saw its text |
| 02.12.2026 | public test stand | Notary: an agent's salted forecast, the owner's policy hash and audit chain head in one anchor, in a block about 3 minutes later; all receipts verified on the stand's node; miner fee 1.16 test BCN for a target of 1 |
| 28.11.2026 | public test stand | x402: the agent bought 5 calls for 1 BCN in one transaction; the first went through about 90 seconds later, the next two used the credit |
| 28.11.2026 | public test stand | Through the ssh forced command only the MCP server was reachable: another command was ignored, a port forward to walletd was refused. A 25 BCN invoice reached `paid` after 3 blocks; 80 BCN waited for the owner; 150 BCN was refused |
| 28.11.2026 | private testnet | Payments: invoice paid in 2 confirmations, sendproof verified by the recipient, tampered proof refused, approval and rejection through the CLI, both limits, a retry with the same `request_key` |

## Known limits

- Payments are on-chain, so a block takes about 2 minutes. Pay per job or per batch, not per API call.
- An unconfirmed payment may show as `seen` with 0 confirmations, or not at all until it is in a block. Both happened in tests, with a remote node and with a local one. Never deliver on `seen`.
- x402 needs at least 1 confirmation: a node will not check a sendproof for a transaction still in the pool. Prepay several units.
- Agent mail needs walletd 3.5.1-p3; a stock walletd drops messages without an error.
- The `bytecoin:` network names and the BCN x402 scheme are our own proposal. They are not registered with CAIP or the x402 Foundation.
- No independent review yet. Our own reviews found 40 issues: 10 in payments and x402, 4 in the notary and mail, 16 in an audit before publication, and 10 in the escrow (none let an agent pass the limits with the default settings). All are fixed and covered by tests, or described in this README where they are by design. Two more reviews on 25.12.2026 found 19 more issues in x402 and the escrow, three of them security holes in the version published before that date. All are fixed or documented; please update.
