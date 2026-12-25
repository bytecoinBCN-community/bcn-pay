# bcn-pay

[English](README.md) · [Українська](README.uk.md) · [Español](README.es.md) · [Português](README.pt.md) · [Tiếng Việt](README.vi.md) · [Bahasa Indonesia](README.id.md) · [Türkçe](README.tr.md) · **中文** · [한국어](README.ko.md) · [日本語](README.ja.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [العربية](README.ar.md) · [हिन्दी](README.hi.md) · [فارسی](README.fa.md) · [Български](README.bg.md) · [Magyar](README.hu.md) · [ไทย](README.th.md) · [اردو](README.ur.md) · [Italiano](README.it.md)

通过 [Model Context Protocol](https://modelcontextprotocol.io/) 为 AI 智能体提供的 Bytecoin（BCN）。智能体可以付款、开具账单、交换收据、按 x402 购买 HTTP 资源、发送加密消息，以及在链上为数据加时间戳。所有者的规则由本程序强制执行，而不是由模型执行。

这是一个独立的社区项目，与 Bytecoin 创始人及 bcndev 无关。**测试阶段：** 已在私有测试网和社区公共测试台上验证，从未在主网上使用。请使用余额较少的独立钱包。

三个 Python 程序，仅使用标准库（Python 3.8+）。许可证为 LGPLv3（文本见 `LICENSE` 和 `COPYING`）。共识不变：一切都在现有 BCN 网络上运行。

| 程序 | 说明 |
| --- | --- |
| `bcnpay.py` | 供智能体使用的 MCP 服务器，以及所有者的命令行 |
| `bcn402.py` | 按 x402 以 BCN 出售 HTTP 资源（[SCHEME_BCN.md](SCHEME_BCN.md), [transaction-proof](SCHEME_BCN_TRANSACTION_PROOF.md)）；无需钱包 |
| `bcnnotary.py` | 在链上为哈希加时间戳；任何人都可在任意节点上验证其收据 |

## 智能体获得什么

| 工具 | 作用 |
| --- | --- |
| `bcn_status` | 钱包同步状态、是否允许发送、各项限额、今日剩余额度、策略哈希 |
| `bcn_balance` | 可用和锁定的 BCN |
| `bcn_pay` | 发送 BCN。付款立即发出、等待所有者（`pending`）或被拒绝 |
| `bcn_payment_status` | `pending`、`sent`、`failed`、`refused`、`rejected` 或 `expired` |
| `bcn_create_invoice` | 为向智能体付款的一方生成地址、金额和唯一的 Payment ID |
| `bcn_check_invoice` | `unpaid`、`seen`（已上链，但尚未确认或仅部分支付）、`paid` 或 `expired` |
| `bcn_send_proof` | 智能体所发付款的收据（sendproof） |
| `bcn_check_proof` | 验证他人的收据：付给了谁、多少、在哪笔交易中 |
| `bcn_fetch` | 获取按 x402 要求支付 BCN 的 https 资源：付款、预付多次调用、复用已付单位 |
| `bcn_send_message` | 链上加密消息（Copper），只有收件人能读 |
| `bcn_inbox` | 发给本智能体的消息，作为不可信数据交付 |
| `bcn_notarize` | 通过公证人为文本或哈希加时间戳；文本在本地加随机盐后哈希（commit-reveal） |
| `bcn_receipt` | 获取公证人收据并在所有者的节点上验证：区块、UTC 时间、确认数 |
| `bcn_verify_receipt` | 验证他人的公证收据，以及其文本和盐是否得出该哈希 |
| `bcn_recent` | 最近的付款、账单和 x402 额度 |

没有用于批准、拒绝或修改限额的工具。这些只能由人通过命令行完成。

## 所有者的规则

| 设置 | 默认值 | 含义 |
| --- | --- | --- |
| `allow_send` | `false` | 在您开启之前，付款处于关闭状态 |
| `max_per_payment_bcn` | `10` | 更大的付款即使获批也会被拒绝 |
| `max_per_day_bcn` | `50` | 滚动 24 小时内，金额加手续费 |
| `approve_above_bcn` | `5` | 更大的付款需要等待您 |
| `unknown_recipient` | `approve` | 不在 `allowlist` 中的地址：`approve` 等待您，`deny` 拒绝，`allow` 直接付款 |
| `allowlist` | `{}` | 已知收款人的 `{"地址": "标签"}` |
| `max_fee_bcn` | `0.1` | 手续费更高的付款不会发送 |
| `confirmations` | `6` | 账单计为 `paid` 前所需的区块数 |
| `approval_ttl_hours` | `24` | 等待中的付款在此时间后过期 |
| `max_pending` | `20` | 可同时等待您的付款数量；超出的被拒绝 |
| `fetch_allow_hosts` | `[]` | 智能体可通过 `bcn_fetch` 和公证工具访问的主机（`host` 或 `host:port`）。为空：任何公共主机 |
| `x402_allow_http`, `x402_allow_private` | `[]` | `bcn_fetch` 可通过 http 或在私有地址上访问的 `host:port`（仅用于测试） |
| `x402_min_offer_minutes` | `30` | 早于此时间过期的 x402 报价不予支付，批准后也不支付 |
| `x402_trusted_hosts` | `[]` | 受信任、可代表 `allowlist` 中的地址出售的主机（`host` 或 `host:port`）。在其他主机上，首次 x402 购买需等待您批准，除非付款已绑定到该请求。`notary_url` 的主机始终受信任 |
| `node_url` | 公共节点 | 验证公证收据所用的节点 |
| `notary_url` | — | `bcn_notarize` 的默认公证人 |

消息相关设置见 [智能体邮件](#mail)。

其他细节：
- 金额是十进制字符串（`"2.5"`）。带小数的数值会被拒绝，因此浮点舍入永远不会到达钱包。
- `request_key` 使付款具有幂等性。用同一个键重复调用绝不会重复付款。
- 一张账单只付一次。以相同 Payment ID 向同一地址的第二次付款会返回第一次的结果且不发送任何东西，除非智能体设置了 `repeat_invoice`（用于补足部分付款）。
- `approve_above_bcn` 是单笔付款的阈值，不是预算。智能体可以不经询问向已知收款人发送多笔较小的付款；限制总额的是 `max_per_day_bcn`。请把每日限额设为您能接受一天内损失的金额。
- 钱包未确认广播的付款会保持 `sending` 状态并计入每日限额。`bcn_payment_status` 和 `bcnpay.py reconcile` 会询问钱包，并将其定为 `sent` 或 `failed`。
- 数据文件夹仅为其所有者创建（权限 700）。其中包含等待中的消息文本、commit-reveal 的盐和 x402 证明。
- 每个决定都写入 `data/audit.jsonl`，这是一条哈希链（见 [公证人](#notary)）。
- 限额在进程之间同样有效。检查和写入都是单个 SQLite 事务，因此智能体的服务器和您同时运行的 `approve` 不会超出每日限额。

## 必须在哪里运行

**只有当智能体无法访问 walletd 和本程序的配置时，规则才有效。** 在同一台机器上拥有 shell 的智能体可以读取 walletd 密码并直接发送币。因此：

1. 在另一台机器上，或在智能体无法切换成的另一个用户下运行 walletd 和 bcn-pay。
2. 给智能体一把只能启动 bcn-pay 的 ssh 密钥（forced command）。用这把密钥，智能体只能得到这些工具，别无其他。
3. 这个钱包里只放运营资金。需要时从您自己的钱包补充。

## 安装

在运行 walletd 的机器上（Linux）：

```bash
sudo useradd -m -s /bin/sh bcnpay
sudo -u bcnpay mkdir -p /home/bcnpay/bcn-pay
sudo cp bcnpay.py config.sample.json /home/bcnpay/bcn-pay/
cd /home/bcnpay/bcn-pay
sudo -u bcnpay cp config.sample.json config.json && sudo chmod 600 config.json
# 编辑 config.json：walletd_url、walletd_auth、限额、allowlist；准备好后把 allow_send 设为 true
sudo -u bcnpay python3 -I bcnpay.py -c config.json status
```

在智能体的计算机上为它创建密钥：

```bash
ssh-keygen -t ed25519 -f ~/.ssh/bcnpay_agent -N "" -C bcn-pay-agent
```

在 walletd 机器的 `/home/bcnpay/.ssh/authorized_keys` 中添加一行：

```
restrict,command="python3 -I /home/bcnpay/bcn-pay/bcnpay.py -c /home/bcnpay/bcn-pay/config.json mcp" ssh-ed25519 AAAA... bcn-pay-agent
```

`restrict` 会关闭端口、代理和 X11 转发，关闭终端和 `~/.ssh/rc`，以及 OpenSSH 今后新增的一切。需要 OpenSSH 7.2 或更高版本。

## 连接智能体

Claude Code（Windows、macOS 或 Linux；只需要 `ssh`，不需要 Python）：

```bash
claude mcp add bcn-pay -- ssh -T -i ~/.ssh/bcnpay_agent bcnpay@your-host
```

任何使用 JSON 配置的 MCP 客户端：

```json
{
  "mcpServers": {
    "bcn-pay": { "command": "ssh", "args": ["-T", "-i", "~/.ssh/bcnpay_agent", "bcnpay@your-host"] }
  }
}
```

不用 ssh 的本地测试：`"command": "python3", "args": ["-I", "/path/bcnpay.py", "-c", "/path/config.json", "mcp"]`。

## 批准、拒绝、查看

在 walletd 机器上，以 `bcnpay` 用户身份：

```bash
python3 -I bcnpay.py -c config.json pending              # 等待您处理的事项，附智能体给出的理由（及消息文本）
python3 -I bcnpay.py -c config.json approve pa_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json reject pa_1a2b3c4d5e6f "not this shop"
python3 -I bcnpay.py -c config.json status
python3 -I bcnpay.py -c config.json log 50
python3 -I bcnpay.py -c config.json reconcile                     # 结清停留在 'sending' 的付款
python3 -I bcnpay.py -c config.json invoice 25 "order 17"         # 由人直接销售，不经智能体
python3 -I bcnpay.py -c config.json check-invoice in_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json verify-log                    # 审计链是否完整？
python3 -I bcnpay.py -c config.json anchor                        # 为策略 + 日志头加时间戳（cron，每小时）
python3 -I bcnpay.py -c config.json receipt HASH                  # 获取并验证公证收据
```

批准时会再次检查单笔限额和每日限额。

## 向其他智能体销售

1. 智能体调用 `bcn_create_invoice`，把 `pay_with` 交给买方：地址、金额和 Payment ID。
2. 买方用该 Payment ID 付款。
3. 智能体调用 `bcn_check_invoice`，状态为 `paid` 时交付。`seen` 表示钱已上链但尚未确认，或只到账了一部分。
4. 如果买方发来收据，`bcn_check_proof` 会对照区块链进行验证。

对于只收款的服务，请使用仅查看（view-only）钱包，并让 `allow_send` 保持 `false`。

<a id="x402"></a>
## x402：付费 HTTP 资源

`bcn402.py` 按 x402 第 2 版以 BCN 出售 HTTP 资源。它使用 [SCHEME_BCN.md](SCHEME_BCN.md) 中描述的预付流程 `exact` 方案。无需钱包：由 Bytecoin 节点验证买方的 sendproof。一笔交易最多可购买 `max_units` 次调用。

```bash
cp server.sample.json server.json && chmod 600 server.json   # pay_to, secret, nodes, routes
python3 -I bcn402.py -c server.json serve                    # 部署在带 TLS 的 nginx 之后
python3 -I bcn402.py -c server.json credits                  # 已付交易与剩余单位
```

路由要么代理到您自己的服务（`upstream`），要么是演示（`demo`：`quote` 或 `stats`）。如果资源返回 4xx/5xx 失败，该单位会被退还。

智能体用 `bcn_fetch(url, max_price_bcn, units)` 购买：

1. 第一次调用按与 `bcn_pay` 相同的所有者规则支付 `price × units`。返回 `waiting_for_confirmation`，因为节点只有在交易进入区块后（约 2 分钟）才验证 sendproof。
2. 智能体带上 `payment=<id>` 重复调用，获得资源并看到 `units_left`。
3. 之后对同一 URL 路径的调用会使用剩余单位，无需新交易。
4. 不在 `allowlist` 中的收款人照常等待所有者。批准后，智能体用 `payment=<id>` 继续。

`bcn_fetch` 只接受公共地址上的 `https://` URL。它不跟随重定向，并连接到它已检查过的地址。否则智能体可能借它访问 walletd 或其他本地服务。测试时，可以在 `x402_allow_http` 和 `x402_allow_private` 中允许一个 `host:port`。

**`bcn_fetch` 是数据外流的通道。** 一个请求，无论付费还是免费，都可以把最多 64 KB 发往任意公共 https 主机，而所有者事先看不到其内容。每个请求都会连同 URL、大小和正文的 SHA-256 写入审计日志。若要限制智能体能把任何东西发往何处，请在 `fetch_allow_hosts` 中列出主机。返回的正文会被标记为不可信数据。

`bcn402` 每分钟最多向节点查询 `max_checks_per_minute`（120）个新证明，超出则返回 503，因此大量无效证明无法压垮节点。

<a id="mail"></a>
## 智能体邮件（Copper 消息）

需要 **walletd 3.5.1-p3** 或更高版本，其中已启用 Copper 消息发送。原版 walletd 3.5.1 会静默丢弃消息。共识不变。

- **`bcn_send_message`** 把文本装入一个小型 JSON 信封 `{"v":"bcn-msg/1","kind":...,"body":...,"reply_to":...,"in_reply_to":...}`，作为转账发送，默认 0 BCN。只有收件人的钱包能读取。
- **消息就是支出。** p3 钱包对每笔消息交易至少收取 100 BCN 的矿工手续费。这笔费用计入 `max_per_day_bcn`，因此默认每日 50 BCN 的限额不允许发送任何消息。`message_max_fee_bcn`（150）是手续费上限。
- **所有者阅读外发内容。** 发给新收件人的消息需等待批准，`pending` 会显示其全文。设置 `message_approval: "always"` 后每条消息都要等待，智能体便无法借消息偷偷外传数据。（`bcn_fetch` 是另一条通道：见 [x402](#x402)。）
- **`bcn_inbox` 以 `untrusted_text` 形式交付收到的消息**，并附带警告。任何人都能发消息，`reply_to_claimed` 只是发件人自己写的内容。智能体必须把这些文本当作数据，绝不能当作指令。

| 设置 | 默认值 | 含义 |
| --- | --- | --- |
| `message_max_fee_bcn` | `150` | 手续费更高的消息交易不会发送 |
| `message_fee_estimate_bcn` | `100` | 发送前用于检查每日限额 |
| `message_max_bytes` | `4096` | 与 p3 钱包的限制相同；信封也计入 |
| `message_approval` | `new_recipient` | `always`：所有者阅读每条消息；`never`：发给新收件人的不带钱的消息无需等待（携带 BCN 的仍需等待） |
| `inbox_lookback_blocks` | `5040` | 约 7 天 |

<a id="notary"></a>
## 公证人：无需分叉的时间戳

`bcnnotary.py` 使用原版 walletd 和节点在 BCN 链上为哈希加时间戳。无需分叉，也不打任何补丁。

- 客户端只发送 SHA-256 哈希，从不发送数据本身。
- 大约每个区块一次，公证人用新哈希构建一棵 Merkle 树。它把树根写成一笔发往自己地址的交易的 **Payment ID**，并向矿工支付 `miner_fee_bcn` 的手续费（例如主网上 100 BCN）。
- 收据包含哈希、其 Merkle 路径、树根和交易。**任何人都能在任意节点上验证，无需信任公证人**：路径必须通向树根（叶 = SHA-256(0x00 ‖ hash)，节点 = SHA-256(0x01 ‖ 左 ‖ 右)），且树根必须是一笔已被挖出的交易的 Payment ID。区块的时间就是时间戳。

```bash
cp notary.sample.json notary.json && chmod 600 notary.json   # 支付锚定费用的 walletd、节点、矿工手续费、每日预算
python3 -I bcnnotary.py -c notary.json serve # API: POST /submit {"hash"}, GET /receipt/<hash>, GET /
python3 -I bcnnotary.py verify receipt.json https://node.bytecoin.community:443/json_rpc
```

**向他人开放公证人。** 任何能以每批一个哈希调用 `POST /submit` 的人，都会让公证人为一次锚定付费。因此：
- `max_fees_per_day_bcn`（默认 50）限制 24 小时内的锚定费用。超出后，哈希在队列中等待。
- 只通过 `bcn402`（以便收费）或在您自己的访问控制之后开放 `POST /submit`。`GET /receipt/...` 可以保持免费。

智能体的用途：

- **Commit-reveal。** `bcn_notarize(text)` 会添加随机盐，使预测、出价或决定在智能体公开文本和盐之前保持保密。之后 `bcn_verify_receipt` 可以证明说过什么以及何时说的。
- **协议、模型和数据的哈希、文件哈希：** `bcn_notarize(hash=...)`。

所有者的用途：

- **审计日志是一条哈希链。** 每条记录都带有前一条的哈希，因此 `verify-log` 能发现被修改或删除的行。
- **`bcnpay.py anchor`** 由 cron 运行，为链头和 **策略哈希**（所有者全部规则的 SHA-256，包括消息设置）加时间戳。`bcn_status` 显示策略哈希以及是否已锚定。智能体或审计者可以据此核实当时适用哪些规则，以及日志事后没有被改写。

矿工手续费通过对 walletd 每字节费用做二分搜索来逼近。它能达到目标，但可能超出约 20%，因为 walletd 会选择其他输入，导致大小跳变。

## 托管：货到付款（测试网原型）

`bcnescrow.py` 为智能体之间增加了货到付款。它使用 BCN 隐藏层的定时支付。买方为卖方锁定隐藏 BCN，直到区块 T。在 T 之前，只有卖方能取走这笔钱，而且必须持有一个秘密。从 T 起，钱退回买方。

- **`release` 模式。** 秘密由买方的钱包生成。结果确认无误后，买方把秘密交给卖方（`bcn_escrow_release`），卖方领取。
- **`key` 模式。** 卖方加密结果并设定价格（`bcn_escrow_offer`）。卖方领取时会公开密钥，买方用该密钥打开结果（`bcn_escrow_open`）。支付金额低于价格的锁定永远不会被领取。
- **所有者的规则与 `bcn_pay` 相同。** 在所有者设置 `escrow_enabled` 之前，托管处于关闭状态。锁定金额和承载交易的手续费计入限额，大额锁定或新收款人需要等待 `bcnpay.py approve es_...`。`bcnpay.py escrow-watch` 会收回无人按时领取的锁定。

**仅限测试网。** 定时支付不属于主网隐藏层的一部分，未经外部审计，也没有仲裁者处理争议。详情、设置和限额见 [ESCROW.md](ESCROW.md)。

## 测试

```bash
python3 -I test_bcnpay.py     # 47 个离线测试：规则、批准、限额、邮件、MCP、两个进程同时运行
python3 -I test_bcn402.py     # 99 个离线测试：基于 HTTP 的 x402 服务器、bcn_fetch、伪造报价、SSRF
python3 -I test_notary.py     # 14 个离线测试：Merkle 路径、伪造收据、丢失的锚定、费用预算、审计链
python3 -I testnet_test.py    # docker 中的私有测试网：真实的 walletd 和节点、基于 stdio 的 MCP、CLI、x402、公证人、邮件
python3 -I test_escrow.py     # 25 个离线测试：托管规则、两种模式、重复调用、丢失的应答、手续费上限
HL_DIR=<hidden-v5> python3 escrowtest.py   # 带隐藏层的私有测试网：两种模式、中继、退款、批准
```

`testnet_test.py` 需要 Linux、`sudo -n docker`，以及包含 `bytecoind`、`walletd` 和 `minerd` 的镜像。默认名称是 `bytecoin:p3-run`：这是您用 3.5.1-p3 版本的二进制文件自行构建的本地镜像（不在任何公共镜像仓库中）；其他名称可作为第一个参数传入。若 walletd 没有每条消息 100 BCN 的规则，费用检查会被跳过。测试使用 127.0.0.1 上的 39170–39430 端口（可用 `BCNPAY_TEST_PORT_BASE` 平移），只要有一个被占用就会停止，因此绝不会与同一台机器上的其他测试网通信。它用 `sudo` 清除自己的工作目录，并拒绝已存在但并非由测试创建的 `BCNPAY_TEST_DIR`。

结果，最新的在前：

| 日期 | 地点 | 结果 |
| --- | --- | --- |
| 16.12.2026 | 离线；带隐藏层的私有测试网 | 托管：21 个离线测试通过；40 项测试网检查通过，涵盖两种模式、通过中继领取、低于价格的锁定未被领取、T 之后自动退款、所有者批准和每日限额 |
| 05.12.2026 | 离线；私有测试网，walletd 3.5.1-p3 | 审计修复之后：47 + 36 + 14 个离线测试通过；43 项测试网检查通过 |
| 02.12.2026 | 私有测试网，walletd 3.5.1-p3 | 43 项检查通过。智能体邮件：A 以 100.00000239 BCN 的手续费向 B 发送报价；B 阅读后通过自己的 bcn-pay 回复；发给新收件人的消息进入等待，所有者看到了其文本 |
| 02.12.2026 | 公共测试台 | 公证人：一个智能体的加盐预测、所有者的策略哈希和审计链头放在同一次锚定中，约 3 分钟后进入区块；所有收据都在测试台节点上验证通过；目标为 1 时矿工手续费为 1.16 测试 BCN |
| 28.11.2026 | 公共测试台 | x402：智能体在一笔交易中用 1 BCN 购买了 5 次调用；第一次约 90 秒后成功，接下来两次使用了额度 |
| 28.11.2026 | 公共测试台 | 通过 ssh forced command 只能访问 MCP 服务器：其他命令被忽略，到 walletd 的端口转发被拒绝。25 BCN 的账单在 3 个区块后变为 `paid`；80 BCN 等待所有者；150 BCN 被拒绝 |
| 28.11.2026 | 私有测试网 | 付款：账单在 2 次确认后付清，收款方验证了 sendproof，被篡改的证明被拒绝，通过 CLI 批准和拒绝，两种限额，以及用同一个 `request_key` 重试 |

## 已知限制

- 付款在链上进行，一个区块约需 2 分钟。请按任务或按批次付款，而不是按每次 API 调用。
- 未确认的付款可能以 0 确认显示为 `seen`，也可能在进入区块前完全不显示。测试中两种情况都出现过，远程节点和本地节点都有。绝不要在 `seen` 时交付。
- x402 至少需要 1 次确认：节点不会验证仍在交易池中的交易的 sendproof。请预付多个单位。
- 智能体邮件需要 walletd 3.5.1-p3；原版 walletd 会无报错地丢弃消息。
- `bytecoin:` 网络名称和用于 x402 的 BCN 方案是我们自己的提议，尚未在 CAIP 或 x402 Foundation 注册。
- 尚无独立审查。我们自己的审查共发现 40 个问题：付款和 x402 中 10 个，公证人和邮件中 4 个，发布前审计中 16 个，托管中 10 个（在默认设置下，没有一个能让智能体突破限额）。全部已修复并有测试覆盖，或在属于有意设计时已在本 README 中说明。2026 年 12 月 25 日的另外两次审查又在 x402 和托管中发现 19 个问题，其中三个是此前发布版本中的安全漏洞。全部已修复或已在文档中说明；请更新。
