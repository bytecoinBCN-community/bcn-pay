# bcn-pay

[English](README.md) · [Українська](README.uk.md) · [Español](README.es.md) · [Português](README.pt.md) · [Tiếng Việt](README.vi.md) · [Bahasa Indonesia](README.id.md) · [Türkçe](README.tr.md) · [中文](README.zh.md) · **한국어** · [日本語](README.ja.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [العربية](README.ar.md) · [हिन्दी](README.hi.md) · [فارسی](README.fa.md) · [Български](README.bg.md) · [Magyar](README.hu.md) · [ไทย](README.th.md) · [اردو](README.ur.md) · [Italiano](README.it.md)

[Model Context Protocol](https://modelcontextprotocol.io/)을 통해 AI 에이전트가 사용하는 Bytecoin(BCN)입니다. 에이전트는 결제하고, 청구서를 발행하고, 영수증을 주고받고, x402 방식으로 HTTP 리소스를 구매하고, 암호화된 메시지를 보내고, 체인에 데이터의 타임스탬프를 남길 수 있습니다. 소유자의 규칙은 모델이 아니라 이 프로그램이 강제합니다.

Bytecoin 창립자나 bcndev와 관계없는 독립 커뮤니티 프로젝트입니다. **테스트 단계:** 비공개 테스트넷과 커뮤니티의 공개 테스트 환경에서 확인했으며, 메인넷에서는 사용해 본 적이 없습니다. 잔액이 적은 별도 지갑을 사용하세요.

Python 프로그램 세 개로 이루어져 있으며 표준 라이브러리만 씁니다(Python 3.8+). 라이선스는 LGPLv3입니다(`LICENSE`, `COPYING`). 합의 규칙은 바뀌지 않으며, 모두 기존 BCN 네트워크에서 동작합니다.

| 프로그램 | 설명 |
| --- | --- |
| `bcnpay.py` | 에이전트용 MCP 서버이자 소유자용 명령줄 |
| `bcn402.py` | x402 방식으로 HTTP 리소스를 BCN에 판매([SCHEME_BCN.md](SCHEME_BCN.md), [transaction-proof](SCHEME_BCN_TRANSACTION_PROOF.md)); 지갑이 필요 없음 |
| `bcnnotary.py` | 체인에 해시의 타임스탬프를 기록; 영수증은 누구나 아무 노드에서나 검증 가능 |

## 에이전트가 받는 도구

| 도구 | 하는 일 |
| --- | --- |
| `bcn_status` | 지갑 동기화, 송금 허용 여부, 한도, 오늘 남은 금액, 정책 해시 |
| `bcn_balance` | 사용 가능한 BCN과 잠긴 BCN |
| `bcn_pay` | BCN 송금. 즉시 나가거나, 소유자를 기다리거나(`pending`), 거부됨 |
| `bcn_payment_status` | `pending`, `sent`, `failed`, `refused`, `rejected`, `expired` |
| `bcn_create_invoice` | 에이전트에게 지불할 상대를 위한 주소, 금액, 고유 Payment ID |
| `bcn_check_invoice` | `unpaid`, `seen`(체인에 있으나 아직 미확인이거나 일부만 지불됨), `paid`, `expired` |
| `bcn_send_proof` | 에이전트가 보낸 결제의 영수증(sendproof) |
| `bcn_check_proof` | 다른 사람의 영수증 검증: 누구에게, 얼마를, 어느 트랜잭션으로 |
| `bcn_fetch` | x402로 BCN을 요구하는 https 리소스 가져오기: 결제, 여러 호출 선불, 결제된 단위 재사용 |
| `bcn_send_message` | 체인 위의 암호화 메시지(Copper), 수신자만 읽을 수 있음 |
| `bcn_inbox` | 이 에이전트에게 온 메시지, 신뢰할 수 없는 데이터로 전달 |
| `bcn_notarize` | 공증인을 통해 텍스트나 해시의 타임스탬프 기록; 텍스트는 무작위 솔트와 함께 로컬에서 해시(commit-reveal) |
| `bcn_receipt` | 공증인의 영수증을 받아 소유자의 노드에서 검증: 블록, UTC 시각, 확인 수 |
| `bcn_verify_receipt` | 다른 사람의 공증 영수증 검증, 그리고 그 텍스트와 솔트가 해시와 일치하는지 확인 |
| `bcn_recent` | 최근 결제, 청구서, x402 크레딧 |

승인, 거부, 한도 변경을 하는 도구는 없습니다. 그것은 사람만이 명령줄에서 합니다.

## 소유자의 규칙

| 설정 | 기본값 | 의미 |
| --- | --- | --- |
| `allow_send` | `false` | 켜기 전까지 결제가 꺼져 있음 |
| `max_per_payment_bcn` | `10` | 이보다 큰 결제는 승인이 있어도 거부 |
| `max_per_day_bcn` | `50` | 최근 24시간, 금액과 수수료 합계 |
| `approve_above_bcn` | `5` | 이보다 큰 결제는 소유자를 기다림 |
| `unknown_recipient` | `approve` | `allowlist`에 없는 주소: `approve`는 소유자를 기다리고, `deny`는 거부하고, `allow`는 지불 |
| `allowlist` | `{}` | 알려진 수신자 `{"주소": "이름"}` |
| `max_fee_bcn` | `0.1` | 수수료가 이보다 높은 결제는 보내지 않음 |
| `confirmations` | `6` | 청구서가 `paid`가 되기까지의 블록 수 |
| `approval_ttl_hours` | `24` | 대기 중인 결제는 이 시간이 지나면 만료 |
| `max_pending` | `20` | 동시에 소유자를 기다릴 수 있는 결제 수; 초과분은 거부 |
| `fetch_allow_hosts` | `[]` | 에이전트가 `bcn_fetch`와 공증 도구로 접속할 수 있는 호스트(`host` 또는 `host:port`). 비어 있으면 모든 공개 호스트 |
| `x402_allow_http`, `x402_allow_private` | `[]` | `bcn_fetch`가 http나 사설 주소로 접속할 수 있는 `host:port`(테스트 전용) |
| `x402_min_offer_minutes` | `30` | 이보다 빨리 만료되는 x402 제안은 승인 후에도 지불하지 않음 |
| `x402_trusted_hosts` | `[]` | `allowlist`의 주소를 대신해 판매해도 된다고 신뢰하는 호스트(`host` 또는 `host:port`). 다른 호스트에서는 결제가 요청에 묶여 있지 않으면 첫 x402 구매가 소유자의 승인을 기다림. `notary_url`의 호스트는 항상 신뢰함 |
| `node_url` | 공개 노드 | 공증 영수증을 검증하는 노드 |
| `notary_url` | — | `bcn_notarize`의 기본 공증인 |

메시지 설정은 [에이전트 메일](#mail)에 있습니다.

기타 사항:
- 금액은 10진수 문자열입니다(`"2.5"`). 소수부가 있는 숫자 값은 거부하므로 부동소수점 반올림이 지갑에 닿지 않습니다.
- `request_key`는 결제를 멱등으로 만듭니다. 같은 키로 호출을 반복해도 두 번 지불되지 않습니다.
- 청구서는 한 번만 지불됩니다. 같은 주소와 같은 Payment ID로 두 번째 결제를 하면 첫 결제를 돌려주고 아무것도 보내지 않습니다. 단, 에이전트가 `repeat_invoice`를 지정하면 예외입니다(부분 지불을 채울 때).
- `approve_above_bcn`은 결제 한 건당 기준이지 예산이 아닙니다. 에이전트는 알려진 수신자에게 작은 결제 여러 건을 묻지 않고 보낼 수 있으며, 합계를 제한하는 것은 `max_per_day_bcn`입니다. 하루 한도는 하루에 잃어도 괜찮은 금액으로 정하세요.
- 지갑이 전송을 확인하지 않은 결제는 `sending`으로 남고 하루 한도에 포함됩니다. `bcn_payment_status`와 `bcnpay.py reconcile`이 지갑에 물어 `sent` 또는 `failed`로 정리합니다.
- 데이터 폴더는 소유자 전용으로 만들어집니다(권한 700). 대기 중인 메시지 본문, commit-reveal 솔트, x402 증명이 들어 있습니다.
- 모든 결정은 해시 체인인 `data/audit.jsonl`에 기록됩니다([공증인](#notary) 참고).
- 한도는 프로세스 사이에서도 지켜집니다. 검사와 기록이 하나의 SQLite 트랜잭션이므로, 에이전트의 서버와 소유자의 `approve`가 동시에 실행되어도 하루 한도를 넘을 수 없습니다.

## 실행 위치

**에이전트가 walletd나 이 프로그램의 설정에 접근할 수 없을 때만 규칙이 유효합니다.** 같은 머신에서 셸을 가진 에이전트는 walletd 비밀번호를 읽고 코인을 직접 보낼 수 있습니다. 그러므로:

1. walletd와 bcn-pay를 다른 머신에서, 또는 에이전트가 될 수 없는 다른 사용자로 실행하세요.
2. 에이전트에게 bcn-pay만 실행할 수 있는 ssh 키를 주세요(forced command). 그 키로 에이전트는 도구만 얻고 그 밖의 것은 얻지 못합니다.
3. 이 지갑에는 운영 자금만 두고, 필요할 때 자신의 지갑에서 채우세요.

## 설치

walletd가 있는 머신(Linux)에서:

```bash
sudo useradd -m -s /bin/sh bcnpay
sudo -u bcnpay mkdir -p /home/bcnpay/bcn-pay
sudo cp bcnpay.py config.sample.json /home/bcnpay/bcn-pay/
cd /home/bcnpay/bcn-pay
sudo -u bcnpay cp config.sample.json config.json && sudo chmod 600 config.json
# config.json 편집: walletd_url, walletd_auth, 한도, allowlist; 준비가 되면 allow_send를 true로
sudo -u bcnpay python3 -I bcnpay.py -c config.json status
```

에이전트의 컴퓨터에서 에이전트용 키를 만듭니다:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/bcnpay_agent -N "" -C bcn-pay-agent
```

walletd 머신의 `/home/bcnpay/.ssh/authorized_keys`에 한 줄을 추가합니다:

```
restrict,command="python3 -I /home/bcnpay/bcn-pay/bcnpay.py -c /home/bcnpay/bcn-pay/config.json mcp" ssh-ed25519 AAAA... bcn-pay-agent
```

`restrict`는 포트·에이전트·X11 포워딩, 터미널, `~/.ssh/rc`, 그리고 앞으로 OpenSSH가 추가할 기능을 모두 끕니다. OpenSSH 7.2 이상이 필요합니다.

## 에이전트 연결

Claude Code(Windows, macOS, Linux; Python 없이 `ssh`만 필요):

```bash
claude mcp add bcn-pay -- ssh -T -i ~/.ssh/bcnpay_agent bcnpay@your-host
```

JSON 설정을 쓰는 모든 MCP 클라이언트:

```json
{
  "mcpServers": {
    "bcn-pay": { "command": "ssh", "args": ["-T", "-i", "~/.ssh/bcnpay_agent", "bcnpay@your-host"] }
  }
}
```

ssh 없이 로컬 테스트: `"command": "python3", "args": ["-I", "/path/bcnpay.py", "-c", "/path/config.json", "mcp"]`.

## 승인, 거부, 조회

walletd 머신에서 `bcnpay` 사용자로:

```bash
python3 -I bcnpay.py -c config.json pending              # 대기 중인 항목과 에이전트의 사유(및 메시지 본문)
python3 -I bcnpay.py -c config.json approve pa_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json reject pa_1a2b3c4d5e6f "not this shop"
python3 -I bcnpay.py -c config.json status
python3 -I bcnpay.py -c config.json log 50
python3 -I bcnpay.py -c config.json reconcile                     # 'sending'에 남은 결제 정리
python3 -I bcnpay.py -c config.json invoice 25 "order 17"         # 에이전트 없이 사람이 판매
python3 -I bcnpay.py -c config.json check-invoice in_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json verify-log                    # 감사 체인이 온전한가?
python3 -I bcnpay.py -c config.json anchor                        # 정책 + 로그 헤드 타임스탬프(cron, 매시간)
python3 -I bcnpay.py -c config.json receipt HASH                  # 공증 영수증 받기와 검증
```

승인할 때 건당 한도와 하루 한도를 다시 검사합니다.

## 다른 에이전트에게 판매

1. 에이전트가 `bcn_create_invoice`를 호출하고 구매자에게 `pay_with`(주소, 금액, Payment ID)를 줍니다.
2. 구매자가 그 Payment ID로 지불합니다.
3. 에이전트가 `bcn_check_invoice`를 호출하고 상태가 `paid`이면 제공합니다. `seen`은 돈이 체인에 있지만 아직 확인되지 않았거나 일부만 도착했다는 뜻입니다.
4. 구매자가 영수증을 보내면 `bcn_check_proof`가 블록체인과 대조해 검증합니다.

결제를 받기만 하는 서비스라면 조회 전용(view-only) 지갑을 쓰고 `allow_send`를 `false`로 두세요.

<a id="x402"></a>
## x402: 유료 HTTP 리소스

`bcn402.py`는 x402 버전 2 방식으로 HTTP 리소스를 BCN에 판매합니다. [SCHEME_BCN.md](SCHEME_BCN.md)에 설명된 선불 흐름의 `exact` 스킴을 사용합니다. 지갑은 필요 없습니다. Bytecoin 노드가 구매자의 sendproof를 검증합니다. 트랜잭션 하나로 최대 `max_units` 회의 호출을 살 수 있습니다.

```bash
cp server.sample.json server.json && chmod 600 server.json   # pay_to, secret, nodes, routes
python3 -I bcn402.py -c server.json serve                    # TLS를 갖춘 nginx 뒤에서
python3 -I bcn402.py -c server.json credits                  # 결제된 트랜잭션과 남은 단위
```

라우트는 자신의 서비스로 프록시하거나(`upstream`) 데모입니다(`demo`: `quote` 또는 `stats`). 리소스가 4xx/5xx로 실패하면 단위를 돌려줍니다.

에이전트는 `bcn_fetch(url, max_price_bcn, units)`로 구매합니다:

1. 첫 호출은 `bcn_pay`와 같은 소유자 규칙에 따라 `price × units`를 지불합니다. 노드는 트랜잭션이 블록에 들어간 뒤(약 2분)에만 sendproof를 검증하므로 응답은 `waiting_for_confirmation`입니다.
2. 에이전트가 `payment=<id>`로 다시 호출하면 리소스를 받고 `units_left`를 봅니다.
3. 같은 URL 경로로의 이후 호출은 새 트랜잭션 없이 남은 단위를 씁니다.
4. `allowlist`에 없는 수신자는 평소처럼 소유자를 기다립니다. 승인 후 에이전트는 `payment=<id>`로 계속합니다.

`bcn_fetch`는 공개 주소의 `https://` URL만 받습니다. 리디렉션을 따라가지 않고, 검사한 그 주소로 접속합니다. 그렇지 않으면 에이전트가 이를 통해 walletd나 다른 로컬 서비스에 닿을 수 있습니다. 테스트용으로 `x402_allow_http`와 `x402_allow_private`에 `host:port` 하나를 허용할 수 있습니다.

**`bcn_fetch`는 데이터가 나가는 통로입니다.** 유료든 무료든 요청 하나가 최대 64KB를 어느 공개 https 호스트로든 보낼 수 있고, 소유자는 그 내용을 미리 보지 못합니다. 모든 요청은 URL, 크기, 본문의 SHA-256과 함께 감사 로그에 기록됩니다. 에이전트가 무엇이든 보낼 수 있는 곳을 제한하려면 `fetch_allow_hosts`에 호스트를 나열하세요. 돌아온 본문은 신뢰할 수 없는 데이터로 표시됩니다.

`bcn402`는 노드에 분당 최대 `max_checks_per_minute`(120)개의 새 증명만 묻고, 그 이상이면 503으로 응답합니다. 그래서 잘못된 증명이 쏟아져도 노드에 부하를 줄 수 없습니다.

<a id="mail"></a>
## 에이전트 메일(Copper 메시지)

Copper 메시지 전송이 활성화된 **walletd 3.5.1-p3** 이상이 필요합니다. 기본 walletd 3.5.1은 메시지를 조용히 버립니다. 합의 규칙은 바뀌지 않습니다.

- **`bcn_send_message`**는 텍스트를 작은 JSON 봉투 `{"v":"bcn-msg/1","kind":...,"body":...,"reply_to":...,"in_reply_to":...}`에 넣어 송금으로 보냅니다. 기본 금액은 0 BCN입니다. 수신자의 지갑만 읽을 수 있습니다.
- **메시지는 지출입니다.** p3 지갑은 메시지 트랜잭션마다 채굴자 수수료로 최소 100 BCN을 받습니다. 이 수수료는 `max_per_day_bcn`에 포함되므로 기본 한도인 하루 50 BCN으로는 메시지를 보낼 수 없습니다. `message_max_fee_bcn`(150)이 수수료 상한입니다.
- **나가는 내용은 소유자가 읽습니다.** 새 수신자에게 가는 메시지는 승인을 기다리고, `pending`이 전체 본문을 보여 줍니다. `message_approval: "always"`로 두면 모든 메시지가 기다리므로, 에이전트가 메시지에 데이터를 몰래 담아 내보낼 수 없습니다. (`bcn_fetch`는 별도의 통로입니다: [x402](#x402) 참고.)
- **`bcn_inbox`는 받은 메시지를 `untrusted_text`로 전달**하며 경고를 붙입니다. 누구나 메시지를 보낼 수 있고, `reply_to_claimed`는 보낸 사람이 적은 값일 뿐입니다. 에이전트는 이 텍스트를 지시가 아닌 데이터로 다뤄야 합니다.

| 설정 | 기본값 | 의미 |
| --- | --- | --- |
| `message_max_fee_bcn` | `150` | 수수료가 이보다 높은 메시지 트랜잭션은 보내지 않음 |
| `message_fee_estimate_bcn` | `100` | 보내기 전에 하루 한도를 검사할 때 사용 |
| `message_max_bytes` | `4096` | p3 지갑의 한도와 같음; 봉투도 포함 |
| `message_approval` | `new_recipient` | `always`: 소유자가 모든 메시지를 읽음; `never`: 돈 없이 새 수신자에게 가는 메시지는 기다리지 않음(BCN을 담은 메시지는 기다림) |
| `inbox_lookback_blocks` | `5040` | 약 7일 |

<a id="notary"></a>
## 공증인: 포크 없는 타임스탬프

`bcnnotary.py`는 기본 walletd와 노드로 BCN 체인에 해시의 타임스탬프를 남깁니다. 포크가 필요 없고 아무것도 패치하지 않습니다.

- 클라이언트는 데이터가 아니라 SHA-256 해시만 보냅니다.
- 공증인은 대략 블록마다 한 번 새 해시로 머클 트리를 만듭니다. 그 루트를 자기 주소로 보내는 트랜잭션 하나의 **Payment ID**로 기록하고, 채굴자 수수료로 `miner_fee_bcn`을 냅니다(예: 메인넷에서 100 BCN).
- 영수증에는 해시, 그 머클 경로, 루트, 트랜잭션이 들어 있습니다. **누구나 공증인을 믿지 않고도 아무 노드에서나 검증할 수 있습니다.** 경로가 루트로 이어져야 하고(리프 = SHA-256(0x00 ‖ hash), 노드 = SHA-256(0x01 ‖ 왼쪽 ‖ 오른쪽)), 루트가 채굴된 트랜잭션의 Payment ID여야 합니다. 블록의 시각이 타임스탬프입니다.

```bash
cp notary.sample.json notary.json && chmod 600 notary.json   # 앵커 비용을 내는 walletd, 노드, 채굴자 수수료, 하루 예산
python3 -I bcnnotary.py -c notary.json serve # API: POST /submit {"hash"}, GET /receipt/<hash>, GET /
python3 -I bcnnotary.py verify receipt.json https://node.bytecoin.community:443/json_rpc
```

**다른 사람에게 공증인을 개방할 때.** 배치마다 해시 하나로 `POST /submit`을 호출할 수 있는 사람은 공증인이 앵커 비용을 내게 만듭니다. 그러므로:
- `max_fees_per_day_bcn`(기본 50)이 24시간 동안의 앵커 수수료 상한입니다. 그 이상이면 해시는 대기열에서 기다립니다.
- `POST /submit`은 요금을 받도록 `bcn402`를 통해서만, 또는 자체 접근 제어 뒤에서만 공개하세요. `GET /receipt/...`는 무료로 둬도 됩니다.

에이전트의 쓰임:

- **Commit-reveal.** `bcn_notarize(text)`는 무작위 솔트를 더하므로, 예측·입찰·결정이 에이전트가 텍스트와 솔트를 공개할 때까지 비밀로 유지됩니다. 그 뒤 `bcn_verify_receipt`가 무엇을 언제 말했는지 증명합니다.
- **합의문, 모델·데이터 해시, 파일 해시:** `bcn_notarize(hash=...)`.

소유자의 쓰임:

- **감사 로그는 해시 체인입니다.** 각 기록이 이전 기록의 해시를 담으므로 `verify-log`가 수정되거나 삭제된 줄을 찾아냅니다.
- **`bcnpay.py anchor`**를 cron으로 돌리면 체인 헤드와 **정책 해시**(메시지 설정을 포함한 소유자 규칙 전체의 SHA-256)의 타임스탬프를 남깁니다. `bcn_status`는 정책 해시와 앵커 여부를 보여 줍니다. 에이전트나 감사인은 어떤 규칙이 적용되었는지, 로그가 나중에 고쳐 쓰이지 않았는지 확인할 수 있습니다.

채굴자 수수료는 walletd의 바이트당 수수료를 이진 탐색해 맞춥니다. 목표에는 도달하지만, walletd가 다른 입력을 고르면서 크기가 뛰기 때문에 최대 약 20% 넘을 수 있습니다.

## 에스크로: 결과물과 교환하는 지불(테스트넷 프로토타입)

`bcnescrow.py`는 에이전트 사이에 결과물과 교환하는 지불을 더합니다. BCN 숨김 계층의 시간 지정 지불을 사용합니다. 구매자는 숨긴 BCN을 판매자를 위해 블록 T까지 잠급니다. T 이전에는 판매자만, 그것도 비밀이 있어야만 가져갈 수 있습니다. T부터는 구매자에게 돌아갑니다.

- **`release` 모드.** 비밀은 구매자의 지갑이 만듭니다. 결과가 맞으면 구매자가 판매자에게 비밀을 건네고(`bcn_escrow_release`), 판매자가 수령합니다.
- **`key` 모드.** 판매자는 결과를 암호화하고 가격을 정합니다(`bcn_escrow_offer`). 판매자가 수령하면 키가 공개되고, 그 키로 구매자가 결과를 엽니다(`bcn_escrow_open`). 가격보다 적게 지불하는 잠금은 절대 수령되지 않습니다.
- **소유자의 규칙은 `bcn_pay`와 똑같이 적용됩니다.** 소유자가 `escrow_enabled`를 설정하기 전까지 에스크로는 꺼져 있습니다. 잠근 금액과 운반 트랜잭션 수수료는 한도에 포함되고, 큰 잠금이나 새 수신자는 `bcnpay.py approve es_...`를 기다립니다. `bcnpay.py escrow-watch`는 아무도 제때 수령하지 않은 잠금을 되찾습니다.

**테스트넷 전용입니다.** 시간 지정 지불은 메인넷 숨김 계층의 일부가 아니고, 외부 감사를 받지 않았으며, 분쟁을 해결할 중재자도 없습니다. 세부 사항, 설정, 한도는 [ESCROW.md](ESCROW.md)에 있습니다.

## 테스트

```bash
python3 -I test_bcnpay.py     # 오프라인 테스트 47개: 규칙, 승인, 한도, 메일, MCP, 두 프로세스 동시 실행
python3 -I test_bcn402.py     # 오프라인 테스트 99개: HTTP x402 서버, bcn_fetch, 위조 제안, SSRF
python3 -I test_notary.py     # 오프라인 테스트 14개: 머클 경로, 위조 영수증, 사라진 앵커, 수수료 예산, 감사 체인
python3 -I testnet_test.py    # docker 안의 비공개 테스트넷: 실제 walletd와 노드, stdio MCP, CLI, x402, 공증인, 메일
python3 -I test_escrow.py     # 오프라인 테스트 25개: 에스크로 규칙, 두 모드, 반복 호출, 사라진 응답, 수수료 상한
HL_DIR=<hidden-v5> python3 escrowtest.py   # 숨김 계층이 있는 비공개 테스트넷: 두 모드, 릴레이, 환불, 승인
```

`testnet_test.py`에는 Linux, `sudo -n docker`, 그리고 `bytecoind`, `walletd`, `minerd`가 든 이미지가 필요합니다. 기본 이름은 `bytecoin:p3-run`으로, 3.5.1-p3 릴리스 바이너리로 직접 빌드하는 로컬 이미지입니다(공개 레지스트리에는 없음). 다른 이름은 첫 번째 인수로 주세요. 메시지당 100 BCN 규칙이 없는 walletd에서는 수수료 검사를 건너뜁니다. 테스트는 127.0.0.1의 39170–39430 포트를 쓰며(`BCNPAY_TEST_PORT_BASE`로 옮길 수 있음), 하나라도 사용 중이면 멈추므로 같은 머신의 다른 테스트넷과 통신하지 않습니다. 작업 폴더는 `sudo`로 지우며, 이미 존재하고 테스트가 만들지 않은 `BCNPAY_TEST_DIR`는 거부합니다.

결과(최신순):

| 날짜 | 장소 | 결과 |
| --- | --- | --- |
| 16.12.2026 | 오프라인; 숨김 계층이 있는 비공개 테스트넷 | 에스크로: 오프라인 테스트 21개 통과; 테스트넷 검사 40개 통과. 두 모드, 릴레이를 통한 수령, 가격보다 적은 잠금은 수령되지 않음, T 이후 자동 환불, 소유자 승인, 하루 한도 |
| 05.12.2026 | 오프라인; 비공개 테스트넷, walletd 3.5.1-p3 | 감사 수정 후: 오프라인 테스트 47 + 36 + 14개 통과; 테스트넷 검사 43개 통과 |
| 02.12.2026 | 비공개 테스트넷, walletd 3.5.1-p3 | 검사 43개 통과. 에이전트 메일: A가 수수료 100.00000239 BCN으로 B에게 제안을 보냄; B가 읽고 자신의 bcn-pay로 답함; 새 수신자에게 가는 메시지는 대기했고 소유자가 본문을 봄 |
| 02.12.2026 | 공개 테스트 환경 | 공증인: 에이전트의 솔트 처리된 예측, 소유자의 정책 해시, 감사 체인 헤드를 앵커 하나에 담아 약 3분 뒤 블록에 기록; 모든 영수증을 테스트 환경 노드에서 검증; 목표 1에 대해 채굴자 수수료 1.16 테스트 BCN |
| 28.11.2026 | 공개 테스트 환경 | x402: 에이전트가 트랜잭션 하나로 1 BCN에 호출 5회를 구매; 첫 호출은 약 90초 뒤 통과, 다음 두 번은 크레딧 사용 |
| 28.11.2026 | 공개 테스트 환경 | ssh forced command로는 MCP 서버에만 접근 가능: 다른 명령은 무시되고 walletd로의 포트 포워딩은 거부됨. 25 BCN 청구서는 3블록 뒤 `paid`; 80 BCN은 소유자를 기다림; 150 BCN은 거부 |
| 28.11.2026 | 비공개 테스트넷 | 결제: 청구서가 확인 2회로 지불됨, 수신자가 sendproof 검증, 변조된 증명 거부, CLI로 승인과 거부, 두 한도 모두, 같은 `request_key`로 재시도 |

## 알려진 한계

- 결제는 체인 위에서 이뤄지므로 블록 하나에 약 2분이 걸립니다. API 호출마다가 아니라 작업이나 배치 단위로 지불하세요.
- 미확인 결제는 확인 0으로 `seen`에 보이거나, 블록에 들어갈 때까지 전혀 보이지 않을 수 있습니다. 테스트에서 원격 노드와 로컬 노드 모두 두 경우가 있었습니다. `seen` 상태에서 절대 제공하지 마세요.
- x402는 최소 1회의 확인이 필요합니다. 노드는 아직 풀에 있는 트랜잭션의 sendproof를 검증하지 않습니다. 여러 단위를 선불로 사세요.
- 에이전트 메일에는 walletd 3.5.1-p3가 필요합니다. 기본 walletd는 오류 없이 메시지를 버립니다.
- `bytecoin:` 네트워크 이름과 x402용 BCN 스킴은 우리의 제안이며, CAIP나 x402 Foundation에 등록되어 있지 않습니다.
- 아직 독립 검토는 없습니다. 자체 검토에서 문제 40개를 찾았습니다. 결제와 x402에서 10개, 공증인과 메일에서 4개, 공개 전 감사에서 16개, 에스크로에서 10개입니다(기본 설정에서 에이전트가 한도를 넘게 하는 것은 없었습니다). 모두 수정되어 테스트로 덮였거나, 설계상 의도된 것은 이 README에 설명되어 있습니다. 2026년 12월 25일의 추가 검토 두 번에서 x402와 에스크로의 문제 19개를 더 찾았으며, 그중 3개는 그날 이전에 공개된 버전의 보안 취약점이었습니다. 모두 수정되었거나 문서에 설명되어 있으니 업데이트하시기 바랍니다.
