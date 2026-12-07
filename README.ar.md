# bcn-pay

[English](README.md) · [Українська](README.uk.md) · [Español](README.es.md) · [Português](README.pt.md) · [Tiếng Việt](README.vi.md) · [Bahasa Indonesia](README.id.md) · [Türkçe](README.tr.md) · [中文](README.zh.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · **العربية** · [हिन्दी](README.hi.md) · [فارسی](README.fa.md) · [Български](README.bg.md) · [Magyar](README.hu.md) · [ไทย](README.th.md) · [اردو](README.ur.md) · [Italiano](README.it.md)

بايتكوين (BCN) لوكلاء الذكاء الاصطناعي عبر [Model Context Protocol](https://modelcontextprotocol.io/). يستطيع الوكيل أن يدفع، ويصدر الفواتير، ويتبادل الإيصالات، ويشتري موارد HTTP وفق x402، ويرسل رسائل مشفرة، ويختم البيانات بختم زمني على السلسلة. قواعد المالك يفرضها هذا البرنامج، لا النموذج.

هذا مشروع مجتمعي مستقل، لا صلة له بمؤسسي Bytecoin ولا بـ bcndev. **مرحلة اختبار:** جرى التحقق منه على شبكة اختبار خاصة وعلى منصة الاختبار العامة للمجتمع، ولم يُستخدم قط على الشبكة الرئيسية. استخدم محفظة منفصلة برصيد صغير.

ثلاثة برامج بلغة Python، بالمكتبة القياسية فقط (Python 3.8 أو أحدث). الرخصة LGPLv3 (النصوص في `LICENSE` و`COPYING`). الإجماع لا يتغير: كل شيء يعمل على شبكة BCN القائمة.

| البرنامج | ما هو |
| --- | --- |
| `bcnpay.py` | خادم MCP للوكيل، وسطر أوامر للمالك |
| `bcn402.py` | يبيع موارد HTTP مقابل BCN وفق x402 ([SCHEME_BCN.md](SCHEME_BCN.md))؛ لا يحتاج إلى محفظة |
| `bcnnotary.py` | يختم التجزئات بختم زمني على السلسلة؛ يستطيع أي شخص التحقق من إيصالاته على أي عقدة |

## ما يحصل عليه الوكيل

| الأداة | ما تفعله |
| --- | --- |
| `bcn_status` | مزامنة المحفظة، هل الإرسال مفعّل، الحدود، المتبقي اليوم، تجزئة السياسة |
| `bcn_balance` | رصيد BCN القابل للإنفاق والمقفل |
| `bcn_pay` | إرسال BCN. تخرج الدفعة فورًا، أو تنتظر المالك (`pending`)، أو تُرفض |
| `bcn_payment_status` | `pending` أو `sent` أو `failed` أو `refused` أو `rejected` أو `expired` |
| `bcn_create_invoice` | عنوان ومبلغ وPayment ID فريد لمن يدفع للوكيل |
| `bcn_check_invoice` | `unpaid` أو `seen` (في السلسلة لكن غير مؤكد بعد أو مدفوع جزئيًا) أو `paid` أو `expired` |
| `bcn_send_proof` | إيصال (sendproof) لدفعة أرسلها الوكيل |
| `bcn_check_proof` | التحقق من إيصال شخص آخر: لمن دُفع، وكم، وفي أي معاملة |
| `bcn_fetch` | جلب مورد https يطلب BCN وفق x402: الدفع، والدفع المسبق لعدة استدعاءات، وإعادة استخدام الوحدات المدفوعة |
| `bcn_send_message` | رسالة مشفرة على السلسلة (Copper) لا يقرؤها إلا المستلم |
| `bcn_inbox` | الرسائل الموجهة إلى هذا الوكيل، تُسلَّم بوصفها بيانات غير موثوقة |
| `bcn_notarize` | ختم نص أو تجزئة زمنيًا عبر كاتب عدل؛ يُجزَّأ النص محليًا مع ملح عشوائي (commit-reveal) |
| `bcn_receipt` | جلب إيصال كاتب العدل والتحقق منه على عقدة المالك: الكتلة، والوقت بتوقيت UTC، والتأكيدات |
| `bcn_verify_receipt` | التحقق من إيصال كاتب عدل لشخص آخر، ومن أن نصه وملحه يعطيان تجزئته |
| `bcn_recent` | أحدث الدفعات والفواتير وأرصدة x402 |

لا توجد أداة للموافقة أو الرفض أو تغيير الحدود. هذا يفعله إنسان فقط، عبر سطر الأوامر.

## قواعد المالك

| الإعداد | الافتراضي | المعنى |
| --- | --- | --- |
| `allow_send` | `false` | الدفعات متوقفة حتى تشغّلها |
| `max_per_payment_bcn` | `10` | تُرفض الدفعات الأكبر حتى مع الموافقة |
| `max_per_day_bcn` | `50` | آخر 24 ساعة متحركة، المبالغ مع الرسوم |
| `approve_above_bcn` | `5` | الدفعات الأكبر تنتظرك |
| `unknown_recipient` | `approve` | عنوان ليس في `allowlist`: ‏`approve` ينتظرك، ‏`deny` يرفض، ‏`allow` يدفع |
| `allowlist` | `{}` | ‏`{"العنوان": "التسمية"}` للمستلمين المعروفين |
| `max_fee_bcn` | `0.1` | لا تُرسل دفعة رسومها أعلى |
| `confirmations` | `6` | عدد الكتل قبل أن تُعد الفاتورة `paid` |
| `approval_ttl_hours` | `24` | تنتهي صلاحية الدفعة المنتظرة بعد هذه المدة |
| `max_pending` | `20` | عدد الدفعات التي يمكن أن تنتظرك في الوقت نفسه؛ ما زاد يُرفض |
| `fetch_allow_hosts` | `[]` | المضيفون (`host` أو `host:port`) الذين يمكن للوكيل الاتصال بهم عبر `bcn_fetch` وأدوات كاتب العدل. فارغ: أي مضيف عام |
| `x402_allow_http`, `x402_allow_private` | `[]` | ‏`host:port` الذي يمكن لـ `bcn_fetch` بلوغه عبر http أو على عنوان خاص (للاختبار فقط) |
| `x402_min_offer_minutes` | `30` | عرض x402 تنتهي صلاحيته قبل ذلك لا يُدفع، حتى بعد الموافقة |
| `node_url` | عقدة عامة | العقدة التي يُتحقق عليها من إيصالات كاتب العدل |
| `notary_url` | — | كاتب العدل الافتراضي لـ `bcn_notarize` |

إعدادات الرسائل في قسم [بريد الوكلاء](#mail).

تفاصيل أخرى:
- المبالغ سلاسل عشرية (`"2.5"`). تُرفض الأرقام ذات الكسور، فلا يصل تقريب الفاصلة العائمة إلى المحفظة أبدًا.
- ‏`request_key` يجعل الدفعة متساوية القوة (idempotent). تكرار الاستدعاء بالمفتاح نفسه لا يدفع مرتين أبدًا.
- تُدفع الفاتورة مرة واحدة. دفعة ثانية إلى العنوان نفسه بالـ Payment ID نفسه تُعيد الأولى ولا ترسل شيئًا، إلا إذا حدد الوكيل `repeat_invoice` (لإكمال دفعة جزئية).
- ‏`approve_above_bcn` عتبة لكل دفعة، لا ميزانية. يستطيع الوكيل إرسال عدة دفعات أصغر إلى مستلمين معروفين دون سؤال؛ وما يحد المجموع هو `max_per_day_bcn`. اضبط الحد اليومي على ما تقبل خسارته في يوم واحد.
- الدفعة التي لم تؤكد المحفظة بثها تبقى `sending` وتُحسب ضمن الحد اليومي. ‏`bcn_payment_status` و`bcnpay.py reconcile` يسألان المحفظة عنها ويحسمانها إلى `sent` أو `failed`.
- يُنشأ مجلد البيانات لمالكه وحده (الوضع 700). فيه نصوص الرسائل المنتظرة، وأملاح commit-reveal، وإثباتات x402.
- يُكتب كل قرار في `data/audit.jsonl`، وهو سلسلة تجزئات (انظر [كاتب العدل](#notary)).
- تصمد الحدود عبر العمليات أيضًا. الفحوص والكتابات معاملات SQLite مفردة، فلا يستطيع خادم الوكيل و`approve` الذي تشغله في الوقت نفسه تجاوز الحد اليومي.

## أين يجب أن يعمل

**لا تعمل القواعد إلا إذا لم يستطع الوكيل الوصول إلى walletd ولا إلى إعدادات هذا البرنامج.** وكيل لديه shell على الجهاز نفسه قد يقرأ كلمة مرور walletd ويرسل العملات مباشرة. لذلك:

1. شغّل walletd وbcn-pay على جهاز آخر، أو تحت مستخدم آخر لا يستطيع الوكيل أن يصبحه.
2. أعطِ الوكيل مفتاح ssh لا يستطيع إلا تشغيل bcn-pay (أمر مفروض). بهذا المفتاح يحصل الوكيل على الأدوات ولا شيء غيرها.
3. احتفظ في هذه المحفظة بمال العمل فقط، واملأها من محفظتك الخاصة عند الحاجة.

## التثبيت

على الجهاز الذي يعمل عليه walletd (Linux):

```bash
sudo useradd -m -s /bin/sh bcnpay
sudo -u bcnpay mkdir -p /home/bcnpay/bcn-pay
sudo cp bcnpay.py config.sample.json /home/bcnpay/bcn-pay/
cd /home/bcnpay/bcn-pay
sudo -u bcnpay cp config.sample.json config.json && sudo chmod 600 config.json
# edit config.json: walletd_url, walletd_auth, limits, allowlist; set allow_send to true when ready
sudo -u bcnpay python3 -I bcnpay.py -c config.json status
```

أنشئ مفتاحًا للوكيل على حاسوب الوكيل:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/bcnpay_agent -N "" -C bcn-pay-agent
```

أضف سطرًا واحدًا إلى `/home/bcnpay/.ssh/authorized_keys` على جهاز walletd:

```
restrict,command="python3 -I /home/bcnpay/bcn-pay/bcnpay.py -c /home/bcnpay/bcn-pay/config.json mcp" ssh-ed25519 AAAA... bcn-pay-agent
```

‏`restrict` يعطّل تمرير المنافذ والوكيل وX11، والطرفية و`~/.ssh/rc`، وكل ما قد يضيفه OpenSSH لاحقًا. يتطلب OpenSSH 7.2 أو أحدث.

## ربط وكيل

Claude Code (‏Windows أو macOS أو Linux؛ يحتاج إلى `ssh` فقط، لا إلى Python):

```bash
claude mcp add bcn-pay -- ssh -T -i ~/.ssh/bcnpay_agent bcnpay@your-host
```

أي عميل MCP بإعدادات JSON:

```json
{
  "mcpServers": {
    "bcn-pay": { "command": "ssh", "args": ["-T", "-i", "~/.ssh/bcnpay_agent", "bcnpay@your-host"] }
  }
}
```

لاختبار محلي بلا ssh: ‏`"command": "python3", "args": ["-I", "/path/bcnpay.py", "-c", "/path/config.json", "mcp"]`.

## الموافقة والرفض والاطلاع

على جهاز walletd، بصفة المستخدم `bcnpay`:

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

عند الموافقة يُعاد فحص حد الدفعة الواحدة والحد اليومي.

## البيع لوكلاء آخرين

1. يستدعي الوكيل `bcn_create_invoice` ويعطي المشتري `pay_with`: العنوان والمبلغ وPayment ID.
2. يدفع المشتري بهذا الـ Payment ID.
3. يستدعي الوكيل `bcn_check_invoice` ويسلّم عندما تكون الحالة `paid`. ‏`seen` تعني أن المال في السلسلة لكنه لم يتأكد بعد، أو أن جزءًا منه فقط وصل.
4. إذا أرسل المشتري إيصالًا، يتحقق منه `bcn_check_proof` مقابل سلسلة الكتل.

لخدمة تستقبل الدفعات فقط، استخدم محفظة للعرض فقط (view-only) واترك `allow_send` على `false`.

<a id="x402"></a>
## x402: موارد HTTP مدفوعة

‏`bcn402.py` يبيع موارد HTTP مقابل BCN وفق x402 الإصدار 2. يستخدم المخطط `exact` مع الدفع المسبق، الموصوف في [SCHEME_BCN.md](SCHEME_BCN.md). لا يحتاج إلى محفظة: عقد Bytecoin تتحقق من sendproof المشتري. يمكن لمعاملة واحدة شراء ما يصل إلى `max_units` استدعاء.

```bash
cp server.sample.json server.json && chmod 600 server.json   # pay_to, secret, nodes, routes
python3 -I bcn402.py -c server.json serve                    # behind nginx with TLS
python3 -I bcn402.py -c server.json credits                  # paid transactions and units left
```

المسار إما يمرر الطلب إلى خدمتك (`upstream`) وإما عرض تجريبي (`demo`: ‏`quote` أو `stats`). إذا فشل المورد بخطأ 5xx تُعاد الوحدة.

يشتري الوكيل بـ `bcn_fetch(url, max_price_bcn, units)`:

1. الاستدعاء الأول يدفع `price × units` وفق قواعد المالك نفسها التي تحكم `bcn_pay`. يجيب `waiting_for_confirmation` لأن العقد لا تتحقق من sendproof إلا بعد دخول المعاملة في كتلة، نحو دقيقتين.
2. يكرر الوكيل الاستدعاء مع `payment=<id>`، فيحصل على المورد ويرى `units_left`.
3. الاستدعاءات التالية لمسار URL نفسه تستخدم الوحدات المتبقية بلا معاملة جديدة.
4. المستلم الذي ليس في `allowlist` ينتظر المالك كالمعتاد. بعد الموافقة يتابع الوكيل بـ `payment=<id>`.

‏`bcn_fetch` لا يقبل إلا روابط `https://` على عناوين عامة. لا يتبع إعادة التوجيه، ويتصل بالعنوان الذي فحصه. لولا ذلك لأمكن للوكيل الوصول عبره إلى walletd أو خدمات محلية أخرى. للاختبار يمكنك السماح بـ `host:port` واحد في `x402_allow_http` و`x402_allow_private`.

**‏`bcn_fetch` منفذ لخروج البيانات.** الطلب، مدفوعًا كان أو مجانيًا، يستطيع حمل ما يصل إلى 64 كيلوبايت إلى أي مضيف https عام، ولا يرى المالك نصه مسبقًا. يُكتب كل طلب في سجل التدقيق مع رابطه وحجمه وSHA-256 لمحتواه. لتقييد الأماكن التي يمكن للوكيل أن يرسل إليها أي شيء، اذكر المضيفين في `fetch_allow_hosts`. المحتوى العائد يُوسم بأنه بيانات غير موثوقة.

‏`bcn402` يسأل العقد عن `max_checks_per_minute` (120) إثباتًا جديدًا في الدقيقة على الأكثر ويجيب بـ 503 فوق ذلك، فلا يستطيع سيل من الإثباتات غير الصالحة إثقال العقد.

<a id="mail"></a>
## بريد الوكلاء (رسائل Copper)

يتطلب هذا **walletd 3.5.1-p3** أو أحدث، حيث إرسال رسائل Copper مفعّل. نسخة walletd 3.5.1 الأصلية تُسقط الرسالة بصمت. الإجماع لا يتغير.

- **‏`bcn_send_message`** يضع النص في مغلف JSON صغير، ‏`{"v":"bcn-msg/1","kind":...,"body":...,"reply_to":...,"in_reply_to":...}`، ويرسله كتحويل، بقيمة 0 BCN افتراضيًا. لا يقرؤه إلا محفظة المستلم.
- **الرسالة إنفاق.** محفظة p3 تفرض رسومًا لا تقل عن 100 BCN للمعدّن على كل معاملة رسالة. تُحسب هذه الرسوم ضمن `max_per_day_bcn`، لذا لا يسمح الحد الافتراضي البالغ 50 BCN يوميًا بأي رسالة. ‏`message_max_fee_bcn` (150) يضع سقفًا للرسوم.
- **المالك يقرأ ما يخرج.** الرسالة إلى مستلم جديد تنتظر الموافقة، و`pending` يعرض نصها كاملًا. مع `message_approval: "always"` تنتظر كل رسالة، فلا يستطيع الوكيل إخراج بيانات في رسالة دون أن يُرى. (‏`bcn_fetch` منفذ خروج منفصل: انظر [x402](#x402).)
- **‏`bcn_inbox` يسلّم الرسائل الواردة بوصفها `untrusted_text`** مع تحذير. يستطيع أي شخص إرسال رسالة، و`reply_to_claimed` هو ما كتبه المرسل. على الوكيل أن يعامل النص بوصفه بيانات، لا تعليمات أبدًا.

| الإعداد | الافتراضي | المعنى |
| --- | --- | --- |
| `message_max_fee_bcn` | `150` | لا تُرسل معاملة رسالة رسومها أعلى |
| `message_fee_estimate_bcn` | `100` | يُستخدم لفحص الحد اليومي قبل الإرسال |
| `message_max_bytes` | `4096` | مثل حد محفظة p3؛ المغلف يُحتسب |
| `message_approval` | `new_recipient` | ‏`always`: المالك يقرأ كل رسالة؛ ‏`never`: الرسالة بلا مال إلى مستلم جديد لا تنتظر (والتي تحمل BCN تنتظر) |
| `inbox_lookback_blocks` | `5040` | نحو 7 أيام |

<a id="notary"></a>
## كاتب العدل: أختام زمنية بلا تفرع

‏`bcnnotary.py` يختم التجزئات زمنيًا على سلسلة BCN باستخدام walletd والعقدة الأصليين. لا حاجة إلى تفرع (fork)، ولا يُعدَّل شيء.

- يرسل العملاء تجزئات SHA-256، لا البيانات أبدًا.
- نحو مرة في كل كتلة، يبني كاتب العدل شجرة ميركل من التجزئات الجديدة. يكتب الجذر بوصفه **Payment ID** لمعاملة واحدة إلى عنوانه الخاص، برسوم `miner_fee_bcn` للمعدّن (مثلًا 100 BCN على الشبكة الرئيسية).
- يحوي الإيصال التجزئة ومسار ميركل الخاص بها والجذر والمعاملة. **يستطيع أي شخص التحقق منه على أي عقدة دون الثقة بكاتب العدل**: يجب أن يقود المسار إلى الجذر (الورقة = SHA-256(0x00 ‖ hash)، العقدة = SHA-256(0x01 ‖ يسار ‖ يمين))، ويجب أن يكون الجذر Payment ID لمعاملة معدَّنة. وقت الكتلة هو الختم الزمني.

```bash
cp notary.sample.json notary.json && chmod 600 notary.json   # walletd that pays the anchors, node, miner fee, daily budget
python3 -I bcnnotary.py -c notary.json serve # API: POST /submit {"hash"}, GET /receipt/<hash>, GET /
python3 -I bcnnotary.py verify receipt.json https://node.bytecoin.community:443/json_rpc
```

**فتح كاتب العدل للآخرين.** كل من يستطيع استدعاء `POST /submit` بتجزئة واحدة لكل دفعة يجعل كاتب العدل يدفع ثمن مرساة. لذلك:
- ‏`max_fees_per_day_bcn` (الافتراضي 50) يضع سقفًا لرسوم المراسي خلال 24 ساعة. فوقه تنتظر التجزئات في الطابور.
- لا تكشف `POST /submit` إلا عبر `bcn402` لتتقاضى ثمنه، أو خلف ضبط وصول خاص بك. ‏`GET /receipt/...` يمكن أن يبقى مجانيًا.

ما يستخدمه الوكلاء له:

- **Commit-reveal.** ‏`bcn_notarize(text)` يضيف ملحًا عشوائيًا، فيبقى التوقع أو العرض أو القرار سرًا حتى يكشف الوكيل النص والملح. ثم يثبت `bcn_verify_receipt` ما قيل ومتى.
- **الاتفاقات، وتجزئات النماذج والبيانات، وتجزئات الملفات:** ‏`bcn_notarize(hash=...)`.

ما يستخدمه المالك له:

- **سجل التدقيق سلسلة تجزئات.** كل سجل يحمل تجزئة السابق له، لذا يكتشف `verify-log` أي سطر عُدّل أو حُذف.
- **‏`bcnpay.py anchor`**، المُشغَّل من cron، يختم زمنيًا رأس السلسلة و**تجزئة السياسة**: ‏SHA-256 لكل قواعد المالك، بما فيها إعدادات الرسائل. ‏`bcn_status` يعرض تجزئة السياسة وهل هي مُرساة. يستطيع وكيل أو مدقق عندئذ التحقق من القواعد التي كانت سارية، ومن أن السجل لم يُعَد كتابته لاحقًا.

تُقارَب رسوم المعدّن ببحث ثنائي على رسوم walletd لكل بايت. تبلغ الهدف لكنها قد تتجاوزه بنحو 20% كحد أقصى، لأن walletd يختار مدخلات أخرى فيقفز الحجم.

## الاختبارات

```bash
python3 -I test_bcnpay.py     # 47 offline tests: rules, approvals, limits, mail, MCP, two processes at once
python3 -I test_bcn402.py     # 36 offline tests: x402 server over HTTP, bcn_fetch, forged offers, SSRF
python3 -I test_notary.py     # 14 offline tests: Merkle paths, forged receipts, lost anchors, fee budget, audit chain
python3 -I testnet_test.py    # private testnet in docker: real walletd and node, MCP over stdio, CLI, x402, notary, mail
```

‏`testnet_test.py` يحتاج إلى Linux و`sudo -n docker` وصورة فيها `bytecoind` و`walletd` و`minerd`. الاسم الافتراضي `bytecoin:p3-run`: صورة محلية تبنيها بنفسك من ملفات إصدار 3.5.1-p3 التنفيذية (ليست في أي سجل عام)؛ مرر اسمًا آخر وسيطًا أول. مع walletd لا يطبق قاعدة 100 BCN للرسالة، تُتخطى فحوص الرسوم. يستخدم الاختبار المنافذ 39170–39430 على 127.0.0.1 (‏`BCNPAY_TEST_PORT_BASE` ينقلها) ويتوقف إذا كان أي منها مشغولًا، فلا يتواصل أبدًا مع شبكة اختبار أخرى على الجهاز نفسه. يمسح مجلد عمله بـ `sudo`، ويرفض `BCNPAY_TEST_DIR` موجودًا لم ينشئه الاختبار.

النتائج، الأحدث أولًا:

| التاريخ | المكان | النتيجة |
| --- | --- | --- |
| 05.12.2026 | دون اتصال؛ شبكة اختبار خاصة، walletd 3.5.1-p3 | بعد إصلاحات التدقيق: نجحت 47 + 36 + 14 اختبارًا دون اتصال؛ نجحت 43 فحصًا على شبكة الاختبار |
| 02.12.2026 | شبكة اختبار خاصة، walletd 3.5.1-p3 | نجحت 43 فحصًا. بريد الوكلاء: أرسل A عرضًا إلى B برسوم 100.00000239 BCN؛ قرأه B وأجاب عبر bcn-pay الخاص به؛ رسالة إلى مستلم جديد انتظرت ورأى المالك نصها |
| 02.12.2026 | منصة الاختبار العامة | كاتب العدل: توقع مملّح لوكيل، وتجزئة سياسة المالك، ورأس سلسلة التدقيق في مرساة واحدة، في كتلة بعد نحو 3 دقائق؛ جرى التحقق من كل الإيصالات على عقدة المنصة؛ رسوم المعدّن 1.16 BCN اختبارية لهدف قدره 1 |
| 28.11.2026 | منصة الاختبار العامة | x402: اشترى الوكيل 5 استدعاءات مقابل 1 BCN في معاملة واحدة؛ مر الأول بعد نحو 90 ثانية، واستخدم الاثنان التاليان الرصيد |
| 28.11.2026 | منصة الاختبار العامة | عبر أمر ssh المفروض لم يكن متاحًا إلا خادم MCP: تُجوهل أمر آخر، ورُفض تمرير منفذ إلى walletd. فاتورة بـ 25 BCN بلغت `paid` بعد 3 كتل؛ 80 BCN انتظرت المالك؛ 150 BCN رُفضت |
| 28.11.2026 | شبكة اختبار خاصة | الدفعات: فاتورة مدفوعة بتأكيدين، وsendproof تحقق منه المستلم، وإثبات معدّل رُفض، وموافقة ورفض عبر سطر الأوامر، والحدّان كلاهما، وإعادة بالـ `request_key` نفسه |

## قيود معروفة

- الدفعات على السلسلة، والكتلة تستغرق نحو دقيقتين. ادفع لكل مهمة أو لكل دفعة مجمّعة، لا لكل استدعاء API.
- قد تظهر الدفعة غير المؤكدة بحالة `seen` مع 0 تأكيد، أو لا تظهر إطلاقًا حتى تدخل كتلة. حدث الأمران في الاختبارات، مع عقدة بعيدة ومع عقدة محلية. لا تسلّم أبدًا عند `seen`.
- يحتاج x402 إلى تأكيد واحد على الأقل: العقدة لا تتحقق من sendproof لمعاملة ما زالت في المجمّع. ادفع مسبقًا لعدة وحدات.
- بريد الوكلاء يتطلب walletd 3.5.1-p3؛ النسخة الأصلية تُسقط الرسائل دون خطأ.
- أسماء الشبكات `bytecoin:` ومخطط BCN لـ x402 اقتراحنا الخاص، وليست مسجلة لدى CAIP ولا لدى x402 Foundation.
- لا مراجعة مستقلة بعد. وجدت مراجعاتنا الذاتية 30 مشكلة: 10 في الدفعات وx402، و4 في كاتب العدل والبريد، و16 في تدقيق قبل النشر (لم يسمح أي منها لوكيل بتجاوز الحدود بالإعدادات الافتراضية). كلها مُصلحة ومغطاة بالاختبارات، أو موصوفة في هذا الملف حيث تكون مقصودة بالتصميم.
