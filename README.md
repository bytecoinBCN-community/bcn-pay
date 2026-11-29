# bcn-pay

**English** · [Українська](README.uk.md)

Bytecoin (BCN) payments for AI agents, over the [Model Context Protocol](https://modelcontextprotocol.io/). The agent can pay, issue invoices and exchange receipts. The owner's rules are enforced by this program, not by the model.

This is an independent community project, not affiliated with the Bytecoin founders or bcndev. **Test stage:** checked on a private test network only. Use a separate wallet with a small balance.

One Python file, standard library only (Python 3.8+). Licence LGPLv3.

## What the agent gets

| Tool | What it does |
| --- | --- |
| `bcn_status` | Wallet sync, whether sending is on, the limits and what is left today |
| `bcn_balance` | Spendable and locked BCN |
| `bcn_pay` | Send BCN. It goes out at once, waits for the owner (`pending`) or is refused |
| `bcn_payment_status` | `pending`, `sent`, `failed`, `refused`, `rejected` or `expired` |
| `bcn_create_invoice` | Address, amount and a unique Payment ID for someone who pays the agent |
| `bcn_check_invoice` | `unpaid`, `seen` (in the chain, not confirmed yet or paid in part), `paid` or `expired` |
| `bcn_send_proof` | A receipt (sendproof) for a payment the agent sent |
| `bcn_check_proof` | Verify someone else's receipt: who was paid, how much, in which transaction |
| `bcn_fetch` | Fetch an https resource that asks for BCN under [x402](SCHEME_BCN.md): pay, prepay several calls, reuse the paid units |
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
| `max_fee_bcn` | `0.1` | A transaction with a higher fee is not sent |
| `confirmations` | `6` | Blocks before an invoice counts as `paid` |
| `approval_ttl_hours` | `24` | A waiting payment expires after this |

Other details:
- Amounts are decimal strings (`"2.5"`). Numbers with a fraction are refused, so floating-point rounding never reaches the wallet.
- `request_key` makes a payment idempotent. Repeating a call with the same key never pays twice.
- Every decision is written to `data/audit.jsonl`.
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
command="python3 -I /home/bcnpay/bcn-pay/bcnpay.py -c /home/bcnpay/bcn-pay/config.json mcp",no-port-forwarding,no-X11-forwarding,no-agent-forwarding,no-pty ssh-ed25519 AAAA... bcn-pay-agent
```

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
python3 -I bcnpay.py -c config.json pending              # what waits for you, with the agent's reason
python3 -I bcnpay.py -c config.json approve pa_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json reject pa_1a2b3c4d5e6f "not this shop"
python3 -I bcnpay.py -c config.json status
python3 -I bcnpay.py -c config.json log 50
python3 -I bcnpay.py -c config.json invoice 25 "order 17"      # a person selling, without an agent
python3 -I bcnpay.py -c config.json check-invoice in_1a2b3c4d5e6f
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

A route either proxies to your own service (`upstream`) or is a demo (`demo`: `quote` or `stats`). If the upstream answers 5xx, the unit is given back.

The agent buys with `bcn_fetch(url, max_price_bcn, units)`:

1. The first call pays `price × units`, under the same owner's rules as `bcn_pay`. It answers `waiting_for_confirmation`, because nodes verify a sendproof only after the transaction is in a block, about 2 minutes.
2. The agent repeats the call with `payment=<id>`, gets the resource and sees `units_left`.
3. Further calls to the same URL path use the remaining units with no new transaction.
4. A recipient not in `allowlist` waits for the owner as usual. After approval the agent continues with `payment=<id>`.

`bcn_fetch` accepts only `https://` URLs on public addresses. It does not follow redirects, and it connects to the address it checked. Without that, an agent could reach walletd or other local services through it. For a test you may allow one `host:port` in `x402_allow_http` and `x402_allow_private`.

## Tests

```bash
python3 -I test_bcnpay.py           # 29 offline tests against a fake walletd
python3 -I test_bcn402.py           # 29 offline x402 tests: server over HTTP, bcn_fetch, fake chain and nodes
python3 -I testnet_test.py          # private testnet in docker: real walletd and node, MCP over stdio, CLI, x402
```

`testnet_test.py` needs an image with `bytecoind`, `walletd` and `minerd` (default `bytecoin:msgtest`).

x402 on 28.11.2026: 19 offline tests passed, covering a forged offer, replay, a proof for another recipient or message, parallel use of units, node quorum and blocked local addresses. On the private testnet a real bytecoind verified the proofs, and the run passed all 27 checks. Live on the test stand, the agent bought 5 calls for 1 BCN in one transaction. The first call went through about 90 seconds later, and the next two used the credit.

Live check on 28.11.2026, on the public test stand. The agent's key on a Windows PC reached bcn-pay through the ssh forced command, and nothing else got through: another command was ignored and a port forward to walletd was refused. The agent then paid a 25 BCN invoice, which reached `paid` after 3 blocks. A payment of 80 BCN waited for the owner, and one of 150 BCN was refused.

Results on 28.11.2026: 28 offline tests passed in 15 runs in a row. The testnet run passed all 21 checks: an invoice paid in 2 confirmations, a sendproof verified by the recipient, a tampered proof refused, approval and rejection through the CLI, both limits, a retry with the same `request_key`.

## Known limits

- Payments are on-chain, so a block takes about 2 minutes. Pay per job or per batch, not per API call.
- An unconfirmed payment may show as `seen` with 0 confirmations, or not at all until it is in a block. Both happened in tests, with a remote node and with a local one. Never deliver on `seen`.
- x402 needs at least 1 confirmation: a node will not check a sendproof for a transaction still in the pool. Prepay several units.
- The `bytecoin:` network names and the BCN x402 scheme are our own proposal. They are not registered with CAIP or the x402 Foundation.
- No independent review yet.
