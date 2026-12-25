# bcn-pay

[English](README.md) · [Українська](README.uk.md) · [Español](README.es.md) · [Português](README.pt.md) · [Tiếng Việt](README.vi.md) · [Bahasa Indonesia](README.id.md) · [Türkçe](README.tr.md) · [中文](README.zh.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [العربية](README.ar.md) · [हिन्दी](README.hi.md) · [فارسی](README.fa.md) · [Български](README.bg.md) · **Magyar** · [ไทย](README.th.md) · [اردو](README.ur.md) · [Italiano](README.it.md)

Bytecoin (BCN) MI-ügynököknek, a [Model Context Protocol](https://modelcontextprotocol.io/) révén. Az ügynök fizethet, számlát állíthat ki, nyugtákat cserélhet, HTTP-erőforrásokat vásárolhat x402 szerint, titkosított üzeneteket küldhet, és időbélyeget tehet adatokra a láncon. A tulajdonos szabályait ez a program érvényesíti, nem a modell.

Független közösségi projekt, nem kapcsolódik a Bytecoin alapítóihoz vagy a bcndev-hez. **Tesztszakasz:** privát tesztneten és a közösség nyilvános tesztállomásán ellenőrizve, a fő hálózaton soha. Használjon külön tárcát kis egyenleggel.

Három Python-program, csak szabványos könyvtárral (Python 3.8+). Licenc: LGPLv3 (szövegek a `LICENSE` és a `COPYING` fájlban). A konszenzus változatlan: minden a meglévő BCN-hálózaton fut.

| Program | Mi ez |
| --- | --- |
| `bcnpay.py` | MCP-szerver az ügynöknek és parancssor a tulajdonosnak |
| `bcn402.py` | HTTP-erőforrásokat árul BCN-ért x402 szerint ([SCHEME_BCN.md](SCHEME_BCN.md), [transaction-proof](SCHEME_BCN_TRANSACTION_PROOF.md)); nem kell hozzá tárca |
| `bcnnotary.py` | Hasheket időbélyegez a láncon; a nyugtáit bárki ellenőrizheti bármelyik csomóponton |

## Mit kap az ügynök

| Eszköz | Mit csinál |
| --- | --- |
| `bcn_status` | A tárca szinkronja, engedélyezett-e a küldés, a limitek, mennyi maradt mára, a szabályzat hashe |
| `bcn_balance` | Elkölthető és zárolt BCN |
| `bcn_pay` | BCN küldése. A fizetés azonnal elmegy, a tulajdonosra vár (`pending`), vagy elutasítják |
| `bcn_payment_status` | `pending`, `sent`, `failed`, `refused`, `rejected` vagy `expired` |
| `bcn_create_invoice` | Cím, összeg és egyedi Payment ID annak, aki az ügynöknek fizet |
| `bcn_check_invoice` | `unpaid`, `seen` (a láncon, még nincs megerősítve vagy részben fizetve), `paid` vagy `expired` |
| `bcn_send_proof` | Nyugta (sendproof) az ügynök által küldött fizetésről |
| `bcn_check_proof` | Más nyugtájának ellenőrzése: kinek, mennyit, melyik tranzakcióban fizettek |
| `bcn_fetch` | Olyan https-erőforrás lekérése, amely x402 szerint BCN-t kér: fizetés, több hívás előre fizetése, a kifizetett egységek újrahasznosítása |
| `bcn_send_message` | Titkosított üzenet a láncon (Copper), csak a címzett olvashatja |
| `bcn_inbox` | Az ügynöknek küldött üzenetek, nem megbízható adatként átadva |
| `bcn_notarize` | Szöveg vagy hash időbélyegzése közjegyzőn keresztül; a szöveget helyben, véletlen sóval hasheli (commit-reveal) |
| `bcn_receipt` | A közjegyző nyugtájának lekérése és ellenőrzése a tulajdonos csomópontján: blokk, UTC-idő, megerősítések |
| `bcn_verify_receipt` | Más közjegyzői nyugtájának ellenőrzése, és hogy a szövege és sója kiadja-e a hasht |
| `bcn_recent` | Legutóbbi fizetések, számlák és x402-kreditek |

Nincs eszköz jóváhagyásra, elutasításra vagy a limitek módosítására. Ezt csak ember teheti meg, parancssorból.

## A tulajdonos szabályai

| Beállítás | Alapérték | Jelentés |
| --- | --- | --- |
| `allow_send` | `false` | A fizetések ki vannak kapcsolva, amíg be nem kapcsolja őket |
| `max_per_payment_bcn` | `10` | A nagyobb fizetéseket elutasítja, jóváhagyással is |
| `max_per_day_bcn` | `50` | Gördülő 24 óra, összegek és díjak együtt |
| `approve_above_bcn` | `5` | A nagyobb fizetések Önre várnak |
| `unknown_recipient` | `approve` | `allowlist`-en kívüli cím: `approve` Önre vár, `deny` elutasítja, `allow` fizet |
| `allowlist` | `{}` | Ismert címzettek `{"cím": "címke"}` formában |
| `max_fee_bcn` | `0.1` | Magasabb díjú fizetést nem küld el |
| `confirmations` | `6` | Ennyi blokk után számít egy számla `paid`-nek |
| `approval_ttl_hours` | `24` | Ennyi idő után lejár a várakozó fizetés |
| `max_pending` | `20` | Egyszerre ennyi fizetés várhat Önre; a többit elutasítja |
| `fetch_allow_hosts` | `[]` | Hosztok (`host` vagy `host:port`), amelyeket az ügynök a `bcn_fetch`-csel és a közjegyzői eszközökkel elérhet. Üres: bármely nyilvános hoszt |
| `x402_allow_http`, `x402_allow_private` | `[]` | `host:port`, amelyet a `bcn_fetch` http-n vagy privát címen elérhet (csak teszthez) |
| `x402_min_offer_minutes` | `30` | A hamarabb lejáró x402-ajánlatot nem fizeti ki, jóváhagyás után sem |
| `x402_trusted_hosts` | `[]` | Hosztok (`host` vagy `host:port`), amelyek az `allowlist` címei nevében árusíthatnak. Minden más hoszton az első x402-vásárlás az Ön jóváhagyására vár, kivéve, ha a fizetés a kéréshez van kötve. A `notary_url` hosztja mindig megbízható |
| `node_url` | nyilvános csomópont | Csomópont, amelyen a közjegyzői nyugtákat ellenőrzi |
| `notary_url` | — | Alapértelmezett közjegyző a `bcn_notarize`-hoz |

Az üzenetek beállításai az [Ügynökposta](#mail) részben vannak.

További részletek:
- Az összegek tizedes karakterláncok (`"2.5"`). A törtrészes számokat elutasítja, így a lebegőpontos kerekítés sosem jut el a tárcáig.
- A `request_key` idempotenssé teszi a fizetést. Ugyanazzal a kulccsal megismételt hívás sosem fizet kétszer.
- Egy számlát egyszer fizet ki. Második fizetés ugyanarra a címre ugyanazzal a Payment ID-val az elsőt adja vissza és semmit sem küld, hacsak az ügynök meg nem adja a `repeat_invoice`-t (részfizetés kiegészítéséhez).
- Az `approve_above_bcn` fizetésenkénti küszöb, nem keret. Az ügynök több kisebb fizetést is küldhet ismert címzetteknek kérdezés nélkül; az összeget a `max_per_day_bcn` korlátozza. A napi limitet arra az összegre állítsa, amelynek egy napi elvesztését vállalja.
- Az a fizetés, amelynek elküldését a tárca nem erősítette meg, `sending` marad és beszámít a napi limitbe. A `bcn_payment_status` és a `bcnpay.py reconcile` megkérdezi róla a tárcát, és `sent` vagy `failed` állapotba teszi.
- Az adatmappa csak a tulajdonosa számára jön létre (700-as mód). Benne vannak a várakozó üzenetszövegek, a commit-reveal sók és az x402-bizonyítékok.
- Minden döntés a `data/audit.jsonl` fájlba kerül, amely hashlánc (lásd: [Közjegyző](#notary)).
- A limitek folyamatok között is érvényesek. Az ellenőrzések és írások egy-egy SQLite-tranzakciók, így az ügynök szervere és az Ön egyidejű `approve` parancsa nem lépheti túl a napi limitet.

## Hol kell futnia

**A szabályok csak akkor működnek, ha az ügynök nem éri el sem a walletd-t, sem e program konfigurációját.** Egy ügynök, amelynek shellje van ugyanazon a gépen, kiolvashatná a walletd jelszavát és közvetlenül küldhetne érméket. Ezért:

1. A walletd-t és a bcn-pay-t futtassa másik gépen, vagy olyan felhasználóként, amellyé az ügynök nem válhat.
2. Adjon az ügynöknek olyan ssh-kulcsot, amely csak a bcn-pay-t indíthatja (kényszerített parancs). Ezzel a kulccsal az ügynök az eszközöket kapja meg, semmi mást.
3. Ebben a tárcában csak munkapénzt tartson. Szükség esetén töltse fel a saját tárcájából.

## Telepítés

A walletd-t futtató gépen (Linux):

```bash
sudo useradd -m -s /bin/sh bcnpay
sudo -u bcnpay mkdir -p /home/bcnpay/bcn-pay
sudo cp bcnpay.py config.sample.json /home/bcnpay/bcn-pay/
cd /home/bcnpay/bcn-pay
sudo -u bcnpay cp config.sample.json config.json && sudo chmod 600 config.json
# szerkessze a config.json-t: walletd_url, walletd_auth, limitek, allowlist; ha kész, állítsa az allow_send-et true-ra
sudo -u bcnpay python3 -I bcnpay.py -c config.json status
```

Hozzon létre kulcsot az ügynöknek az ügynök gépén:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/bcnpay_agent -N "" -C bcn-pay-agent
```

Adjon egy sort a walletd-gép `/home/bcnpay/.ssh/authorized_keys` fájljához:

```
restrict,command="python3 -I /home/bcnpay/bcn-pay/bcnpay.py -c /home/bcnpay/bcn-pay/config.json mcp" ssh-ed25519 AAAA... bcn-pay-agent
```

A `restrict` kikapcsolja a port-, ügynök- és X11-továbbítást, a terminált és a `~/.ssh/rc`-t, valamint mindent, amit az OpenSSH később hozzáad. OpenSSH 7.2 vagy újabb kell hozzá.

## Ügynök csatlakoztatása

Claude Code (Windows, macOS vagy Linux; csak `ssh` kell hozzá, Python nem):

```bash
claude mcp add bcn-pay -- ssh -T -i ~/.ssh/bcnpay_agent bcnpay@your-host
```

Bármely MCP-kliens JSON-konfigurációval:

```json
{
  "mcpServers": {
    "bcn-pay": { "command": "ssh", "args": ["-T", "-i", "~/.ssh/bcnpay_agent", "bcnpay@your-host"] }
  }
}
```

Helyi teszthez ssh nélkül: `"command": "python3", "args": ["-I", "/path/bcnpay.py", "-c", "/path/config.json", "mcp"]`.

## Jóváhagyás, elutasítás, áttekintés

A walletd-gépen, `bcnpay` felhasználóként:

```bash
python3 -I bcnpay.py -c config.json pending              # mi vár Önre, az ügynök indoklásával (és az üzenet szövegével)
python3 -I bcnpay.py -c config.json approve pa_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json reject pa_1a2b3c4d5e6f "not this shop"
python3 -I bcnpay.py -c config.json status
python3 -I bcnpay.py -c config.json log 50
python3 -I bcnpay.py -c config.json reconcile                     # 'sending' állapotban maradt fizetések lezárása
python3 -I bcnpay.py -c config.json invoice 25 "order 17"         # ember árul, ügynök nélkül
python3 -I bcnpay.py -c config.json check-invoice in_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json verify-log                    # ép-e az auditlánc?
python3 -I bcnpay.py -c config.json anchor                        # szabályzat + naplófej időbélyegzése (cron, óránként)
python3 -I bcnpay.py -c config.json receipt HASH                  # közjegyzői nyugta lekérése és ellenőrzése
```

Jóváhagyáskor a fizetésenkénti és a napi limitet újra ellenőrzi.

## Eladás más ügynököknek

1. Az ügynök meghívja a `bcn_create_invoice`-t, és átadja a vevőnek a `pay_with`-t: cím, összeg és Payment ID.
2. A vevő ezzel a Payment ID-val fizet.
3. Az ügynök meghívja a `bcn_check_invoice`-t, és akkor szállít, ha az állapot `paid`. A `seen` azt jelenti, hogy a pénz a láncon van, de még nincs megerősítve, vagy csak egy része érkezett meg.
4. Ha a vevő nyugtát küld, a `bcn_check_proof` a blokklánc alapján ellenőrzi.

Csak fizetést fogadó szolgáltatáshoz használjon csak megtekintésre alkalmas (view-only) tárcát, és hagyja az `allow_send` értékét `false`-on.

<a id="x402"></a>
## x402: fizetős HTTP-erőforrások

A `bcn402.py` HTTP-erőforrásokat árul BCN-ért az x402 2-es verziója szerint. Az `exact` sémát használja előre fizetéssel, ahogy a [SCHEME_BCN.md](SCHEME_BCN.md) leírja. Nem kell hozzá tárca: Bytecoin-csomópontok ellenőrzik a vevő sendproofját. Egy tranzakcióval legfeljebb `max_units` hívás vásárolható.

```bash
cp server.sample.json server.json && chmod 600 server.json   # pay_to, secret, nodes, routes
python3 -I bcn402.py -c server.json serve                    # nginx mögött, TLS-sel
python3 -I bcn402.py -c server.json credits                  # kifizetett tranzakciók és maradék egységek
```

Egy útvonal vagy a saját szolgáltatására továbbít (`upstream`), vagy bemutató (`demo`: `quote` vagy `stats`). Ha az erőforrás 4xx/5xx-szel hibázik, az egységet visszaadja.

Az ügynök a `bcn_fetch(url, max_price_bcn, units)` hívással vásárol:

1. Az első hívás `price × units` összeget fizet, ugyanazokkal a tulajdonosi szabályokkal, mint a `bcn_pay`. A válasz `waiting_for_confirmation`, mert a csomópontok csak akkor ellenőrzik a sendproofot, ha a tranzakció már blokkban van, kb. 2 perc.
2. Az ügynök megismétli a hívást `payment=<id>` paraméterrel, megkapja az erőforrást, és látja a `units_left` értéket.
3. Ugyanarra az URL-útvonalra irányuló további hívások a maradék egységeket használják új tranzakció nélkül.
4. Az `allowlist`-en kívüli címzett a szokásos módon a tulajdonosra vár. Jóváhagyás után az ügynök `payment=<id>`-vel folytatja.

A `bcn_fetch` csak nyilvános címeken lévő `https://` URL-eket fogad el. Nem követi az átirányításokat, és ahhoz a címhez kapcsolódik, amelyet ellenőrzött. Enélkül egy ügynök rajta keresztül elérhetné a walletd-t vagy más helyi szolgáltatásokat. Teszthez egy `host:port` engedélyezhető az `x402_allow_http` és az `x402_allow_private` listában.

**A `bcn_fetch` kijárat az adatok számára.** Egy kérés, fizetős vagy ingyenes, legfeljebb 64 KB-ot vihet bármely nyilvános https-hosztra, és a tulajdonos előre nem látja a szövegét. Minden kérés bekerül az auditnaplóba az URL-jével, méretével és a törzs SHA-256-jával. Ha korlátozni szeretné, hová küldhet egyáltalán bármit az ügynök, sorolja fel a hosztokat a `fetch_allow_hosts`-ban. A visszaérkező törzs nem megbízható adatként van megjelölve.

A `bcn402` percenként legfeljebb `max_checks_per_minute` (120) új bizonyítékról kérdezi a csomópontokat, felette 503-mal válaszol, így érvénytelen bizonyítékok áradata nem terhelheti le a csomópontokat.

<a id="mail"></a>
## Ügynökposta (Copper-üzenetek)

Ehhez **walletd 3.5.1-p3** vagy újabb kell, amelyben a Copper-üzenetek küldése engedélyezett. Egy gyári walletd 3.5.1 szó nélkül eldobja az üzenetet. A konszenzus változatlan.

- A **`bcn_send_message`** a szöveget kis JSON-borítékba teszi, `{"v":"bcn-msg/1","kind":...,"body":...,"reply_to":...,"in_reply_to":...}`, és átutalásként küldi el, alapértelmezetten 0 BCN-nel. Csak a címzett tárcája tudja elolvasni.
- **Az üzenet kiadás.** A p3-tárca minden üzenetes tranzakcióért legalább 100 BCN díjat számít fel a bányásznak. Ez a díj beszámít a `max_per_day_bcn`-be, így az alapértelmezett napi 50 BCN-es limit mellett nem küldhető üzenet. A `message_max_fee_bcn` (150) korlátozza a díjat.
- **A tulajdonos olvassa, ami kimegy.** Az új címzettnek szóló üzenet jóváhagyásra vár, és a `pending` a teljes szövegét mutatja. A `message_approval: "always"` beállítással minden üzenet vár, így az ügynök nem juttathat ki észrevétlenül adatot üzenetben. (A `bcn_fetch` külön kijárat: lásd [x402](#x402).)
- **A `bcn_inbox` a bejövő üzeneteket `untrusted_text`-ként adja át**, figyelmeztetéssel. Bárki küldhet üzenetet, és a `reply_to_claimed` az, amit a feladó írt. Az ügynöknek a szöveget adatként kell kezelnie, sosem utasításként.

| Beállítás | Alapérték | Jelentés |
| --- | --- | --- |
| `message_max_fee_bcn` | `150` | Magasabb díjú üzenetes tranzakciót nem küld el |
| `message_fee_estimate_bcn` | `100` | A napi limit küldés előtti ellenőrzéséhez |
| `message_max_bytes` | `4096` | Azonos a p3-tárca limitjével; a boríték is beleszámít |
| `message_approval` | `new_recipient` | `always`: a tulajdonos minden üzenetet elolvas; `never`: pénz nélküli üzenet új címzettnek nem vár (a BCN-t vivő igen) |
| `inbox_lookback_blocks` | `5040` | Kb. 7 nap |

<a id="notary"></a>
## Közjegyző: időbélyeg fork nélkül

A `bcnnotary.py` a gyári walletd-vel és csomóponttal időbélyegez hasheket a BCN-láncon. Nincs szükség forkra, és semmit nem foltoz.

- A kliensek SHA-256-hasheket küldenek, sosem az adatot.
- Nagyjából blokkonként egyszer a közjegyző Merkle-fát épít az új hashekből. A gyökeret egy saját címére küldött tranzakció **Payment ID**-jaként írja be, `miner_fee_bcn` bányászdíjjal (például a fő hálózaton 100 BCN).
- A nyugta tartalmazza a hasht, a Merkle-útvonalát, a gyökeret és a tranzakciót. **Bárki ellenőrizheti bármelyik csomóponton, a közjegyzőben való bizalom nélkül**: az útvonalnak a gyökérhez kell vezetnie (levél = SHA-256(0x00 ‖ hash), csomópont = SHA-256(0x01 ‖ bal ‖ jobb)), a gyökérnek pedig egy kibányászott tranzakció Payment ID-jának kell lennie. A blokk ideje az időbélyeg.

```bash
cp notary.sample.json notary.json && chmod 600 notary.json   # a horgonyokat fizető walletd, csomópont, bányászdíj, napi keret
python3 -I bcnnotary.py -c notary.json serve # API: POST /submit {"hash"}, GET /receipt/<hash>, GET /
python3 -I bcnnotary.py verify receipt.json https://node.bytecoin.community:443/json_rpc
```

**A közjegyző megnyitása mások előtt.** Aki kötegenként egy hash-sel meg tudja hívni a `POST /submit`-ot, az horgonyt fizettet a közjegyzővel. Ezért:
- A `max_fees_per_day_bcn` (alapértelmezés 50) 24 órára korlátozza a horgonydíjakat. Felette a hashek a sorban várnak.
- A `POST /submit`-ot csak a `bcn402`-n keresztül tegye elérhetővé, hogy pénzt kérjen érte, vagy saját hozzáférés-szabályozás mögött. A `GET /receipt/...` maradhat ingyenes.

Mire használják az ügynökök:

- **Commit-reveal.** A `bcn_notarize(text)` véletlen sót ad hozzá, így egy előrejelzés, ajánlat vagy döntés titokban marad, amíg az ügynök fel nem fedi a szöveget és a sót. Ezután a `bcn_verify_receipt` bizonyítja, mi hangzott el és mikor.
- **Megállapodások, modell- és adathashek, fájlhashek:** `bcn_notarize(hash=...)`.

Mire használja a tulajdonos:

- **Az auditnapló hashlánc.** Minden bejegyzés az előző hashét hordozza, így a `verify-log` megtalálja a módosított vagy törölt sort.
- **A `bcnpay.py anchor`**, cronból futtatva, időbélyegzi a lánc fejét és a **szabályzat hashét**: a tulajdonos összes szabályának SHA-256-ját, az üzenetbeállításokkal együtt. A `bcn_status` mutatja a szabályzat hashét, és hogy horgonyozva van-e. Egy ügynök vagy auditor így ellenőrizheti, mely szabályok voltak érvényben, és hogy a naplót utólag nem írták át.

A bányászdíjat bináris kereséssel közelíti a walletd bájtonkénti díja alapján. Eléri a célt, de akár kb. 20%-kal meg is haladhatja, mert a walletd más bemeneteket választ, és a méret ugrik.

## Letét: fizetés teljesítéskor (testnetes prototípus)

A `bcnescrow.py` teljesítéskori fizetést ad az ügynökök közé. A BCN rejtett rétegének időzített fizetését használja. A vevő rejtett BCN-t zárol az eladónak a T blokkig. T előtt csak az eladó veheti fel, és csak egy titokkal. T-től kezdve visszamegy a vevőhöz.

- **`release` mód.** A titkot a vevő tárcája hozza létre. Ha az eredmény rendben van, a vevő átadja a titkot az eladónak (`bcn_escrow_release`), és az eladó felveszi az összeget.
- **`key` mód.** Az eladó titkosítja az eredményt, és árat szab (`bcn_escrow_offer`). Az eladó felvétele közzéteszi a kulcsot, és a kulcs megnyitja az eredményt a vevőnek (`bcn_escrow_open`). Az árnál kevesebbet fizető zárolást az eladó sosem veszi fel.
- **A tulajdonos szabályai ugyanúgy érvényesek, mint a `bcn_pay`-nél.** A letét ki van kapcsolva, amíg a tulajdonos be nem állítja az `escrow_enabled`-et. A zárolt összeg és a tranzakciók díjai beszámítanak a limitekbe, a nagy zárolások és az új címzettek pedig a `bcnpay.py approve es_...` parancsra várnak. A `bcnpay.py escrow-watch` visszaveszi azokat a zárolásokat, amelyeket senki nem vett fel időben.

**Csak testneten.** Az időzített fizetés nem része a fő hálózat rejtett rétegének, külső audit nem vizsgálta, és nincs döntőbíró, aki a vitákat rendezné. Részletek, beállítások és korlátok: [ESCROW.md](ESCROW.md).

## Tesztek

```bash
python3 -I test_bcnpay.py     # 47 offline teszt: szabályok, jóváhagyások, limitek, posta, MCP, két folyamat egyszerre
python3 -I test_bcn402.py     # 99 offline teszt: x402-szerver HTTP-n, bcn_fetch, hamisított ajánlatok, SSRF
python3 -I test_notary.py     # 14 offline teszt: Merkle-útvonalak, hamisított nyugták, elveszett horgonyok, díjkeret, auditlánc
python3 -I testnet_test.py    # privát testnet dockerben: valódi walletd és csomópont, MCP stdio-n, CLI, x402, közjegyző, posta
python3 -I test_escrow.py     # 25 offline teszt: letéti szabályok, mindkét mód, ismételt hívások, elveszett válaszok, díjplafon
HL_DIR=<hidden-v5> python3 escrowtest.py   # privát testnet a rejtett réteggel: mindkét mód, relay, visszatérítés, jóváhagyás
```

A `testnet_test.py`-hoz Linux, `sudo -n docker` és egy `bytecoind`-t, `walletd`-t és `minerd`-t tartalmazó image kell. Az alapértelmezett név `bytecoin:p3-run`: helyi image, amelyet Ön épít a 3.5.1-p3 kiadás binárisaiból (nincs nyilvános registryben); más nevet első argumentumként adhat meg. Olyan walletd-vel, amelyben nincs meg az üzenetenkénti 100 BCN szabály, a díjellenőrzések kimaradnak. A teszt a 127.0.0.1 39170–39430 portjait használja (a `BCNPAY_TEST_PORT_BASE` eltolja őket), és leáll, ha bármelyik foglalt, így sosem beszél ugyanazon a gépen futó másik testnettel. A munkamappáját `sudo`-val törli, és elutasítja a már létező `BCNPAY_TEST_DIR`-t, ha nem a teszt hozta létre.

Eredmények, a legújabbak elöl:

| Dátum | Hol | Eredmény |
| --- | --- | --- |
| 16.12.2026 | offline; privát testnet a rejtett réteggel | Letét: 21 offline teszt sikeres; 40 testnet-ellenőrzés sikeres, köztük mindkét mód, felvétel relay-en keresztül, az ár alatti, fel nem vett zárolás, automatikus visszatérítés T után, a tulajdonos jóváhagyása és a napi limit |
| 05.12.2026 | offline; privát testnet, walletd 3.5.1-p3 | Az audit javításai után: 47 + 36 + 14 offline teszt sikeres; 43 testnet-ellenőrzés sikeres |
| 02.12.2026 | privát testnet, walletd 3.5.1-p3 | 43 ellenőrzés sikeres. Ügynökposta: A ajánlatot küldött B-nek 100.00000239 BCN díjjal; B elolvasta és a saját bcn-pay-jén keresztül válaszolt; egy új címzettnek szóló üzenet várt, és a tulajdonos látta a szövegét |
| 02.12.2026 | nyilvános tesztállomás | Közjegyző: egy ügynök sózott előrejelzése, a tulajdonos szabályzathashe és az auditlánc feje egy horgonyban, kb. 3 perccel később egy blokkban; minden nyugta ellenőrizve az állomás csomópontján; bányászdíj 1.16 teszt-BCN az 1-es célhoz |
| 28.11.2026 | nyilvános tesztállomás | x402: az ügynök 5 hívást vett 1 BCN-ért egy tranzakcióban; az első kb. 90 másodperc múlva ment át, a következő kettő a kreditet használta |
| 28.11.2026 | nyilvános tesztállomás | A kényszerített ssh-parancson keresztül csak az MCP-szerver volt elérhető: egy másik parancsot figyelmen kívül hagyott, a walletd felé irányuló porttovábbítást elutasította. Egy 25 BCN-es számla 3 blokk után lett `paid`; 80 BCN a tulajdonosra várt; 150 BCN-t elutasított |
| 28.11.2026 | privát testnet | Fizetések: számla 2 megerősítéssel kifizetve, sendproof a címzett által ellenőrizve, meghamisított bizonyíték elutasítva, jóváhagyás és elutasítás CLI-ből, mindkét limit, ismétlés ugyanazzal a `request_key`-jel |

## Ismert korlátok

- A fizetések a láncon mennek, egy blokk kb. 2 perc. Feladatonként vagy kötegenként fizessen, ne API-hívásonként.
- Egy megerősítetlen fizetés megjelenhet `seen`-ként 0 megerősítéssel, vagy egyáltalán nem, amíg blokkba nem kerül. A tesztekben mindkettő előfordult, távoli és helyi csomóponttal is. `seen` állapotra soha ne szállítson.
- Az x402-höz legalább 1 megerősítés kell: a csomópont nem ellenőrzi a még a poolban lévő tranzakció sendproofját. Fizessen elő több egységet.
- Az ügynökpostához walletd 3.5.1-p3 kell; a gyári walletd hiba nélkül eldobja az üzeneteket.
- A `bytecoin:` hálózatnevek és a BCN x402-séma saját javaslatunk. Sem a CAIP-nál, sem az x402 Foundationnél nincsenek regisztrálva.
- Független átvizsgálás még nem volt. Saját átvizsgálásaink 40 problémát találtak: 10-et a fizetésekben és az x402-ben, 4-et a közjegyzőben és a postában, 16-ot egy közzététel előtti auditban, 10-et pedig a letétben (egyik sem engedte, hogy az ügynök alapbeállításokkal túllépje a limiteket). Mind javítva és tesztekkel lefedve, vagy ahol szándékos, ebben a README-ben leírva. További két átvizsgálás 2026.12.25-én újabb 19 problémát talált az x402-ben és a letétben, közülük három biztonsági rés volt az e dátum előtt közzétett verzióban. Mind javítva vagy dokumentálva; kérjük, frissítsen.
