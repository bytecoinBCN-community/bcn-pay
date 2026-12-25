# bcn-pay

[English](README.md) · [Українська](README.uk.md) · [Español](README.es.md) · [Português](README.pt.md) · **Tiếng Việt** · [Bahasa Indonesia](README.id.md) · [Türkçe](README.tr.md) · [中文](README.zh.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [العربية](README.ar.md) · [हिन्दी](README.hi.md) · [فارسی](README.fa.md) · [Български](README.bg.md) · [Magyar](README.hu.md) · [ไทย](README.th.md) · [اردو](README.ur.md) · [Italiano](README.it.md)

Bytecoin (BCN) cho tác tử AI, thông qua [Model Context Protocol](https://modelcontextprotocol.io/). Tác tử có thể thanh toán, lập hóa đơn, trao đổi biên nhận, mua tài nguyên HTTP theo x402, gửi tin nhắn mã hóa và đóng dấu thời gian dữ liệu trên chuỗi. Quy tắc của chủ sở hữu do chương trình này thực thi, không phải do mô hình.

Đây là dự án cộng đồng độc lập, không liên quan đến những người sáng lập Bytecoin hay bcndev. **Giai đoạn thử nghiệm:** đã kiểm tra trên mạng thử nghiệm riêng và trên trạm thử nghiệm công khai của cộng đồng, chưa từng dùng trên mạng chính. Hãy dùng một ví riêng với số dư nhỏ.

Ba chương trình Python, chỉ dùng thư viện chuẩn (Python 3.8 trở lên). Giấy phép LGPLv3 (văn bản trong `LICENSE` và `COPYING`). Đồng thuận không thay đổi: mọi thứ chạy trên mạng BCN hiện có.

| Chương trình | Là gì |
| --- | --- |
| `bcnpay.py` | Máy chủ MCP cho tác tử, và dòng lệnh cho chủ sở hữu |
| `bcn402.py` | Bán tài nguyên HTTP lấy BCN theo x402 ([SCHEME_BCN.md](SCHEME_BCN.md), [transaction-proof](SCHEME_BCN_TRANSACTION_PROOF.md)); không cần ví |
| `bcnnotary.py` | Đóng dấu thời gian cho hash trên chuỗi; ai cũng có thể kiểm tra biên nhận trên bất kỳ nút nào |

## Tác tử nhận được gì

| Công cụ | Chức năng |
| --- | --- |
| `bcn_status` | Đồng bộ ví, có cho phép gửi không, các hạn mức, số còn lại hôm nay, hash chính sách |
| `bcn_balance` | BCN có thể chi và BCN bị khóa |
| `bcn_pay` | Gửi BCN. Khoản thanh toán đi ngay, chờ chủ sở hữu (`pending`) hoặc bị từ chối |
| `bcn_payment_status` | `pending`, `sent`, `failed`, `refused`, `rejected` hoặc `expired` |
| `bcn_create_invoice` | Địa chỉ, số tiền và một Payment ID duy nhất cho người trả tiền cho tác tử |
| `bcn_check_invoice` | `unpaid`, `seen` (đã trên chuỗi, chưa xác nhận hoặc mới trả một phần), `paid` hoặc `expired` |
| `bcn_send_proof` | Biên nhận (sendproof) cho khoản thanh toán tác tử đã gửi |
| `bcn_check_proof` | Kiểm tra biên nhận của người khác: trả cho ai, bao nhiêu, trong giao dịch nào |
| `bcn_fetch` | Lấy tài nguyên https yêu cầu BCN theo x402: thanh toán, trả trước nhiều lượt gọi, dùng lại các đơn vị đã trả |
| `bcn_send_message` | Tin nhắn mã hóa trên chuỗi (Copper), chỉ người nhận đọc được |
| `bcn_inbox` | Tin nhắn gửi đến tác tử này, được giao dưới dạng dữ liệu không đáng tin |
| `bcn_notarize` | Đóng dấu thời gian văn bản hoặc hash qua công chứng viên; văn bản được hash cục bộ với muối ngẫu nhiên (commit-reveal) |
| `bcn_receipt` | Lấy biên nhận của công chứng viên và kiểm tra trên nút của chủ sở hữu: khối, giờ UTC, số xác nhận |
| `bcn_verify_receipt` | Kiểm tra biên nhận công chứng của người khác, và văn bản cùng muối của họ cho ra đúng hash |
| `bcn_recent` | Các khoản thanh toán, hóa đơn và tín dụng x402 gần đây |

Không có công cụ để phê duyệt, từ chối hay thay đổi hạn mức. Việc đó chỉ con người làm, qua dòng lệnh.

## Quy tắc của chủ sở hữu

| Thiết lập | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `allow_send` | `false` | Thanh toán bị tắt cho đến khi bạn bật |
| `max_per_payment_bcn` | `10` | Khoản lớn hơn bị từ chối, kể cả khi được phê duyệt |
| `max_per_day_bcn` | `50` | 24 giờ trượt, gồm số tiền và phí |
| `approve_above_bcn` | `5` | Khoản lớn hơn chờ bạn |
| `unknown_recipient` | `approve` | Địa chỉ không có trong `allowlist`: `approve` chờ bạn, `deny` từ chối, `allow` thanh toán |
| `allowlist` | `{}` | `{"địa chỉ": "nhãn"}` của người nhận đã biết |
| `max_fee_bcn` | `0.1` | Khoản có phí cao hơn sẽ không được gửi |
| `confirmations` | `6` | Số khối trước khi hóa đơn được tính là `paid` |
| `approval_ttl_hours` | `24` | Khoản đang chờ hết hạn sau thời gian này |
| `max_pending` | `20` | Số khoản có thể cùng lúc chờ bạn; vượt quá bị từ chối |
| `fetch_allow_hosts` | `[]` | Các host (`host` hoặc `host:port`) mà tác tử được liên hệ qua `bcn_fetch` và công cụ công chứng. Để trống: mọi host công khai |
| `x402_allow_http`, `x402_allow_private` | `[]` | `host:port` mà `bcn_fetch` được truy cập qua http hoặc trên địa chỉ riêng (chỉ để thử nghiệm) |
| `x402_min_offer_minutes` | `30` | Lời chào x402 hết hạn sớm hơn sẽ không được trả, kể cả sau khi phê duyệt |
| `x402_trusted_hosts` | `[]` | Các host (`host` hoặc `host:port`) được tin cậy để bán thay cho các địa chỉ trong `allowlist`. Ở host khác, lần mua x402 đầu tiên phải chờ bạn duyệt, trừ khi khoản trả gắn với yêu cầu. Host của `notary_url` luôn được tin cậy |
| `node_url` | nút công khai | Nút dùng để kiểm tra biên nhận công chứng |
| `notary_url` | — | Công chứng viên mặc định cho `bcn_notarize` |

Thiết lập tin nhắn nằm ở mục [Thư của tác tử](#mail).

Chi tiết khác:
- Số tiền là chuỗi thập phân (`"2.5"`). Số có phần lẻ bị từ chối, để phép làm tròn dấu phẩy động không bao giờ đến được ví.
- `request_key` làm cho thanh toán có tính lũy đẳng (idempotent). Gọi lại với cùng khóa không bao giờ trả hai lần.
- Một hóa đơn chỉ được trả một lần. Khoản thứ hai tới cùng địa chỉ với cùng Payment ID trả về khoản đầu tiên và không gửi gì, trừ khi tác tử đặt `repeat_invoice` (để bù khoản trả thiếu).
- `approve_above_bcn` là ngưỡng cho từng khoản, không phải ngân sách. Tác tử có thể gửi nhiều khoản nhỏ cho người nhận đã biết mà không hỏi; thứ giới hạn tổng là `max_per_day_bcn`. Hãy đặt hạn mức ngày bằng số bạn chấp nhận mất trong một ngày.
- Khoản mà ví chưa xác nhận đã phát đi sẽ ở trạng thái `sending` và được tính vào hạn mức ngày. `bcn_payment_status` và `bcnpay.py reconcile` hỏi ví và chốt thành `sent` hoặc `failed`.
- Thư mục dữ liệu được tạo chỉ cho chủ sở hữu (chế độ 700). Bên trong có nội dung tin nhắn đang chờ, muối commit-reveal và bằng chứng x402.
- Mọi quyết định được ghi vào `data/audit.jsonl`, một chuỗi hash (xem [Công chứng viên](#notary)).
- Hạn mức có hiệu lực cả giữa các tiến trình. Kiểm tra và ghi là các giao dịch SQLite đơn, nên máy chủ của tác tử và lệnh `approve` của bạn chạy cùng lúc không thể vượt hạn mức ngày.

## Phải chạy ở đâu

**Quy tắc chỉ có tác dụng nếu tác tử không chạm được tới walletd hay cấu hình của chương trình này.** Tác tử có shell trên cùng máy có thể đọc mật khẩu walletd và gửi coin trực tiếp. Vì vậy:

1. Chạy walletd và bcn-pay trên máy khác, hoặc dưới một người dùng khác mà tác tử không thể trở thành.
2. Cho tác tử một khóa ssh chỉ có thể khởi động bcn-pay (forced command). Với khóa đó tác tử chỉ có các công cụ, không có gì khác.
3. Chỉ giữ tiền hoạt động trong ví này. Nạp thêm từ ví của bạn khi cần.

## Cài đặt

Trên máy có walletd (Linux):

```bash
sudo useradd -m -s /bin/sh bcnpay
sudo -u bcnpay mkdir -p /home/bcnpay/bcn-pay
sudo cp bcnpay.py config.sample.json /home/bcnpay/bcn-pay/
cd /home/bcnpay/bcn-pay
sudo -u bcnpay cp config.sample.json config.json && sudo chmod 600 config.json
# sửa config.json: walletd_url, walletd_auth, hạn mức, allowlist; khi sẵn sàng, đặt allow_send thành true
sudo -u bcnpay python3 -I bcnpay.py -c config.json status
```

Tạo khóa cho tác tử trên máy tính của tác tử:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/bcnpay_agent -N "" -C bcn-pay-agent
```

Thêm một dòng vào `/home/bcnpay/.ssh/authorized_keys` trên máy walletd:

```
restrict,command="python3 -I /home/bcnpay/bcn-pay/bcnpay.py -c /home/bcnpay/bcn-pay/config.json mcp" ssh-ed25519 AAAA... bcn-pay-agent
```

`restrict` tắt chuyển tiếp cổng, agent và X11, tắt terminal và `~/.ssh/rc`, cùng mọi thứ OpenSSH thêm sau này. Cần OpenSSH 7.2 trở lên.

## Kết nối tác tử

Claude Code (Windows, macOS hoặc Linux; chỉ cần `ssh`, không cần Python):

```bash
claude mcp add bcn-pay -- ssh -T -i ~/.ssh/bcnpay_agent bcnpay@your-host
```

Bất kỳ client MCP nào dùng cấu hình JSON:

```json
{
  "mcpServers": {
    "bcn-pay": { "command": "ssh", "args": ["-T", "-i", "~/.ssh/bcnpay_agent", "bcnpay@your-host"] }
  }
}
```

Thử nghiệm cục bộ không cần ssh: `"command": "python3", "args": ["-I", "/path/bcnpay.py", "-c", "/path/config.json", "mcp"]`.

## Phê duyệt, từ chối, xem

Trên máy walletd, với người dùng `bcnpay`:

```bash
python3 -I bcnpay.py -c config.json pending              # những gì đang chờ bạn, kèm lý do của tác tử (và nội dung tin nhắn)
python3 -I bcnpay.py -c config.json approve pa_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json reject pa_1a2b3c4d5e6f "not this shop"
python3 -I bcnpay.py -c config.json status
python3 -I bcnpay.py -c config.json log 50
python3 -I bcnpay.py -c config.json reconcile                     # chốt các khoản còn ở 'sending'
python3 -I bcnpay.py -c config.json invoice 25 "order 17"         # một người bán hàng, không qua tác tử
python3 -I bcnpay.py -c config.json check-invoice in_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json verify-log                    # chuỗi kiểm toán còn nguyên vẹn không?
python3 -I bcnpay.py -c config.json anchor                        # đóng dấu chính sách + đầu nhật ký (cron, mỗi giờ)
python3 -I bcnpay.py -c config.json receipt HASH                  # lấy và kiểm tra biên nhận công chứng
```

Khi phê duyệt, hạn mức mỗi khoản và hạn mức ngày được kiểm tra lại.

## Bán cho tác tử khác

1. Tác tử gọi `bcn_create_invoice` và đưa người mua `pay_with`: địa chỉ, số tiền và Payment ID.
2. Người mua trả bằng Payment ID đó.
3. Tác tử gọi `bcn_check_invoice` và giao hàng khi trạng thái là `paid`. `seen` nghĩa là tiền đã trên chuỗi nhưng chưa xác nhận, hoặc mới đến một phần.
4. Nếu người mua gửi biên nhận, `bcn_check_proof` kiểm tra nó với blockchain.

Với dịch vụ chỉ nhận tiền, hãy dùng ví chỉ xem (view-only) và để `allow_send` là `false`.

<a id="x402"></a>
## x402: tài nguyên HTTP trả phí

`bcn402.py` bán tài nguyên HTTP lấy BCN theo x402 phiên bản 2. Nó dùng sơ đồ `exact` với luồng trả trước, được mô tả trong [SCHEME_BCN.md](SCHEME_BCN.md). Không cần ví: các nút Bytecoin kiểm tra sendproof của người mua. Một giao dịch có thể mua tới `max_units` lượt gọi.

```bash
cp server.sample.json server.json && chmod 600 server.json   # pay_to, secret, nodes, routes
python3 -I bcn402.py -c server.json serve                    # đứng sau nginx có TLS
python3 -I bcn402.py -c server.json credits                  # giao dịch đã trả và số đơn vị còn lại
```

Một tuyến hoặc chuyển tiếp tới dịch vụ của bạn (`upstream`) hoặc là bản demo (`demo`: `quote` hoặc `stats`). Nếu tài nguyên lỗi 4xx/5xx, đơn vị được trả lại.

Tác tử mua bằng `bcn_fetch(url, max_price_bcn, units)`:

1. Lượt gọi đầu trả `price × units`, theo cùng quy tắc của chủ sở hữu như `bcn_pay`. Kết quả là `waiting_for_confirmation`, vì nút chỉ kiểm tra sendproof khi giao dịch đã vào khối, khoảng 2 phút.
2. Tác tử gọi lại với `payment=<id>`, nhận tài nguyên và thấy `units_left`.
3. Các lượt gọi tiếp theo tới cùng đường dẫn URL dùng các đơn vị còn lại mà không cần giao dịch mới.
4. Người nhận không có trong `allowlist` chờ chủ sở hữu như thường lệ. Sau khi phê duyệt, tác tử tiếp tục với `payment=<id>`.

`bcn_fetch` chỉ nhận URL `https://` trên địa chỉ công khai. Nó không theo chuyển hướng và kết nối tới đúng địa chỉ đã kiểm tra. Nếu không, tác tử có thể dùng nó để chạm tới walletd hoặc dịch vụ cục bộ khác. Để thử nghiệm, bạn có thể cho phép một `host:port` trong `x402_allow_http` và `x402_allow_private`.

**`bcn_fetch` là một lối ra cho dữ liệu.** Một yêu cầu, trả phí hay miễn phí, có thể mang tới 64 KB tới bất kỳ host https công khai nào, và chủ sở hữu không thấy nội dung trước. Mọi yêu cầu được ghi vào nhật ký kiểm toán cùng URL, kích thước và SHA-256 của phần thân. Để giới hạn nơi tác tử có thể gửi bất cứ thứ gì, hãy liệt kê host trong `fetch_allow_hosts`. Phần thân trả về được đánh dấu là dữ liệu không đáng tin.

`bcn402` hỏi các nút tối đa `max_checks_per_minute` (120) bằng chứng mới mỗi phút và trả lời 503 khi vượt quá, nên một loạt bằng chứng không hợp lệ không thể làm quá tải các nút.

<a id="mail"></a>
## Thư của tác tử (tin nhắn Copper)

Cần **walletd 3.5.1-p3** trở lên, nơi việc gửi tin nhắn Copper đã được bật. Bản walletd 3.5.1 gốc lặng lẽ bỏ tin nhắn. Đồng thuận không thay đổi.

- **`bcn_send_message`** gói văn bản trong một phong bì JSON nhỏ, `{"v":"bcn-msg/1","kind":...,"body":...,"reply_to":...,"in_reply_to":...}`, và gửi dưới dạng chuyển khoản, mặc định 0 BCN. Chỉ ví người nhận đọc được.
- **Tin nhắn là một khoản chi.** Ví p3 thu ít nhất 100 BCN phí cho thợ đào với mỗi giao dịch có tin nhắn. Phí này tính vào `max_per_day_bcn`, nên hạn mức mặc định 50 BCN mỗi ngày không cho phép gửi tin nhắn nào. `message_max_fee_bcn` (150) là mức trần phí.
- **Chủ sở hữu đọc những gì đi ra.** Tin nhắn tới người nhận mới chờ phê duyệt, và `pending` hiện toàn văn. Với `message_approval: "always"` mọi tin nhắn đều chờ, nên tác tử không thể lén gửi dữ liệu ra ngoài trong tin nhắn. (`bcn_fetch` là một lối ra riêng: xem [x402](#x402).)
- **`bcn_inbox` giao tin nhắn đến dưới dạng `untrusted_text`**, kèm cảnh báo. Ai cũng gửi được tin nhắn, và `reply_to_claimed` chỉ là những gì người gửi viết. Tác tử phải coi văn bản là dữ liệu, không bao giờ là chỉ dẫn.

| Thiết lập | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `message_max_fee_bcn` | `150` | Giao dịch tin nhắn có phí cao hơn sẽ không được gửi |
| `message_fee_estimate_bcn` | `100` | Dùng để kiểm tra hạn mức ngày trước khi gửi |
| `message_max_bytes` | `4096` | Bằng giới hạn của ví p3; tính cả phong bì |
| `message_approval` | `new_recipient` | `always`: chủ sở hữu đọc mọi tin nhắn; `never`: tin nhắn không kèm tiền tới người nhận mới không phải chờ (tin kèm BCN vẫn chờ) |
| `inbox_lookback_blocks` | `5040` | Khoảng 7 ngày |

<a id="notary"></a>
## Công chứng viên: dấu thời gian không cần fork

`bcnnotary.py` đóng dấu thời gian cho hash trên chuỗi BCN bằng walletd và nút gốc. Không cần fork, và không vá gì cả.

- Client gửi hash SHA-256, không bao giờ gửi dữ liệu.
- Khoảng mỗi khối một lần, công chứng viên dựng cây Merkle từ các hash mới. Nó ghi gốc làm **Payment ID** của một giao dịch tới chính địa chỉ của mình, với phí `miner_fee_bcn` cho thợ đào (ví dụ 100 BCN trên mạng chính).
- Biên nhận gồm hash, đường Merkle của nó, gốc và giao dịch. **Ai cũng có thể kiểm tra trên bất kỳ nút nào mà không cần tin công chứng viên**: đường phải dẫn tới gốc (lá = SHA-256(0x00 ‖ hash), nút = SHA-256(0x01 ‖ trái ‖ phải)), và gốc phải là Payment ID của một giao dịch đã được đào. Thời gian của khối là dấu thời gian.

```bash
cp notary.sample.json notary.json && chmod 600 notary.json   # walletd trả phí neo, nút, phí thợ đào, ngân sách ngày
python3 -I bcnnotary.py -c notary.json serve # API: POST /submit {"hash"}, GET /receipt/<hash>, GET /
python3 -I bcnnotary.py verify receipt.json https://node.bytecoin.community:443/json_rpc
```

**Mở công chứng viên cho người khác.** Ai gọi được `POST /submit` với một hash mỗi lô sẽ khiến công chứng viên trả tiền cho một lần neo. Vì vậy:
- `max_fees_per_day_bcn` (mặc định 50) giới hạn phí neo trong 24 giờ. Vượt quá, các hash chờ trong hàng đợi.
- Chỉ mở `POST /submit` qua `bcn402` để thu phí, hoặc sau cơ chế kiểm soát truy cập của riêng bạn. `GET /receipt/...` có thể để miễn phí.

Tác tử dùng nó để:

- **Commit-reveal.** `bcn_notarize(text)` thêm muối ngẫu nhiên, nên một dự báo, giá thầu hay quyết định được giữ bí mật cho tới khi tác tử công bố văn bản và muối. Sau đó `bcn_verify_receipt` chứng minh điều gì đã được nói và khi nào.
- **Thỏa thuận, hash của mô hình và dữ liệu, hash tệp:** `bcn_notarize(hash=...)`.

Chủ sở hữu dùng nó để:

- **Nhật ký kiểm toán là một chuỗi hash.** Mỗi bản ghi mang hash của bản ghi trước, nên `verify-log` phát hiện dòng bị sửa hay xóa.
- **`bcnpay.py anchor`**, chạy từ cron, đóng dấu thời gian cho đầu chuỗi và **hash chính sách**: SHA-256 của mọi quy tắc của chủ sở hữu, gồm cả thiết lập tin nhắn. `bcn_status` hiện hash chính sách và cho biết đã được neo chưa. Tác tử hoặc kiểm toán viên có thể kiểm tra quy tắc nào đã áp dụng, và nhật ký không bị viết lại về sau.

Phí thợ đào được tìm bằng tìm kiếm nhị phân trên phí mỗi byte của walletd. Nó đạt mục tiêu nhưng có thể vượt tới khoảng 20%, vì walletd chọn đầu vào khác và kích thước nhảy bậc.

## Ký quỹ: trả tiền khi giao hàng (nguyên mẫu trên mạng thử nghiệm)

`bcnescrow.py` thêm hình thức trả tiền khi giao hàng giữa các tác tử. Nó dùng khoản thanh toán hẹn giờ của lớp ẩn BCN. Người mua khóa BCN ẩn cho người bán cho tới khối T. Trước T, chỉ người bán lấy được số tiền đó, và chỉ khi có bí mật. Từ T trở đi, tiền quay về người mua.

- **Chế độ `release`.** Ví của người mua tạo bí mật. Khi kết quả đúng, người mua trao bí mật cho người bán (`bcn_escrow_release`), và người bán nhận tiền.
- **Chế độ `key`.** Người bán mã hóa kết quả và đặt giá (`bcn_escrow_offer`). Khi người bán nhận tiền, khóa được công bố, và khóa đó mở kết quả cho người mua (`bcn_escrow_open`). Khoản khóa trả ít hơn giá sẽ không bao giờ được nhận.
- **Quy tắc của chủ sở hữu áp dụng như với `bcn_pay`.** Ký quỹ bị tắt cho đến khi chủ sở hữu đặt `escrow_enabled`. Số tiền bị khóa và phí của các giao dịch mang (carrier) được tính vào hạn mức, còn khoản khóa lớn hoặc người nhận mới phải chờ `bcnpay.py approve es_...`. `bcnpay.py escrow-watch` lấy lại các khoản khóa không ai nhận kịp thời.

**Chỉ trên mạng thử nghiệm.** Khoản thanh toán hẹn giờ không thuộc lớp ẩn của mạng chính, chưa được kiểm toán độc lập, và không có trọng tài giải quyết tranh chấp. Chi tiết, thiết lập và hạn mức có trong [ESCROW.md](ESCROW.md).

## Kiểm thử

```bash
python3 -I test_bcnpay.py     # 47 bài kiểm thử ngoại tuyến: quy tắc, phê duyệt, hạn mức, thư, MCP, hai tiến trình cùng lúc
python3 -I test_bcn402.py     # 99 bài kiểm thử ngoại tuyến: máy chủ x402 qua HTTP, bcn_fetch, lời chào giả mạo, SSRF
python3 -I test_notary.py     # 14 bài kiểm thử ngoại tuyến: đường Merkle, biên nhận giả, neo bị mất, ngân sách phí, chuỗi kiểm toán
python3 -I testnet_test.py    # mạng thử nghiệm riêng trong docker: walletd và nút thật, MCP qua stdio, CLI, x402, công chứng, thư
python3 -I test_escrow.py     # 25 bài kiểm thử ngoại tuyến: quy tắc ký quỹ, cả hai chế độ, gọi lặp lại, câu trả lời bị mất, trần phí
HL_DIR=<hidden-v5> python3 escrowtest.py   # mạng thử nghiệm riêng có lớp ẩn: cả hai chế độ, relay, hoàn tiền, phê duyệt
```

`testnet_test.py` cần Linux, `sudo -n docker` và một image có `bytecoind`, `walletd` và `minerd`. Tên mặc định là `bytecoin:p3-run`: image cục bộ bạn tự dựng từ các tệp nhị phân của bản 3.5.1-p3 (không có trên registry công khai nào); truyền tên khác làm đối số đầu tiên. Với walletd không có quy tắc 100 BCN mỗi tin nhắn, phần kiểm tra phí được bỏ qua. Bài kiểm thử dùng cổng 39170–39430 trên 127.0.0.1 (`BCNPAY_TEST_PORT_BASE` dịch chuyển chúng) và dừng nếu có cổng bị chiếm, để không bao giờ nói chuyện với mạng thử nghiệm khác trên cùng máy. Nó xóa thư mục làm việc của mình bằng `sudo`, và từ chối `BCNPAY_TEST_DIR` đã tồn tại mà không do nó tạo.

Kết quả, mới nhất trước:

| Ngày | Ở đâu | Kết quả |
| --- | --- | --- |
| 16.12.2026 | ngoại tuyến; mạng thử nghiệm riêng có lớp ẩn | Ký quỹ: 21 bài ngoại tuyến đạt; 40 phép kiểm trên mạng thử nghiệm đạt, gồm cả hai chế độ, nhận tiền qua relay, khoản khóa dưới giá không được nhận, hoàn tiền tự động sau T, phê duyệt của chủ sở hữu và hạn mức ngày |
| 05.12.2026 | ngoại tuyến; mạng thử nghiệm riêng, walletd 3.5.1-p3 | Sau các bản sửa của đợt kiểm toán: 47 + 36 + 14 bài ngoại tuyến đạt; 43 phép kiểm trên mạng thử nghiệm đạt |
| 02.12.2026 | mạng thử nghiệm riêng, walletd 3.5.1-p3 | 43 phép kiểm đạt. Thư của tác tử: A gửi B một lời chào với phí 100.00000239 BCN; B đọc và trả lời qua bcn-pay của mình; tin nhắn tới người nhận mới phải chờ và chủ sở hữu thấy nội dung |
| 02.12.2026 | trạm thử nghiệm công khai | Công chứng: dự báo có muối của một tác tử, hash chính sách của chủ sở hữu và đầu chuỗi kiểm toán trong một lần neo, vào khối sau khoảng 3 phút; mọi biên nhận được kiểm tra trên nút của trạm; phí thợ đào 1.16 BCN thử nghiệm cho mục tiêu 1 |
| 28.11.2026 | trạm thử nghiệm công khai | x402: tác tử mua 5 lượt gọi với 1 BCN trong một giao dịch; lượt đầu thông sau khoảng 90 giây, hai lượt tiếp dùng tín dụng |
| 28.11.2026 | trạm thử nghiệm công khai | Qua ssh forced command chỉ truy cập được máy chủ MCP: lệnh khác bị bỏ qua, chuyển tiếp cổng tới walletd bị từ chối. Hóa đơn 25 BCN thành `paid` sau 3 khối; 80 BCN chờ chủ sở hữu; 150 BCN bị từ chối |
| 28.11.2026 | mạng thử nghiệm riêng | Thanh toán: hóa đơn được trả sau 2 xác nhận, người nhận kiểm tra sendproof, bằng chứng bị sửa bị từ chối, phê duyệt và từ chối qua CLI, cả hai hạn mức, gọi lại với cùng `request_key` |

## Giới hạn đã biết

- Thanh toán diễn ra trên chuỗi, mỗi khối mất khoảng 2 phút. Hãy trả theo công việc hoặc theo lô, không theo từng lượt gọi API.
- Khoản chưa xác nhận có thể hiện là `seen` với 0 xác nhận, hoặc không hiện cho tới khi vào khối. Cả hai đã xảy ra trong thử nghiệm, với nút từ xa và nút cục bộ. Đừng bao giờ giao hàng khi trạng thái là `seen`.
- x402 cần ít nhất 1 xác nhận: nút không kiểm tra sendproof của giao dịch còn trong pool. Hãy trả trước nhiều đơn vị.
- Thư của tác tử cần walletd 3.5.1-p3; walletd gốc bỏ tin nhắn mà không báo lỗi.
- Tên mạng `bytecoin:` và sơ đồ BCN cho x402 là đề xuất của riêng chúng tôi. Chúng chưa được đăng ký với CAIP hay x402 Foundation.
- Chưa có đánh giá độc lập. Các đợt rà soát của chúng tôi tìm thấy 40 vấn đề: 10 trong thanh toán và x402, 4 trong công chứng và thư, 16 trong đợt kiểm toán trước khi phát hành, và 10 trong ký quỹ (không vấn đề nào cho phép tác tử vượt hạn mức với thiết lập mặc định). Tất cả đã được sửa và có kiểm thử, hoặc được mô tả trong README này nếu là chủ ý thiết kế. Hai đợt rà soát nữa ngày 25.12.2026 tìm thấy thêm 19 vấn đề trong x402 và ký quỹ, trong đó có ba lỗ hổng bảo mật ở phiên bản phát hành trước ngày đó. Tất cả đã được sửa hoặc ghi trong tài liệu; vui lòng cập nhật.
