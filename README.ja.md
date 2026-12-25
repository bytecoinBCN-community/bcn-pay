# bcn-pay

[English](README.md) · [Українська](README.uk.md) · [Español](README.es.md) · [Português](README.pt.md) · [Tiếng Việt](README.vi.md) · [Bahasa Indonesia](README.id.md) · [Türkçe](README.tr.md) · [中文](README.zh.md) · [한국어](README.ko.md) · **日本語** · [Deutsch](README.de.md) · [Français](README.fr.md) · [العربية](README.ar.md) · [हिन्दी](README.hi.md) · [فارسی](README.fa.md) · [Български](README.bg.md) · [Magyar](README.hu.md) · [ไทย](README.th.md) · [اردو](README.ur.md) · [Italiano](README.it.md)

[Model Context Protocol](https://modelcontextprotocol.io/) を通じて AI エージェントが使う Bytecoin（BCN）です。エージェントは支払い、請求書の発行、領収書のやり取り、x402 による HTTP リソースの購入、暗号化メッセージの送信、チェーン上でのデータのタイムスタンプ付与ができます。所有者のルールはモデルではなく、このプログラムが強制します。

Bytecoin の創設者や bcndev とは関係のない、独立したコミュニティプロジェクトです。**テスト段階：** プライベートテストネットとコミュニティの公開テスト環境で確認済みで、メインネットでは一度も使っていません。残高の少ない専用ウォレットを使ってください。

Python プログラム 3 本で、標準ライブラリのみを使います（Python 3.8 以上）。ライセンスは LGPLv3（`LICENSE` と `COPYING`）。コンセンサスは変更しません。すべて既存の BCN ネットワーク上で動きます。

| プログラム | 内容 |
| --- | --- |
| `bcnpay.py` | エージェント用の MCP サーバーと、所有者用のコマンドライン |
| `bcn402.py` | x402 で HTTP リソースを BCN で販売（[SCHEME_BCN.md](SCHEME_BCN.md), [transaction-proof](SCHEME_BCN_TRANSACTION_PROOF.md)）。ウォレット不要 |
| `bcnnotary.py` | チェーン上でハッシュにタイムスタンプを付与。領収書は誰でもどのノードでも検証可能 |

## エージェントが使えるツール

| ツール | 機能 |
| --- | --- |
| `bcn_status` | ウォレットの同期状態、送金の可否、上限、今日の残り、ポリシーハッシュ |
| `bcn_balance` | 使用可能な BCN とロック中の BCN |
| `bcn_pay` | BCN を送る。即時送金、所有者待ち（`pending`）、または拒否 |
| `bcn_payment_status` | `pending`、`sent`、`failed`、`refused`、`rejected`、`expired` |
| `bcn_create_invoice` | エージェントに支払う相手のためのアドレス、金額、一意の Payment ID |
| `bcn_check_invoice` | `unpaid`、`seen`（チェーン上にあるが未確認、または一部のみ支払い済み）、`paid`、`expired` |
| `bcn_send_proof` | エージェントが送った支払いの領収書（sendproof） |
| `bcn_check_proof` | 他者の領収書を検証：誰に、いくら、どのトランザクションで |
| `bcn_fetch` | x402 で BCN を要求する https リソースを取得：支払い、複数回分の前払い、支払い済み単位の再利用 |
| `bcn_send_message` | チェーン上の暗号化メッセージ（Copper）。受信者だけが読める |
| `bcn_inbox` | このエージェント宛てのメッセージ。信頼できないデータとして渡される |
| `bcn_notarize` | 公証人を通じてテキストやハッシュにタイムスタンプを付与。テキストはランダムなソルト付きでローカルでハッシュ化（コミット・リビール） |
| `bcn_receipt` | 公証人の領収書を取得し、所有者のノードで検証：ブロック、UTC 時刻、確認数 |
| `bcn_verify_receipt` | 他者の公証領収書を検証し、そのテキストとソルトがハッシュに一致するか確認 |
| `bcn_recent` | 最近の支払い、請求書、x402 クレジット |

承認、拒否、上限変更のためのツールはありません。それは人だけが、コマンドラインで行います。

## 所有者のルール

| 設定 | 既定値 | 意味 |
| --- | --- | --- |
| `allow_send` | `false` | 有効にするまで支払いはオフ |
| `max_per_payment_bcn` | `10` | これを超える支払いは承認があっても拒否 |
| `max_per_day_bcn` | `50` | 直近 24 時間の金額と手数料の合計 |
| `approve_above_bcn` | `5` | これを超える支払いは所有者を待つ |
| `unknown_recipient` | `approve` | `allowlist` にないアドレス：`approve` は所有者を待ち、`deny` は拒否、`allow` は支払う |
| `allowlist` | `{}` | 既知の受取人の `{"アドレス": "ラベル"}` |
| `max_fee_bcn` | `0.1` | 手数料がこれより高い支払いは送らない |
| `confirmations` | `6` | 請求書が `paid` になるまでのブロック数 |
| `approval_ttl_hours` | `24` | 待機中の支払いはこの時間で失効 |
| `max_pending` | `20` | 同時に所有者を待てる支払いの数。超えた分は拒否 |
| `fetch_allow_hosts` | `[]` | エージェントが `bcn_fetch` と公証ツールで接続できるホスト（`host` または `host:port`）。空なら任意の公開ホスト |
| `x402_allow_http`, `x402_allow_private` | `[]` | `bcn_fetch` が http やプライベートアドレスで接続できる `host:port`（テスト専用） |
| `x402_min_offer_minutes` | `30` | これより早く失効する x402 オファーは、承認後でも支払わない |
| `x402_trusted_hosts` | `[]` | `allowlist` のアドレスの代わりに販売することを信頼するホスト（`host` または `host:port`）。それ以外のホストでは、支払いがリクエストに結び付けられていない限り、最初の x402 購入は所有者の承認を待つ。`notary_url` のホストは常に信頼される |
| `node_url` | 公開ノード | 公証領収書を検証するノード |
| `notary_url` | — | `bcn_notarize` の既定の公証人 |

メッセージの設定は [エージェントメール](#mail) にあります。

その他：
- 金額は 10 進数の文字列です（`"2.5"`）。小数部のある数値は拒否するので、浮動小数点の丸めがウォレットに届くことはありません。
- `request_key` は支払いを冪等にします。同じキーで呼び出しを繰り返しても二重に支払うことはありません。
- 請求書は一度だけ支払われます。同じアドレス・同じ Payment ID への 2 回目の支払いは最初の支払いを返し、何も送りません。ただしエージェントが `repeat_invoice` を指定した場合は別です（一部支払いの追加）。
- `approve_above_bcn` は 1 回の支払いごとのしきい値で、予算ではありません。エージェントは既知の受取人に小さな支払いを何度も確認なしで送れます。合計を制限するのは `max_per_day_bcn` です。1 日に失っても構わない額を日次上限にしてください。
- ウォレットが送信を確認しなかった支払いは `sending` のまま残り、日次上限に数えられます。`bcn_payment_status` と `bcnpay.py reconcile` がウォレットに問い合わせ、`sent` か `failed` に確定させます。
- データフォルダーは所有者専用で作られます（モード 700）。待機中のメッセージ本文、コミット・リビールのソルト、x402 の証明が入っています。
- すべての判断はハッシュチェーンである `data/audit.jsonl` に記録されます（[公証人](#notary) を参照）。
- 上限はプロセスをまたいでも守られます。確認と書き込みは 1 つの SQLite トランザクションなので、エージェントのサーバーと所有者の `approve` が同時に動いても日次上限は超えません。

## 動かす場所

**エージェントが walletd にもこのプログラムの設定にも触れられない場合にのみ、ルールは有効です。** 同じマシンでシェルを持つエージェントは、walletd のパスワードを読んで直接コインを送れてしまいます。そのため：

1. walletd と bcn-pay は別のマシンで、またはエージェントがなれない別ユーザーで動かしてください。
2. エージェントには bcn-pay しか起動できない ssh 鍵（forced command）を渡してください。その鍵で得られるのはツールだけです。
3. このウォレットには運転資金だけを置き、必要に応じて自分のウォレットから補充してください。

## インストール

walletd のあるマシン（Linux）で：

```bash
sudo useradd -m -s /bin/sh bcnpay
sudo -u bcnpay mkdir -p /home/bcnpay/bcn-pay
sudo cp bcnpay.py config.sample.json /home/bcnpay/bcn-pay/
cd /home/bcnpay/bcn-pay
sudo -u bcnpay cp config.sample.json config.json && sudo chmod 600 config.json
# config.json を編集：walletd_url、walletd_auth、上限、allowlist。準備ができたら allow_send を true に
sudo -u bcnpay python3 -I bcnpay.py -c config.json status
```

エージェントのコンピューターでエージェント用の鍵を作ります：

```bash
ssh-keygen -t ed25519 -f ~/.ssh/bcnpay_agent -N "" -C bcn-pay-agent
```

walletd マシンの `/home/bcnpay/.ssh/authorized_keys` に 1 行追加します：

```
restrict,command="python3 -I /home/bcnpay/bcn-pay/bcnpay.py -c /home/bcnpay/bcn-pay/config.json mcp" ssh-ed25519 AAAA... bcn-pay-agent
```

`restrict` はポート・エージェント・X11 転送、端末、`~/.ssh/rc`、そして今後 OpenSSH が追加する機能をすべて無効にします。OpenSSH 7.2 以上が必要です。

## エージェントの接続

Claude Code（Windows、macOS、Linux。Python は不要で `ssh` だけが必要）：

```bash
claude mcp add bcn-pay -- ssh -T -i ~/.ssh/bcnpay_agent bcnpay@your-host
```

JSON 設定を使う任意の MCP クライアント：

```json
{
  "mcpServers": {
    "bcn-pay": { "command": "ssh", "args": ["-T", "-i", "~/.ssh/bcnpay_agent", "bcnpay@your-host"] }
  }
}
```

ssh なしのローカルテスト：`"command": "python3", "args": ["-I", "/path/bcnpay.py", "-c", "/path/config.json", "mcp"]`。

## 承認・拒否・確認

walletd マシンで、`bcnpay` ユーザーとして：

```bash
python3 -I bcnpay.py -c config.json pending              # 待機中の項目とエージェントの理由（とメッセージ本文）
python3 -I bcnpay.py -c config.json approve pa_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json reject pa_1a2b3c4d5e6f "not this shop"
python3 -I bcnpay.py -c config.json status
python3 -I bcnpay.py -c config.json log 50
python3 -I bcnpay.py -c config.json reconcile                     # 'sending' のまま残った支払いを確定
python3 -I bcnpay.py -c config.json invoice 25 "order 17"         # エージェントなしで人が販売
python3 -I bcnpay.py -c config.json check-invoice in_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json verify-log                    # 監査チェーンは無傷か？
python3 -I bcnpay.py -c config.json anchor                        # ポリシーとログ先頭のタイムスタンプ（cron、毎時）
python3 -I bcnpay.py -c config.json receipt HASH                  # 公証領収書を取得して検証
```

承認時には 1 回あたりの上限と日次上限が再確認されます。

## 他のエージェントへの販売

1. エージェントが `bcn_create_invoice` を呼び、買い手に `pay_with`（アドレス、金額、Payment ID）を渡します。
2. 買い手はその Payment ID で支払います。
3. エージェントが `bcn_check_invoice` を呼び、状態が `paid` なら提供します。`seen` は、お金がチェーン上にあるがまだ確認されていないか、一部しか届いていないことを意味します。
4. 買い手が領収書を送ってきたら、`bcn_check_proof` がブロックチェーンと照合します。

受け取るだけのサービスなら、閲覧専用（view-only）ウォレットを使い、`allow_send` は `false` のままにしてください。

<a id="x402"></a>
## x402：有料 HTTP リソース

`bcn402.py` は x402 バージョン 2 で HTTP リソースを BCN で販売します。[SCHEME_BCN.md](SCHEME_BCN.md) に記した前払いフローの `exact` スキームを使います。ウォレットは不要で、Bytecoin のノードが買い手の sendproof を検証します。1 つのトランザクションで最大 `max_units` 回分を購入できます。

```bash
cp server.sample.json server.json && chmod 600 server.json   # pay_to, secret, nodes, routes
python3 -I bcn402.py -c server.json serve                    # TLS 付き nginx の背後で
python3 -I bcn402.py -c server.json credits                  # 支払い済みトランザクションと残り単位
```

ルートは自分のサービスへのプロキシ（`upstream`）か、デモ（`demo`：`quote` または `stats`）です。リソースが 4xx/5xx で失敗すると単位は返却されます。

エージェントは `bcn_fetch(url, max_price_bcn, units)` で購入します：

1. 最初の呼び出しは `bcn_pay` と同じ所有者のルールで `price × units` を支払います。ノードはトランザクションがブロックに入ってから（約 2 分）しか sendproof を検証しないため、応答は `waiting_for_confirmation` です。
2. エージェントは `payment=<id>` を付けて再度呼び出し、リソースを受け取り、`units_left` を確認します。
3. 同じ URL パスへのその後の呼び出しは、新しいトランザクションなしで残りの単位を使います。
4. `allowlist` にない受取人は、通常どおり所有者を待ちます。承認後、エージェントは `payment=<id>` で続けます。

`bcn_fetch` は公開アドレス上の `https://` URL だけを受け付けます。リダイレクトには従わず、確認したアドレスに接続します。そうしないと、エージェントがこれを経由して walletd や他のローカルサービスに届いてしまいます。テストでは `x402_allow_http` と `x402_allow_private` に `host:port` を 1 つ許可できます。

**`bcn_fetch` はデータの出口です。** 有料でも無料でも、1 回のリクエストで最大 64 KB を任意の公開 https ホストへ送れ、所有者は事前にその内容を見られません。すべてのリクエストは URL、サイズ、本文の SHA-256 とともに監査ログに記録されます。エージェントが何かを送れる先そのものを制限するには、`fetch_allow_hosts` にホストを列挙してください。返ってきた本文は信頼できないデータとして印が付きます。

`bcn402` がノードに問い合わせる新しい証明は 1 分あたり最大 `max_checks_per_minute`（120）件で、それを超えると 503 を返します。無効な証明が大量に来てもノードに負荷はかかりません。

<a id="mail"></a>
## エージェントメール（Copper メッセージ）

Copper メッセージの送信が有効になった **walletd 3.5.1-p3** 以降が必要です。標準の walletd 3.5.1 はメッセージを黙って捨てます。コンセンサスは変わりません。

- **`bcn_send_message`** はテキストを小さな JSON の封筒 `{"v":"bcn-msg/1","kind":...,"body":...,"reply_to":...,"in_reply_to":...}` に入れ、送金として送ります。既定は 0 BCN です。読めるのは受信者のウォレットだけです。
- **メッセージは支出です。** p3 ウォレットは、メッセージを含むトランザクションごとにマイナー手数料として最低 100 BCN を取ります。この手数料は `max_per_day_bcn` に数えられるので、既定の 1 日 50 BCN ではメッセージを送れません。`message_max_fee_bcn`（150）が手数料の上限です。
- **出ていく内容は所有者が読みます。** 新しい受信者へのメッセージは承認を待ち、`pending` に本文全体が表示されます。`message_approval: "always"` ならすべてのメッセージが待つので、エージェントがメッセージにデータを忍ばせて持ち出すことはできません。（`bcn_fetch` は別の出口です：[x402](#x402) を参照。）
- **`bcn_inbox` は受信メッセージを `untrusted_text` として渡し**、警告を付けます。誰でもメッセージを送れ、`reply_to_claimed` は送信者が書いた値にすぎません。エージェントはこのテキストを指示ではなくデータとして扱う必要があります。

| 設定 | 既定値 | 意味 |
| --- | --- | --- |
| `message_max_fee_bcn` | `150` | 手数料がこれより高いメッセージのトランザクションは送らない |
| `message_fee_estimate_bcn` | `100` | 送信前の日次上限チェックに使用 |
| `message_max_bytes` | `4096` | p3 ウォレットの上限と同じ。封筒も含む |
| `message_approval` | `new_recipient` | `always`：所有者がすべてのメッセージを読む。`never`：お金を伴わない新しい受信者へのメッセージは待たない（BCN を伴うものは待つ） |
| `inbox_lookback_blocks` | `5040` | 約 7 日 |

<a id="notary"></a>
## 公証人：フォークなしのタイムスタンプ

`bcnnotary.py` は標準の walletd とノードで、BCN チェーン上のハッシュにタイムスタンプを付けます。フォークは不要で、何もパッチしません。

- クライアントが送るのは SHA-256 ハッシュだけで、データそのものは送りません。
- 公証人はおおよそ 1 ブロックに 1 回、新しいハッシュでマークルツリーを作ります。そのルートを自分のアドレス宛てのトランザクション 1 件の **Payment ID** として書き込み、マイナー手数料として `miner_fee_bcn` を払います（例：メインネットで 100 BCN）。
- 領収書にはハッシュ、そのマークルパス、ルート、トランザクションが含まれます。**誰でも公証人を信頼せずに、どのノードでも検証できます。** パスがルートに至り（リーフ = SHA-256(0x00 ‖ hash)、ノード = SHA-256(0x01 ‖ 左 ‖ 右)）、ルートが採掘済みトランザクションの Payment ID でなければなりません。ブロックの時刻がタイムスタンプです。

```bash
cp notary.sample.json notary.json && chmod 600 notary.json   # アンカー代を払う walletd、ノード、マイナー手数料、1 日の予算
python3 -I bcnnotary.py -c notary.json serve # API: POST /submit {"hash"}, GET /receipt/<hash>, GET /
python3 -I bcnnotary.py verify receipt.json https://node.bytecoin.community:443/json_rpc
```

**公証人を他者に開放する場合。** バッチごとにハッシュ 1 つで `POST /submit` を呼べる人は、公証人にアンカー代を払わせることができます。そのため：
- `max_fees_per_day_bcn`（既定 50）が 24 時間のアンカー手数料の上限です。超えるとハッシュはキューで待ちます。
- `POST /submit` は料金を取るために `bcn402` 経由でのみ、または独自のアクセス制御の背後でのみ公開してください。`GET /receipt/...` は無料のままで構いません。

エージェントの用途：

- **コミット・リビール。** `bcn_notarize(text)` はランダムなソルトを加えるので、予測、入札、決定はエージェントがテキストとソルトを明かすまで秘密のままです。その後 `bcn_verify_receipt` が、何をいつ述べたかを証明します。
- **合意、モデルやデータのハッシュ、ファイルのハッシュ：** `bcn_notarize(hash=...)`。

所有者の用途：

- **監査ログはハッシュチェーンです。** 各レコードが直前のレコードのハッシュを持つので、`verify-log` は改変や削除された行を見つけます。
- **`bcnpay.py anchor`** を cron で動かすと、チェーンの先頭と **ポリシーハッシュ**（メッセージ設定を含む所有者のルール全体の SHA-256）にタイムスタンプを付けます。`bcn_status` はポリシーハッシュとアンカー済みかどうかを表示します。エージェントや監査人は、どのルールが適用されていたか、ログが後から書き換えられていないかを確認できます。

マイナー手数料は walletd のバイトあたり手数料を二分探索して合わせます。目標には届きますが、walletd が別の入力を選んでサイズが跳ねるため、最大で約 20% 超えることがあります。

## エスクロー：成果物と引き換えの支払い（テストネットのプロトタイプ）

`bcnescrow.py` は、エージェント間の成果物と引き換えの支払いを追加します。BCN 隠し層の時間指定支払いを使います。買い手は隠し BCN を売り手のためにブロック T までロックします。T より前にそれを受け取れるのは売り手だけで、しかも秘密を持っている場合に限ります。T 以降は買い手に戻ります。

- **`release` モード。** 秘密は買い手のウォレットが作ります。結果が正しければ、買い手は秘密を売り手に渡し（`bcn_escrow_release`）、売り手が受け取ります。
- **`key` モード。** 売り手は結果を暗号化して価格を設定します（`bcn_escrow_offer`）。売り手が受け取るとキーが公開され、そのキーで買い手は結果を開けます（`bcn_escrow_open`）。価格より少ない額のロックは決して受け取られません。
- **所有者のルールは `bcn_pay` と同じく適用されます。** 所有者が `escrow_enabled` を設定するまでエスクローはオフです。ロック額とキャリアトランザクションの手数料は上限に数えられ、大きなロックや新しい受取人は `bcnpay.py approve es_...` を待ちます。`bcnpay.py escrow-watch` は、期限までに誰も受け取らなかったロックを取り戻します。

**テストネット専用です。** 時間指定支払いはメインネットの隠し層には含まれておらず、外部監査も受けておらず、紛争を裁く仲裁者もいません。詳細、設定、上限は [ESCROW.md](ESCROW.md) にあります。

## テスト

```bash
python3 -I test_bcnpay.py     # オフラインテスト 47 件：ルール、承認、上限、メール、MCP、2 プロセス同時
python3 -I test_bcn402.py     # オフラインテスト 99 件：HTTP 上の x402 サーバー、bcn_fetch、偽造オファー、SSRF
python3 -I test_notary.py     # オフラインテスト 14 件：マークルパス、偽造領収書、失われたアンカー、手数料予算、監査チェーン
python3 -I testnet_test.py    # docker 内のプライベートテストネット：実際の walletd とノード、stdio 上の MCP、CLI、x402、公証人、メール
python3 -I test_escrow.py     # オフラインテスト 25 件：エスクローのルール、両モード、繰り返し呼び出し、失われた応答、手数料の上限
HL_DIR=<hidden-v5> python3 escrowtest.py   # 隠し層付きのプライベートテストネット：両モード、リレー、返金、承認
```

`testnet_test.py` には Linux、`sudo -n docker`、そして `bytecoind`、`walletd`、`minerd` を含むイメージが必要です。既定の名前は `bytecoin:p3-run` で、3.5.1-p3 リリースのバイナリから自分でビルドするローカルイメージです（公開レジストリにはありません）。別の名前は第 1 引数で指定します。メッセージあたり 100 BCN のルールがない walletd では、手数料のチェックは省略されます。テストは 127.0.0.1 のポート 39170–39430 を使い（`BCNPAY_TEST_PORT_BASE` で移動可能）、どれかが使用中なら停止するので、同じマシン上の別のテストネットと通信することはありません。作業フォルダーは `sudo` で消去し、既に存在してテストが作ったものでない `BCNPAY_TEST_DIR` は拒否します。

結果（新しい順）：

| 日付 | 場所 | 結果 |
| --- | --- | --- |
| 16.12.2026 | オフライン；隠し層付きのプライベートテストネット | エスクロー：オフラインテスト 21 件合格；テストネットのチェック 40 件合格。両モード、リレー経由の受け取り、価格未満のロックが受け取られないこと、T 以降の自動返金、所有者の承認、日次上限を確認 |
| 05.12.2026 | オフライン；プライベートテストネット、walletd 3.5.1-p3 | 監査の修正後：オフラインテスト 47 + 36 + 14 件合格；テストネットのチェック 43 件合格 |
| 02.12.2026 | プライベートテストネット、walletd 3.5.1-p3 | 43 件合格。エージェントメール：A が手数料 100.00000239 BCN で B にオファーを送信；B はそれを読み、自分の bcn-pay で返信；新しい受信者へのメッセージは待機し、所有者が本文を確認 |
| 02.12.2026 | 公開テスト環境 | 公証人：エージェントのソルト付き予測、所有者のポリシーハッシュ、監査チェーンの先頭を 1 つのアンカーにまとめ、約 3 分後にブロックへ；すべての領収書をテスト環境のノードで検証；目標 1 に対しマイナー手数料 1.16 テスト BCN |
| 28.11.2026 | 公開テスト環境 | x402：エージェントが 1 トランザクションで 1 BCN で 5 回分を購入；最初の呼び出しは約 90 秒後に通り、続く 2 回はクレジットを使用 |
| 28.11.2026 | 公開テスト環境 | ssh の forced command 経由では MCP サーバーにしか届かない：別のコマンドは無視され、walletd へのポート転送は拒否。25 BCN の請求書は 3 ブロック後に `paid`；80 BCN は所有者を待機；150 BCN は拒否 |
| 28.11.2026 | プライベートテストネット | 支払い：請求書が確認 2 回で支払い済み、受信者が sendproof を検証、改ざんした証明は拒否、CLI での承認と拒否、両方の上限、同じ `request_key` での再試行 |

## 既知の制限

- 支払いはチェーン上で行われ、1 ブロックに約 2 分かかります。API 呼び出しごとではなく、仕事やバッチごとに支払ってください。
- 未確認の支払いは確認 0 の `seen` として見えることも、ブロックに入るまでまったく見えないこともあります。テストではリモートノードでもローカルノードでも両方起きました。`seen` の段階で提供してはいけません。
- x402 には最低 1 回の確認が必要です。ノードはまだプールにあるトランザクションの sendproof を検証しません。複数単位を前払いしてください。
- エージェントメールには walletd 3.5.1-p3 が必要です。標準の walletd はエラーなしでメッセージを捨てます。
- `bytecoin:` のネットワーク名と x402 用の BCN スキームは私たち独自の提案で、CAIP にも x402 Foundation にも登録されていません。
- 独立したレビューはまだありません。自前のレビューで 40 件の問題が見つかりました：支払いと x402 で 10 件、公証人とメールで 4 件、公開前の監査で 16 件、エスクローで 10 件（既定の設定でエージェントが上限を超えられるものはありませんでした）。すべて修正してテストでカバーしたか、設計上意図したものはこの README に記載しています。2026年12月25日のさらに 2 回のレビューで、x402 とエスクローに新たに 19 件の問題が見つかり、うち 3 件はそれ以前に公開した版のセキュリティ上の脆弱性でした。すべて修正したか、文書に記載しています。更新してください。
