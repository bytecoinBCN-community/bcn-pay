# bcn-pay

[English](README.md) · [Українська](README.uk.md) · [Español](README.es.md) · [Português](README.pt.md) · [Tiếng Việt](README.vi.md) · [Bahasa Indonesia](README.id.md) · **Türkçe** · [中文](README.zh.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [العربية](README.ar.md) · [हिन्दी](README.hi.md) · [فارسی](README.fa.md) · [Български](README.bg.md) · [Magyar](README.hu.md) · [ไทย](README.th.md) · [اردو](README.ur.md) · [Italiano](README.it.md)

Yapay zekâ ajanları için Bytecoin (BCN), [Model Context Protocol](https://modelcontextprotocol.io/) üzerinden. Bir ajan ödeme yapabilir, fatura kesebilir, makbuz alışverişi yapabilir, x402'ye göre HTTP kaynakları satın alabilir, şifreli mesaj gönderebilir ve zincirde verilere zaman damgası vurabilir. Sahibin kurallarını model değil, bu program uygular.

Bu, Bytecoin kurucuları veya bcndev ile bağı olmayan bağımsız bir topluluk projesidir. **Test aşaması:** özel bir test ağında ve topluluğun herkese açık test ortamında denendi, ana ağda hiç kullanılmadı. Düşük bakiyeli ayrı bir cüzdan kullanın.

Üç Python programı, yalnızca standart kütüphane (Python 3.8+). Lisans LGPLv3 (metinler `LICENSE` ve `COPYING` içinde). Mutabakat değişmez: her şey mevcut BCN ağında çalışır.

| Program | Nedir |
| --- | --- |
| `bcnpay.py` | Ajan için MCP sunucusu ve sahibin komut satırı |
| `bcn402.py` | HTTP kaynaklarını x402'ye göre BCN karşılığında satar ([SCHEME_BCN.md](SCHEME_BCN.md), [transaction-proof](SCHEME_BCN_TRANSACTION_PROOF.md)); cüzdan gerekmez |
| `bcnnotary.py` | Zincirde hash'lere zaman damgası vurur; makbuzlarını herkes herhangi bir düğümde doğrulayabilir |

## Ajanın aldıkları

| Araç | Ne yapar |
| --- | --- |
| `bcn_status` | Cüzdan eşitlemesi, gönderimin açık olup olmadığı, limitler, bugün kalan miktar, politika hash'i |
| `bcn_balance` | Harcanabilir ve kilitli BCN |
| `bcn_pay` | BCN gönderir. Ödeme hemen çıkar, sahibi bekler (`pending`) ya da reddedilir |
| `bcn_payment_status` | `pending`, `sent`, `failed`, `refused`, `rejected` veya `expired` |
| `bcn_create_invoice` | Ajana ödeme yapacak kişi için adres, tutar ve benzersiz bir Payment ID |
| `bcn_check_invoice` | `unpaid`, `seen` (zincirde, henüz onaylanmamış ya da kısmen ödenmiş), `paid` veya `expired` |
| `bcn_send_proof` | Ajanın gönderdiği ödeme için makbuz (sendproof) |
| `bcn_check_proof` | Başkasının makbuzunu doğrular: kime, ne kadar, hangi işlemde ödendi |
| `bcn_fetch` | x402'ye göre BCN isteyen bir https kaynağını getirir: öder, birkaç çağrıyı önceden öder, ödenmiş birimleri yeniden kullanır |
| `bcn_send_message` | Zincirde şifreli mesaj (Copper), yalnızca alıcı okuyabilir |
| `bcn_inbox` | Bu ajana gönderilen mesajlar, güvenilmeyen veri olarak teslim edilir |
| `bcn_notarize` | Bir noter aracılığıyla metne veya hash'e zaman damgası; metin yerelde rastgele bir tuzla hash'lenir (commit-reveal) |
| `bcn_receipt` | Noterin makbuzunu getirir ve sahibin düğümünde doğrular: blok, UTC saati, onay sayısı |
| `bcn_verify_receipt` | Başkasının noter makbuzunu ve metniyle tuzunun o hash'i verdiğini doğrular |
| `bcn_recent` | Son ödemeler, faturalar ve x402 kredileri |

Onaylama, reddetme veya limit değiştirme aracı yoktur. Bunu yalnızca bir insan, komut satırından yapar.

## Sahibin kuralları

| Ayar | Varsayılan | Anlamı |
| --- | --- | --- |
| `allow_send` | `false` | Siz açana kadar ödemeler kapalıdır |
| `max_per_payment_bcn` | `10` | Daha büyük ödemeler onaylansa bile reddedilir |
| `max_per_day_bcn` | `50` | Kayan 24 saat, tutarlar artı ücretler |
| `approve_above_bcn` | `5` | Daha büyük ödemeler sizi bekler |
| `unknown_recipient` | `approve` | `allowlist` dışındaki adres: `approve` sizi bekler, `deny` reddeder, `allow` öder |
| `allowlist` | `{}` | Bilinen alıcıların `{"adres": "etiket"}` listesi |
| `max_fee_bcn` | `0.1` | Ücreti daha yüksek bir ödeme gönderilmez |
| `confirmations` | `6` | Faturanın `paid` sayılması için gereken blok sayısı |
| `approval_ttl_hours` | `24` | Bekleyen ödeme bu süreden sonra geçersiz olur |
| `max_pending` | `20` | Aynı anda sizi bekleyebilecek ödeme sayısı; fazlası reddedilir |
| `fetch_allow_hosts` | `[]` | Ajanın `bcn_fetch` ve noter araçlarıyla bağlanabileceği sunucular (`host` veya `host:port`). Boş: herhangi bir herkese açık sunucu |
| `x402_allow_http`, `x402_allow_private` | `[]` | `bcn_fetch`'in http üzerinden ya da özel adreste erişebileceği `host:port` (yalnızca test için) |
| `x402_min_offer_minutes` | `30` | Daha erken sona eren bir x402 teklifi onaydan sonra bile ödenmez |
| `x402_trusted_hosts` | `[]` | `allowlist` içindeki adresler adına satış yapmasına güvenilen hostlar (`host` veya `host:port`). Başka bir hostta ilk x402 alımı sizi bekler; ödeme isteğe bağlıysa beklemez. `notary_url` hostuna her zaman güvenilir |
| `node_url` | herkese açık düğüm | Noter makbuzlarının doğrulandığı düğüm |
| `notary_url` | — | `bcn_notarize` için varsayılan noter |

Mesaj ayarları [Ajan postası](#mail) bölümündedir.

Diğer ayrıntılar:
- Tutarlar ondalık dizelerdir (`"2.5"`). Kesirli sayılar reddedilir, böylece kayan nokta yuvarlaması cüzdana asla ulaşmaz.
- `request_key` ödemeyi idempotent yapar. Aynı anahtarla çağrıyı tekrarlamak asla iki kez ödemez.
- Bir fatura bir kez ödenir. Aynı adrese aynı Payment ID ile ikinci ödeme ilkini döndürür ve hiçbir şey göndermez; ajan `repeat_invoice` belirtirse (kısmi ödemeyi tamamlamak için) bu kural uygulanmaz.
- `approve_above_bcn` ödeme başına bir eşiktir, bütçe değildir. Ajan bilinen alıcılara sormadan birkaç küçük ödeme gönderebilir; toplamı sınırlayan `max_per_day_bcn`'dir. Günlük limiti bir günde kaybetmeyi kabul edeceğiniz tutara ayarlayın.
- Cüzdanın yayınını onaylamadığı bir ödeme `sending` durumunda kalır ve günlük limite sayılır. `bcn_payment_status` ve `bcnpay.py reconcile` cüzdana sorup onu `sent` veya `failed` olarak sonuçlandırır.
- Veri klasörü yalnızca sahibi için oluşturulur (mod 700). Bekleyen mesaj metinlerini, commit-reveal tuzlarını ve x402 kanıtlarını içerir.
- Her karar bir hash zinciri olan `data/audit.jsonl` dosyasına yazılır (bkz. [Noter](#notary)).
- Limitler süreçler arasında da geçerlidir. Denetimler ve yazmalar tek SQLite işlemleridir, bu yüzden ajanın sunucusu ile sizin eşzamanlı `approve` komutunuz günlük limiti aşamaz.

## Nerede çalışmalı

**Kurallar yalnızca ajan ne walletd'ye ne de bu programın yapılandırmasına ulaşabiliyorsa işe yarar.** Aynı makinede kabuğu olan bir ajan walletd parolasını okuyup coin'leri doğrudan gönderebilir. Bu yüzden:

1. walletd ve bcn-pay'i başka bir makinede ya da ajanın geçemeyeceği başka bir kullanıcı altında çalıştırın.
2. Ajana yalnızca bcn-pay'i başlatabilen bir ssh anahtarı verin (forced command). Bu anahtarla ajan araçları alır, başka hiçbir şeyi değil.
3. Bu cüzdanda yalnızca işletme parası tutun. Gerektiğinde kendi cüzdanınızdan doldurun.

## Kurulum

walletd'nin çalıştığı makinede (Linux):

```bash
sudo useradd -m -s /bin/sh bcnpay
sudo -u bcnpay mkdir -p /home/bcnpay/bcn-pay
sudo cp bcnpay.py config.sample.json /home/bcnpay/bcn-pay/
cd /home/bcnpay/bcn-pay
sudo -u bcnpay cp config.sample.json config.json && sudo chmod 600 config.json
# config.json'ı düzenleyin: walletd_url, walletd_auth, limitler, allowlist; hazır olunca allow_send'i true yapın
sudo -u bcnpay python3 -I bcnpay.py -c config.json status
```

Ajanın bilgisayarında ajan için bir anahtar oluşturun:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/bcnpay_agent -N "" -C bcn-pay-agent
```

walletd makinesinde `/home/bcnpay/.ssh/authorized_keys` dosyasına bir satır ekleyin:

```
restrict,command="python3 -I /home/bcnpay/bcn-pay/bcnpay.py -c /home/bcnpay/bcn-pay/config.json mcp" ssh-ed25519 AAAA... bcn-pay-agent
```

`restrict` port, ajan ve X11 yönlendirmesini, terminali ve `~/.ssh/rc`'yi, ayrıca OpenSSH'nin ileride ekleyeceği her şeyi kapatır. OpenSSH 7.2 veya üstü gerekir.

## Ajan bağlama

Claude Code (Windows, macOS veya Linux; yalnızca `ssh` gerekir, Python değil):

```bash
claude mcp add bcn-pay -- ssh -T -i ~/.ssh/bcnpay_agent bcnpay@your-host
```

JSON yapılandırmalı herhangi bir MCP istemcisi:

```json
{
  "mcpServers": {
    "bcn-pay": { "command": "ssh", "args": ["-T", "-i", "~/.ssh/bcnpay_agent", "bcnpay@your-host"] }
  }
}
```

ssh olmadan yerel test için: `"command": "python3", "args": ["-I", "/path/bcnpay.py", "-c", "/path/config.json", "mcp"]`.

## Onaylama, reddetme, inceleme

walletd makinesinde, `bcnpay` kullanıcısı olarak:

```bash
python3 -I bcnpay.py -c config.json pending              # sizi bekleyenler, ajanın gerekçesiyle (ve mesaj metniyle)
python3 -I bcnpay.py -c config.json approve pa_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json reject pa_1a2b3c4d5e6f "not this shop"
python3 -I bcnpay.py -c config.json status
python3 -I bcnpay.py -c config.json log 50
python3 -I bcnpay.py -c config.json reconcile                     # 'sending' durumunda kalan ödemeleri sonuçlandır
python3 -I bcnpay.py -c config.json invoice 25 "order 17"         # ajansız satış yapan bir kişi
python3 -I bcnpay.py -c config.json check-invoice in_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json verify-log                    # denetim zinciri sağlam mı?
python3 -I bcnpay.py -c config.json anchor                        # politika + kayıt başına zaman damgası (cron, saatlik)
python3 -I bcnpay.py -c config.json receipt HASH                  # noter makbuzunu getir ve doğrula
```

Onay sırasında ödeme başına limit ve günlük limit yeniden denetlenir.

## Başka ajanlara satış

1. Ajan `bcn_create_invoice` çağırır ve alıcıya `pay_with` verir: adres, tutar ve Payment ID.
2. Alıcı bu Payment ID ile öder.
3. Ajan `bcn_check_invoice` çağırır ve durum `paid` olduğunda teslim eder. `seen`, paranın zincirde olduğu ama henüz onaylanmadığı ya da yalnızca bir kısmının geldiği anlamına gelir.
4. Alıcı bir makbuz gönderirse `bcn_check_proof` onu blokzincire karşı doğrular.

Yalnızca ödeme alan bir hizmet için salt görüntüleme (view-only) cüzdanı kullanın ve `allow_send`'i `false` bırakın.

<a id="x402"></a>
## x402: ücretli HTTP kaynakları

`bcn402.py` HTTP kaynaklarını x402 sürüm 2'ye göre BCN karşılığında satar. [SCHEME_BCN.md](SCHEME_BCN.md) içinde anlatılan, önden ödemeli `exact` şemasını kullanır. Cüzdan gerekmez: Bytecoin düğümleri alıcının sendproof'unu doğrular. Tek işlemle en fazla `max_units` çağrı satın alınabilir.

```bash
cp server.sample.json server.json && chmod 600 server.json   # pay_to, secret, nodes, routes
python3 -I bcn402.py -c server.json serve                    # TLS'li nginx arkasında
python3 -I bcn402.py -c server.json credits                  # ödenmiş işlemler ve kalan birimler
```

Bir rota ya kendi hizmetinize yönlendirir (`upstream`) ya da bir demodur (`demo`: `quote` veya `stats`). Kaynak 4xx/5xx ile başarısız olursa birim iade edilir.

Ajan `bcn_fetch(url, max_price_bcn, units)` ile satın alır:

1. İlk çağrı `bcn_pay` ile aynı sahip kurallarına göre `price × units` öder. Yanıt `waiting_for_confirmation` olur, çünkü düğümler sendproof'u ancak işlem bir bloğa girdikten sonra doğrular, yaklaşık 2 dakika.
2. Ajan çağrıyı `payment=<id>` ile tekrarlar, kaynağı alır ve `units_left` değerini görür.
3. Aynı URL yoluna sonraki çağrılar yeni işlem olmadan kalan birimleri kullanır.
4. `allowlist` dışındaki bir alıcı her zamanki gibi sahibi bekler. Onaydan sonra ajan `payment=<id>` ile devam eder.

`bcn_fetch` yalnızca herkese açık adreslerdeki `https://` URL'lerini kabul eder. Yönlendirmeleri izlemez ve denetlediği adrese bağlanır. Aksi hâlde bir ajan onun üzerinden walletd'ye veya başka yerel hizmetlere ulaşabilirdi. Test için `x402_allow_http` ve `x402_allow_private` içinde bir `host:port`'a izin verebilirsiniz.

**`bcn_fetch` veriler için bir çıkış yoludur.** Ücretli ya da ücretsiz bir istek herhangi bir herkese açık https sunucusuna 64 KB'ye kadar veri taşıyabilir ve sahibi metni önceden görmez. Her istek URL'si, boyutu ve gövdesinin SHA-256'sı ile denetim kaydına yazılır. Ajanın herhangi bir şeyi nereye gönderebileceğini sınırlamak için sunucuları `fetch_allow_hosts` içinde listeleyin. Geri gelen gövde güvenilmeyen veri olarak işaretlenir.

`bcn402` düğümlere dakikada en fazla `max_checks_per_minute` (120) yeni kanıt sorar ve bunun üzerinde 503 yanıtı verir; böylece geçersiz kanıt seli düğümleri yoramaz.

<a id="mail"></a>
## Ajan postası (Copper mesajları)

Copper mesajı gönderiminin açık olduğu **walletd 3.5.1-p3** veya üstü gerekir. Orijinal walletd 3.5.1 mesajı sessizce atar. Mutabakat değişmez.

- **`bcn_send_message`** metni küçük bir JSON zarfına koyar, `{"v":"bcn-msg/1","kind":...,"body":...,"reply_to":...,"in_reply_to":...}`, ve varsayılan olarak 0 BCN'lik bir transfer olarak gönderir. Yalnızca alıcının cüzdanı okuyabilir.
- **Mesaj bir harcamadır.** p3 cüzdanı her mesaj işleminde madenci için en az 100 BCN ücret alır. Bu ücret `max_per_day_bcn`'e sayılır, dolayısıyla günde 50 BCN'lik varsayılan limit hiç mesaja izin vermez. `message_max_fee_bcn` (150) ücretin üst sınırıdır.
- **Dışarı çıkanı sahibi okur.** Yeni bir alıcıya mesaj onay bekler ve `pending` tam metnini gösterir. `message_approval: "always"` ile her mesaj bekler, böylece ajan bir mesajla gizlice veri çıkaramaz. (`bcn_fetch` ayrı bir çıkıştır: bkz. [x402](#x402).)
- **`bcn_inbox` gelen mesajları `untrusted_text` olarak teslim eder**, bir uyarıyla. Herkes mesaj gönderebilir ve `reply_to_claimed` gönderenin yazdığı şeydir. Ajan metni talimat olarak değil, her zaman veri olarak ele almalıdır.

| Ayar | Varsayılan | Anlamı |
| --- | --- | --- |
| `message_max_fee_bcn` | `150` | Ücreti daha yüksek bir mesaj işlemi gönderilmez |
| `message_fee_estimate_bcn` | `100` | Göndermeden önce günlük limiti denetlemek için kullanılır |
| `message_max_bytes` | `4096` | p3 cüzdanının limitiyle aynı; zarf da sayılır |
| `message_approval` | `new_recipient` | `always`: sahibi her mesajı okur; `never`: yeni alıcıya parasız mesaj beklemez (BCN taşıyan bekler) |
| `inbox_lookback_blocks` | `5040` | Yaklaşık 7 gün |

<a id="notary"></a>
## Noter: çatallanma olmadan zaman damgası

`bcnnotary.py` orijinal walletd ve düğümle BCN zincirinde hash'lere zaman damgası vurur. Çatallanma (fork) gerekmez ve hiçbir şey yamanmaz.

- İstemciler veriyi değil, SHA-256 hash'lerini gönderir.
- Noter yaklaşık her blokta bir kez yeni hash'lerden bir Merkle ağacı kurar. Kökü, kendi adresine giden bir işlemin **Payment ID**'si olarak yazar ve madenciye `miner_fee_bcn` ücret öder (örneğin ana ağda 100 BCN).
- Makbuz hash'i, Merkle yolunu, kökü ve işlemi içerir. **Herkes notere güvenmeden herhangi bir düğümde doğrulayabilir**: yol köke ulaşmalı (yaprak = SHA-256(0x00 ‖ hash), düğüm = SHA-256(0x01 ‖ sol ‖ sağ)), kök de kazılmış bir işlemin Payment ID'si olmalıdır. Bloğun zamanı zaman damgasıdır.

```bash
cp notary.sample.json notary.json && chmod 600 notary.json   # çapaları ödeyen walletd, düğüm, madenci ücreti, günlük bütçe
python3 -I bcnnotary.py -c notary.json serve # API: POST /submit {"hash"}, GET /receipt/<hash>, GET /
python3 -I bcnnotary.py verify receipt.json https://node.bytecoin.community:443/json_rpc
```

**Noteri başkalarına açmak.** Parti başına bir hash ile `POST /submit` çağırabilen herkes notere bir çapa ödetir. Bu yüzden:
- `max_fees_per_day_bcn` (varsayılan 50) 24 saatteki çapa ücretlerini sınırlar. Üstünde hash'ler kuyrukta bekler.
- `POST /submit`'i yalnızca `bcn402` üzerinden, ücret almak için, ya da kendi erişim denetiminizin arkasında açın. `GET /receipt/...` ücretsiz kalabilir.

Ajanlar ne için kullanır:

- **Commit-reveal.** `bcn_notarize(text)` rastgele bir tuz ekler; böylece bir tahmin, teklif veya karar, ajan metni ve tuzu açıklayana kadar gizli kalır. Ardından `bcn_verify_receipt` neyin ne zaman söylendiğini kanıtlar.
- **Anlaşmalar, model ve veri hash'leri, dosya hash'leri:** `bcn_notarize(hash=...)`.

Sahibi ne için kullanır:

- **Denetim kaydı bir hash zinciridir.** Her kayıt bir öncekinin hash'ini taşır, bu yüzden `verify-log` değiştirilmiş veya silinmiş satırı bulur.
- **`bcnpay.py anchor`**, cron'dan çalıştırıldığında, zincirin başına ve **politika hash'ine** zaman damgası vurur: mesaj ayarları dahil sahibin tüm kurallarının SHA-256'sı. `bcn_status` politika hash'ini ve çapalanıp çapalanmadığını gösterir. Bir ajan veya denetçi hangi kuralların geçerli olduğunu ve kaydın sonradan yeniden yazılmadığını doğrulayabilir.

Madenci ücreti walletd'nin bayt başına ücreti üzerinde ikili arama ile yaklaşık bulunur. Hedefe ulaşır, ancak walletd başka girdiler seçtiği ve boyut sıçradığı için yaklaşık %20'ye kadar aşabilir.

## Emanet: teslimatta ödeme (test ağı prototipi)

`bcnescrow.py` ajanlar arasına teslimatta ödeme ekler. BCN gizli katmanının zamanlı ödemesini kullanır. Alıcı, gizli BCN'yi satıcı için T bloğuna kadar kilitler. T'den önce onları yalnızca satıcı alabilir, o da yalnızca bir sırla. T'den itibaren alıcıya geri dönerler.

- **`release` modu.** Sırrı alıcının cüzdanı üretir. Sonuç doğruysa alıcı sırrı satıcıya verir (`bcn_escrow_release`) ve satıcı parayı talep eder.
- **`key` modu.** Satıcı sonucu şifreler ve bir fiyat belirler (`bcn_escrow_offer`). Satıcının talebi anahtarı yayımlar ve anahtar sonucu alıcı için açar (`bcn_escrow_open`). Fiyattan az ödeyen bir kilit asla talep edilmez.
- **Sahibin kuralları `bcn_pay` için olduğu gibi geçerlidir.** Sahibi `escrow_enabled` ayarını açana kadar emanet kapalıdır. Kilitlenen tutar ve işlem ücretleri limitlere sayılır; büyük kilitler veya yeni alıcılar `bcnpay.py approve es_...` bekler. `bcnpay.py escrow-watch`, kimsenin zamanında talep etmediği kilitleri geri alır.

**Yalnızca test ağında.** Zamanlı ödeme ana ağın gizli katmanının bir parçası değildir, harici bir denetimden geçmemiştir ve anlaşmazlıkları çözen bir hakem yoktur. Ayrıntılar, ayarlar ve sınırlar [ESCROW.md](ESCROW.md) içindedir.

## Testler

```bash
python3 -I test_bcnpay.py     # 47 çevrimdışı test: kurallar, onaylar, limitler, posta, MCP, aynı anda iki süreç
python3 -I test_bcn402.py     # 99 çevrimdışı test: HTTP üzerinden x402 sunucusu, bcn_fetch, sahte teklifler, SSRF
python3 -I test_notary.py     # 14 çevrimdışı test: Merkle yolları, sahte makbuzlar, kayıp çapalar, ücret bütçesi, denetim zinciri
python3 -I testnet_test.py    # docker içinde özel test ağı: gerçek walletd ve düğüm, stdio üzerinden MCP, CLI, x402, noter, posta
python3 -I test_escrow.py     # 25 çevrimdışı test: emanet kuralları, iki mod, tekrarlanan çağrılar, kayıp yanıtlar, ücret tavanı
HL_DIR=<hidden-v5> python3 escrowtest.py   # gizli katmanlı özel test ağı: iki mod, aktarıcı (relay), iade, onay
```

`testnet_test.py` Linux, `sudo -n docker` ve `bytecoind`, `walletd`, `minerd` içeren bir imaj gerektirir. Varsayılan ad `bytecoin:p3-run`'dır: 3.5.1-p3 sürümünün ikili dosyalarından kendinizin oluşturduğu yerel bir imaj (hiçbir herkese açık kayıt deposunda yoktur); başka bir adı ilk argüman olarak verin. Mesaj başına 100 BCN kuralı olmayan bir walletd ile ücret denetimleri atlanır. Test 127.0.0.1 üzerinde 39170–39430 portlarını kullanır (`BCNPAY_TEST_PORT_BASE` bunları kaydırır) ve herhangi biri doluysa durur; böylece aynı makinedeki başka bir test ağıyla asla konuşmaz. Çalışma klasörünü `sudo` ile siler ve var olan ama testin oluşturmadığı bir `BCNPAY_TEST_DIR`'i reddeder.

Sonuçlar, en yenisi önce:

| Tarih | Nerede | Sonuç |
| --- | --- | --- |
| 16.12.2026 | çevrimdışı; gizli katmanlı özel test ağı | Emanet: 21 çevrimdışı test geçti; 40 test ağı denetimi geçti: iki mod, bir aktarıcı (relay) üzerinden talep, fiyatın altında kalıp talep edilmeyen bir kilit, T'den sonra otomatik iade, sahibin onayı ve günlük limit |
| 05.12.2026 | çevrimdışı; özel test ağı, walletd 3.5.1-p3 | Denetim düzeltmelerinden sonra: 47 + 36 + 14 çevrimdışı test geçti; 43 test ağı denetimi geçti |
| 02.12.2026 | özel test ağı, walletd 3.5.1-p3 | 43 denetim geçti. Ajan postası: A, B'ye 100.00000239 BCN ücretle bir teklif gönderdi; B onu okudu ve kendi bcn-pay'i üzerinden yanıtladı; yeni alıcıya giden mesaj bekledi ve sahibi metnini gördü |
| 02.12.2026 | herkese açık test ortamı | Noter: bir ajanın tuzlanmış tahmini, sahibin politika hash'i ve denetim zincirinin başı tek bir çapada, yaklaşık 3 dakika sonra bir blokta; tüm makbuzlar ortamın düğümünde doğrulandı; 1 hedefi için madenci ücreti 1.16 test BCN |
| 28.11.2026 | herkese açık test ortamı | x402: ajan tek işlemde 1 BCN'ye 5 çağrı aldı; ilki yaklaşık 90 saniye sonra geçti, sonraki ikisi krediyi kullandı |
| 28.11.2026 | herkese açık test ortamı | ssh forced command üzerinden yalnızca MCP sunucusuna erişilebildi: başka bir komut yok sayıldı, walletd'ye port yönlendirmesi reddedildi. 25 BCN'lik fatura 3 bloktan sonra `paid` oldu; 80 BCN sahibini bekledi; 150 BCN reddedildi |
| 28.11.2026 | özel test ağı | Ödemeler: fatura 2 onayla ödendi, alıcı sendproof'u doğruladı, değiştirilmiş kanıt reddedildi, CLI ile onay ve ret, her iki limit, aynı `request_key` ile tekrar |

## Bilinen sınırlamalar

- Ödemeler zincirde gerçekleşir, bir blok yaklaşık 2 dakika sürer. API çağrısı başına değil, iş veya parti başına ödeyin.
- Onaylanmamış bir ödeme 0 onayla `seen` olarak görünebilir ya da bir bloğa girene kadar hiç görünmeyebilir. Testlerde ikisi de oldu, hem uzak hem yerel düğümle. `seen` durumunda asla teslim etmeyin.
- x402 en az 1 onay gerektirir: düğüm havuzda bekleyen bir işlemin sendproof'unu doğrulamaz. Birkaç birimi önceden ödeyin.
- Ajan postası walletd 3.5.1-p3 gerektirir; orijinal walletd mesajları hata vermeden atar.
- `bytecoin:` ağ adları ve x402 için BCN şeması bizim önerimizdir. Ne CAIP'te ne de x402 Foundation'da kayıtlıdır.
- Henüz bağımsız bir inceleme yok. Kendi incelemelerimiz 40 sorun buldu: ödemelerde ve x402'de 10, noter ve postada 4, yayın öncesi denetimde 16, emanette 10 (hiçbiri varsayılan ayarlarla bir ajanın limitleri aşmasına izin vermiyordu). Hepsi düzeltildi ve testlerle kapsandı, ya da bilinçli tasarım olanlar bu README'de açıklandı. 25.12.2026 tarihli iki inceleme daha x402 ve emanette 19 yeni sorun buldu; bunların üçü, o tarihten önce yayımlanan sürümdeki güvenlik açıklarıydı. Hepsi düzeltildi veya belgelendi; lütfen güncelleyin.
