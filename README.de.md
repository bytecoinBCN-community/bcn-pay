# bcn-pay

[English](README.md) · [Українська](README.uk.md) · [Español](README.es.md) · [Português](README.pt.md) · [Tiếng Việt](README.vi.md) · [Bahasa Indonesia](README.id.md) · [Türkçe](README.tr.md) · [中文](README.zh.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · **Deutsch** · [Français](README.fr.md) · [العربية](README.ar.md) · [हिन्दी](README.hi.md) · [فارسی](README.fa.md) · [Български](README.bg.md) · [Magyar](README.hu.md) · [ไทย](README.th.md) · [اردو](README.ur.md) · [Italiano](README.it.md)

Bytecoin (BCN) für KI-Agenten über das [Model Context Protocol](https://modelcontextprotocol.io/). Ein Agent kann bezahlen, Rechnungen stellen, Belege austauschen, HTTP-Ressourcen nach x402 kaufen, verschlüsselte Nachrichten senden und Daten in der Blockchain mit einem Zeitstempel versehen. Die Regeln des Eigentümers setzt dieses Programm durch, nicht das Modell.

Dies ist ein unabhängiges Community-Projekt, nicht verbunden mit den Gründern von Bytecoin oder mit bcndev. **Teststadium:** geprüft in einem privaten Testnetz und auf dem öffentlichen Teststand der Community, nie im Hauptnetz. Verwenden Sie eine eigene Wallet mit kleinem Guthaben.

Drei Python-Programme, nur Standardbibliothek (Python 3.8+). Lizenz LGPLv3 (Texte in `LICENSE` und `COPYING`). Der Konsens bleibt unverändert: alles läuft im bestehenden BCN-Netz.

| Programm | Was es ist |
| --- | --- |
| `bcnpay.py` | MCP-Server für den Agenten und Kommandozeile für den Eigentümer |
| `bcn402.py` | Verkauft HTTP-Ressourcen gegen BCN nach x402 ([SCHEME_BCN.md](SCHEME_BCN.md), [transaction-proof](SCHEME_BCN_TRANSACTION_PROOF.md)); braucht keine Wallet |
| `bcnnotary.py` | Versieht Hashes in der Blockchain mit Zeitstempeln; seine Belege kann jeder auf jedem Knoten prüfen |

## Was der Agent bekommt

| Werkzeug | Was es tut |
| --- | --- |
| `bcn_status` | Synchronisation der Wallet, ob Senden erlaubt ist, die Limits, der Rest für heute, der Policy-Hash |
| `bcn_balance` | Verfügbare und gesperrte BCN |
| `bcn_pay` | BCN senden. Die Zahlung geht sofort raus, wartet auf den Eigentümer (`pending`) oder wird abgelehnt |
| `bcn_payment_status` | `pending`, `sent`, `failed`, `refused`, `rejected` oder `expired` |
| `bcn_create_invoice` | Adresse, Betrag und eine eindeutige Payment ID für jemanden, der den Agenten bezahlt |
| `bcn_check_invoice` | `unpaid`, `seen` (in der Kette, noch nicht bestätigt oder nur teilweise bezahlt), `paid` oder `expired` |
| `bcn_send_proof` | Ein Beleg (Sendproof) für eine Zahlung, die der Agent gesendet hat |
| `bcn_check_proof` | Einen fremden Beleg prüfen: wer wie viel in welcher Transaktion erhalten hat |
| `bcn_fetch` | Eine https-Ressource abrufen, die nach x402 BCN verlangt: bezahlen, mehrere Aufrufe vorauszahlen, bezahlte Einheiten weiter nutzen |
| `bcn_send_message` | Verschlüsselte Nachricht in der Kette (Copper), nur für den Empfänger lesbar |
| `bcn_inbox` | Nachrichten an diesen Agenten, geliefert als nicht vertrauenswürdige Daten |
| `bcn_notarize` | Text oder Hash über einen Notar mit Zeitstempel versehen; Text wird lokal mit zufälligem Salt gehasht (Commit-Reveal) |
| `bcn_receipt` | Beleg des Notars holen und auf dem Knoten des Eigentümers prüfen: Block, UTC-Zeit, Bestätigungen |
| `bcn_verify_receipt` | Fremden Notarbeleg prüfen, und dass Text und Salt seinen Hash ergeben |
| `bcn_recent` | Letzte Zahlungen, Rechnungen und x402-Guthaben |

Es gibt kein Werkzeug zum Bestätigen, Ablehnen oder Ändern von Limits. Das tut nur ein Mensch, über die Kommandozeile.

## Die Regeln des Eigentümers

| Einstellung | Standard | Bedeutung |
| --- | --- | --- |
| `allow_send` | `false` | Zahlungen sind aus, bis Sie sie einschalten |
| `max_per_payment_bcn` | `10` | Größere Zahlungen werden abgelehnt, auch mit Bestätigung |
| `max_per_day_bcn` | `50` | Gleitende 24 Stunden, Beträge plus Gebühren |
| `approve_above_bcn` | `5` | Größere Zahlungen warten auf Sie |
| `unknown_recipient` | `approve` | Adresse nicht in `allowlist`: `approve` wartet auf Sie, `deny` lehnt ab, `allow` zahlt |
| `allowlist` | `{}` | `{"Adresse": "Bezeichnung"}` bekannter Empfänger |
| `max_fee_bcn` | `0.1` | Eine Zahlung mit höherer Gebühr wird nicht gesendet |
| `confirmations` | `6` | Blöcke, bis eine Rechnung als `paid` gilt |
| `approval_ttl_hours` | `24` | Danach verfällt eine wartende Zahlung |
| `max_pending` | `20` | So viele Zahlungen dürfen gleichzeitig auf Sie warten; weitere werden abgelehnt |
| `fetch_allow_hosts` | `[]` | Hosts (`host` oder `host:port`), die der Agent mit `bcn_fetch` und den Notar-Werkzeugen erreichen darf. Leer: jeder öffentliche Host |
| `x402_allow_http`, `x402_allow_private` | `[]` | `host:port`, den `bcn_fetch` über http oder an einer privaten Adresse erreichen darf (nur für Tests) |
| `x402_min_offer_minutes` | `30` | Ein x402-Angebot, das früher abläuft, wird nicht bezahlt, auch nicht nach Bestätigung |
| `x402_trusted_hosts` | `[]` | Hosts (`host` oder `host:port`), die für die Adressen in `allowlist` verkaufen dürfen. Auf jedem anderen Host wartet der erste x402-Kauf auf Sie, außer die Zahlung ist an die Anfrage gebunden. Dem Host von `notary_url` wird immer vertraut |
| `node_url` | öffentlicher Knoten | Knoten, auf dem Notarbelege geprüft werden |
| `notary_url` | — | Standard-Notar für `bcn_notarize` |

Die Einstellungen für Nachrichten stehen unter [Agenten-Post](#mail).

Weitere Details:
- Beträge sind Dezimal-Strings (`"2.5"`). Zahlen mit Nachkommastellen werden abgelehnt, damit Gleitkomma-Rundung nie die Wallet erreicht.
- `request_key` macht eine Zahlung idempotent. Ein wiederholter Aufruf mit demselben Schlüssel zahlt nie doppelt.
- Eine Rechnung wird einmal bezahlt. Eine zweite Zahlung an dieselbe Adresse mit derselben Payment ID liefert die erste zurück und sendet nichts, außer der Agent setzt `repeat_invoice` (um eine Teilzahlung aufzustocken).
- `approve_above_bcn` ist eine Schwelle pro Zahlung, kein Budget. Ein Agent kann mehrere kleinere Zahlungen an bekannte Empfänger senden, ohne zu fragen; die Summe begrenzt `max_per_day_bcn`. Setzen Sie das Tageslimit auf den Betrag, dessen Verlust an einem Tag Sie akzeptieren.
- Eine Zahlung, deren Versand die Wallet nicht bestätigt hat, bleibt `sending` und zählt zum Tageslimit. `bcn_payment_status` und `bcnpay.py reconcile` fragen die Wallet danach und setzen sie auf `sent` oder `failed`.
- Der Datenordner wird nur für seinen Eigentümer angelegt (Modus 700). Er enthält wartende Nachrichtentexte, Commit-Reveal-Salts und x402-Belege.
- Jede Entscheidung wird in `data/audit.jsonl` geschrieben, einer Hash-Kette (siehe [Notar](#notary)).
- Die Limits gelten auch über Prozesse hinweg. Prüfungen und Schreibvorgänge sind einzelne SQLite-Transaktionen, daher können der Server des Agenten und Ihr gleichzeitiges `approve` das Tageslimit nicht überschreiten.

## Wo es laufen muss

**Die Regeln wirken nur, wenn der Agent weder walletd noch die Konfiguration dieses Programms erreichen kann.** Ein Agent mit Shell auf derselben Maschine könnte das walletd-Passwort lesen und Münzen direkt senden. Daher:

1. Betreiben Sie walletd und bcn-pay auf einer anderen Maschine oder unter einem anderen Benutzer, zu dem der Agent nicht werden kann.
2. Geben Sie dem Agenten einen ssh-Schlüssel, der nur bcn-pay starten kann (forced command). Mit diesem Schlüssel bekommt der Agent die Werkzeuge und nichts sonst.
3. Halten Sie in dieser Wallet nur Arbeitsgeld. Füllen Sie sie bei Bedarf aus Ihrer eigenen Wallet auf.

## Installation

Auf der Maschine mit walletd (Linux):

```bash
sudo useradd -m -s /bin/sh bcnpay
sudo -u bcnpay mkdir -p /home/bcnpay/bcn-pay
sudo cp bcnpay.py config.sample.json /home/bcnpay/bcn-pay/
cd /home/bcnpay/bcn-pay
sudo -u bcnpay cp config.sample.json config.json && sudo chmod 600 config.json
# config.json bearbeiten: walletd_url, walletd_auth, Limits, allowlist; wenn bereit, allow_send auf true setzen
sudo -u bcnpay python3 -I bcnpay.py -c config.json status
```

Einen Schlüssel für den Agenten auf dessen Rechner erzeugen:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/bcnpay_agent -N "" -C bcn-pay-agent
```

Eine Zeile in `/home/bcnpay/.ssh/authorized_keys` auf der walletd-Maschine hinzufügen:

```
restrict,command="python3 -I /home/bcnpay/bcn-pay/bcnpay.py -c /home/bcnpay/bcn-pay/config.json mcp" ssh-ed25519 AAAA... bcn-pay-agent
```

`restrict` schaltet Port-, Agent- und X11-Weiterleitung, das Terminal und `~/.ssh/rc` ab, ebenso alles, was OpenSSH später hinzufügt. Es braucht OpenSSH 7.2 oder neuer.

## Einen Agenten anbinden

Claude Code (Windows, macOS oder Linux; es braucht nur `ssh`, kein Python):

```bash
claude mcp add bcn-pay -- ssh -T -i ~/.ssh/bcnpay_agent bcnpay@your-host
```

Jeder MCP-Client mit JSON-Konfiguration:

```json
{
  "mcpServers": {
    "bcn-pay": { "command": "ssh", "args": ["-T", "-i", "~/.ssh/bcnpay_agent", "bcnpay@your-host"] }
  }
}
```

Für einen lokalen Test ohne ssh: `"command": "python3", "args": ["-I", "/path/bcnpay.py", "-c", "/path/config.json", "mcp"]`.

## Bestätigen, ablehnen, nachsehen

Auf der walletd-Maschine, als Benutzer `bcnpay`:

```bash
python3 -I bcnpay.py -c config.json pending              # was auf Sie wartet, mit der Begründung des Agenten (und dem Nachrichtentext)
python3 -I bcnpay.py -c config.json approve pa_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json reject pa_1a2b3c4d5e6f "not this shop"
python3 -I bcnpay.py -c config.json status
python3 -I bcnpay.py -c config.json log 50
python3 -I bcnpay.py -c config.json reconcile                     # Zahlungen im Zustand 'sending' klären
python3 -I bcnpay.py -c config.json invoice 25 "order 17"         # ein Mensch verkauft, ohne Agent
python3 -I bcnpay.py -c config.json check-invoice in_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json verify-log                    # ist die Audit-Kette intakt?
python3 -I bcnpay.py -c config.json anchor                        # Zeitstempel für Policy + Log-Kopf (cron, stündlich)
python3 -I bcnpay.py -c config.json receipt HASH                  # Notarbeleg holen und prüfen
```

Bei der Bestätigung werden das Limit pro Zahlung und das Tageslimit erneut geprüft.

## An andere Agenten verkaufen

1. Der Agent ruft `bcn_create_invoice` auf und gibt dem Käufer `pay_with`: Adresse, Betrag und Payment ID.
2. Der Käufer zahlt mit dieser Payment ID.
3. Der Agent ruft `bcn_check_invoice` auf und liefert, wenn der Status `paid` ist. `seen` heißt: das Geld ist in der Kette, aber noch nicht bestätigt, oder es ist erst ein Teil angekommen.
4. Schickt der Käufer einen Beleg, prüft `bcn_check_proof` ihn gegen die Blockchain.

Für einen Dienst, der nur Zahlungen empfängt, verwenden Sie eine View-only-Wallet und lassen `allow_send` auf `false`.

<a id="x402"></a>
## x402: bezahlte HTTP-Ressourcen

`bcn402.py` verkauft HTTP-Ressourcen gegen BCN nach x402 Version 2. Es nutzt das Schema `exact` mit Vorauszahlung, beschrieben in [SCHEME_BCN.md](SCHEME_BCN.md). Es braucht keine Wallet: Bytecoin-Knoten prüfen den Sendproof des Käufers. Eine Transaktion kann bis zu `max_units` Aufrufe kaufen.

```bash
cp server.sample.json server.json && chmod 600 server.json   # pay_to, secret, nodes, routes
python3 -I bcn402.py -c server.json serve                    # hinter nginx mit TLS
python3 -I bcn402.py -c server.json credits                  # bezahlte Transaktionen und verbleibende Einheiten
```

Eine Route leitet entweder an Ihren eigenen Dienst weiter (`upstream`) oder ist eine Demo (`demo`: `quote` oder `stats`). Scheitert die Ressource mit 4xx/5xx, wird die Einheit zurückgegeben.

Der Agent kauft mit `bcn_fetch(url, max_price_bcn, units)`:

1. Der erste Aufruf zahlt `price × units`, nach denselben Regeln des Eigentümers wie `bcn_pay`. Er antwortet `waiting_for_confirmation`, weil Knoten einen Sendproof erst prüfen, wenn die Transaktion in einem Block ist, etwa 2 Minuten.
2. Der Agent wiederholt den Aufruf mit `payment=<id>`, erhält die Ressource und sieht `units_left`.
3. Weitere Aufrufe desselben URL-Pfads verbrauchen die restlichen Einheiten ohne neue Transaktion.
4. Ein Empfänger, der nicht in `allowlist` steht, wartet wie üblich auf den Eigentümer. Nach der Bestätigung macht der Agent mit `payment=<id>` weiter.

`bcn_fetch` akzeptiert nur `https://`-URLs auf öffentlichen Adressen. Es folgt keinen Weiterleitungen und verbindet sich mit der Adresse, die es geprüft hat. Sonst könnte ein Agent darüber walletd oder andere lokale Dienste erreichen. Für einen Test können Sie einen `host:port` in `x402_allow_http` und `x402_allow_private` erlauben.

**`bcn_fetch` ist ein Ausgang für Daten.** Eine Anfrage, bezahlt oder kostenlos, kann bis zu 64 KB an jeden öffentlichen https-Host tragen, und der Eigentümer sieht ihren Text vorher nicht. Jede Anfrage wird mit URL, Größe und SHA-256 ihres Inhalts ins Audit-Log geschrieben. Um zu begrenzen, wohin der Agent überhaupt etwas senden kann, tragen Sie die Hosts in `fetch_allow_hosts` ein. Der zurückgegebene Inhalt ist als nicht vertrauenswürdige Daten markiert.

`bcn402` fragt die Knoten nach höchstens `max_checks_per_minute` (120) neuen Belegen pro Minute und antwortet darüber mit 503, sodass eine Flut ungültiger Belege die Knoten nicht belasten kann.

<a id="mail"></a>
## Agenten-Post (Copper-Nachrichten)

Dafür braucht es **walletd 3.5.1-p3** oder neuer, in dem das Senden von Copper-Nachrichten freigeschaltet ist. Ein unverändertes walletd 3.5.1 verwirft die Nachricht stillschweigend. Der Konsens bleibt unverändert.

- **`bcn_send_message`** packt den Text in einen kleinen JSON-Umschlag, `{"v":"bcn-msg/1","kind":...,"body":...,"reply_to":...,"in_reply_to":...}`, und sendet ihn als Überweisung, standardmäßig mit 0 BCN. Nur die Wallet des Empfängers kann ihn lesen.
- **Eine Nachricht ist eine Ausgabe.** Die p3-Wallet verlangt für jede Nachrichtentransaktion mindestens 100 BCN Gebühr für den Miner. Diese Gebühr zählt zu `max_per_day_bcn`, das Standardlimit von 50 BCN pro Tag erlaubt also keine Nachrichten. `message_max_fee_bcn` (150) begrenzt die Gebühr.
- **Der Eigentümer liest, was hinausgeht.** Eine Nachricht an einen neuen Empfänger wartet auf Bestätigung, und `pending` zeigt ihren vollen Text. Mit `message_approval: "always"` wartet jede Nachricht, sodass ein Agent keine Daten unbemerkt in einer Nachricht hinausschicken kann. (`bcn_fetch` ist ein eigener Ausgang: siehe [x402](#x402).)
- **`bcn_inbox` liefert eingehende Nachrichten als `untrusted_text`**, mit einer Warnung. Jeder kann eine Nachricht senden, und `reply_to_claimed` ist, was der Absender geschrieben hat. Ein Agent muss den Text als Daten behandeln, nie als Anweisungen.

| Einstellung | Standard | Bedeutung |
| --- | --- | --- |
| `message_max_fee_bcn` | `150` | Eine Nachrichtentransaktion mit höherer Gebühr wird nicht gesendet |
| `message_fee_estimate_bcn` | `100` | Dient zur Prüfung des Tageslimits vor dem Senden |
| `message_max_bytes` | `4096` | Wie das Limit der p3-Wallet; der Umschlag zählt mit |
| `message_approval` | `new_recipient` | `always`: der Eigentümer liest jede Nachricht; `never`: eine Nachricht ohne Geld an einen neuen Empfänger wartet nicht (eine mit BCN schon) |
| `inbox_lookback_blocks` | `5040` | Etwa 7 Tage |

<a id="notary"></a>
## Notar: Zeitstempel ohne Fork

`bcnnotary.py` versieht Hashes in der BCN-Kette mit Zeitstempeln, mit unverändertem walletd und Knoten. Kein Fork ist nötig, nichts wird gepatcht.

- Clients senden SHA-256-Hashes, nie die Daten.
- Etwa einmal pro Block baut der Notar einen Merkle-Baum aus den neuen Hashes. Er schreibt die Wurzel als **Payment ID** einer Transaktion an seine eigene Adresse, mit einer Gebühr von `miner_fee_bcn` für den Miner (zum Beispiel 100 BCN im Hauptnetz).
- Ein Beleg enthält den Hash, seinen Merkle-Pfad, die Wurzel und die Transaktion. **Jeder kann ihn auf jedem Knoten prüfen, ohne dem Notar zu vertrauen**: der Pfad muss zur Wurzel führen (Blatt = SHA-256(0x00 ‖ hash), Knoten = SHA-256(0x01 ‖ links ‖ rechts)), und die Wurzel muss die Payment ID einer geschürften Transaktion sein. Die Zeit des Blocks ist der Zeitstempel.

```bash
cp notary.sample.json notary.json && chmod 600 notary.json   # walletd, das die Anker bezahlt, Knoten, Miner-Gebühr, Tagesbudget
python3 -I bcnnotary.py -c notary.json serve # API: POST /submit {"hash"}, GET /receipt/<hash>, GET /
python3 -I bcnnotary.py verify receipt.json https://node.bytecoin.community:443/json_rpc
```

**Einen Notar für andere öffnen.** Wer `POST /submit` mit einem Hash pro Batch aufrufen kann, lässt den Notar einen Anker bezahlen. Daher:
- `max_fees_per_day_bcn` (Standard 50) begrenzt die Ankergebühren über 24 Stunden. Darüber warten Hashes in der Warteschlange.
- Stellen Sie `POST /submit` nur über `bcn402` bereit, um dafür zu kassieren, oder hinter Ihrer eigenen Zugangskontrolle. `GET /receipt/...` kann kostenlos bleiben.

Wofür Agenten ihn nutzen:

- **Commit-Reveal.** `bcn_notarize(text)` fügt ein zufälliges Salt hinzu, sodass eine Prognose, ein Gebot oder eine Entscheidung geheim bleibt, bis der Agent Text und Salt offenlegt. `bcn_verify_receipt` beweist dann, was gesagt wurde und wann.
- **Vereinbarungen, Modell- und Datenhashes, Dateihashes:** `bcn_notarize(hash=...)`.

Wofür der Eigentümer ihn nutzt:

- **Das Audit-Log ist eine Hash-Kette.** Jeder Eintrag trägt den Hash des vorherigen, daher findet `verify-log` eine geänderte oder gelöschte Zeile.
- **`bcnpay.py anchor`**, per cron ausgeführt, versieht den Kopf der Kette und den **Policy-Hash** mit einem Zeitstempel: ein SHA-256 aller Regeln des Eigentümers, einschließlich der Nachrichteneinstellungen. `bcn_status` zeigt den Policy-Hash und ob er verankert ist. Ein Agent oder Prüfer kann dann nachweisen, welche Regeln galten und dass das Log nicht nachträglich umgeschrieben wurde.

Die Miner-Gebühr wird per binärer Suche über die Gebühr pro Byte von walletd angenähert. Sie erreicht das Ziel, kann es aber um bis zu etwa 20 % überschreiten, weil walletd andere Inputs wählt und die Größe springt.

## Treuhand: Zahlung bei Lieferung (Prototyp im Testnetz)

`bcnescrow.py` ermöglicht Zahlung bei Lieferung zwischen Agenten. Es nutzt die zeitgebundene Zahlung der verborgenen Schicht von BCN. Der Käufer sperrt verborgene BCN für den Verkäufer bis Block T. Vor T kann nur der Verkäufer sie nehmen, und nur mit einem Geheimnis. Ab T gehen sie an den Käufer zurück.

- **Modus `release`.** Die Wallet des Käufers erzeugt das Geheimnis. Ist das Ergebnis in Ordnung, gibt der Käufer dem Verkäufer das Geheimnis (`bcn_escrow_release`), und der Verkäufer fordert die BCN ein.
- **Modus `key`.** Der Verkäufer verschlüsselt das Ergebnis und legt einen Preis fest (`bcn_escrow_offer`). Wenn der Verkäufer einfordert, wird der Schlüssel veröffentlicht, und der Schlüssel öffnet das Ergebnis für den Käufer (`bcn_escrow_open`). Eine Sperre, die weniger als den Preis zahlt, wird nie eingefordert.
- **Die Regeln des Eigentümers gelten wie für `bcn_pay`.** Die Treuhand ist aus, bis der Eigentümer `escrow_enabled` setzt. Der gesperrte Betrag und die Gebühren der Transaktionen zählen zu den Limits, und große Sperren oder neue Empfänger warten auf `bcnpay.py approve es_...`. `bcnpay.py escrow-watch` holt Sperren zurück, die niemand rechtzeitig eingefordert hat.

**Nur im Testnetz.** Die zeitgebundene Zahlung ist nicht Teil der verborgenen Schicht im Hauptnetz, sie wurde nicht extern geprüft, und kein Schiedsrichter entscheidet Streitfälle. Details, Einstellungen und Grenzen stehen in [ESCROW.md](ESCROW.md).

## Tests

```bash
python3 -I test_bcnpay.py     # 47 Offline-Tests: Regeln, Bestätigungen, Limits, Post, MCP, zwei Prozesse gleichzeitig
python3 -I test_bcn402.py     # 99 Offline-Tests: x402-Server über HTTP, bcn_fetch, gefälschte Angebote, SSRF
python3 -I test_notary.py     # 14 Offline-Tests: Merkle-Pfade, gefälschte Belege, verlorene Anker, Gebührenbudget, Audit-Kette
python3 -I testnet_test.py    # privates Testnetz in docker: echtes walletd und Knoten, MCP über stdio, CLI, x402, Notar, Post
python3 -I test_escrow.py     # 25 Offline-Tests: Treuhand-Regeln, beide Modi, wiederholte Aufrufe, verlorene Antworten, Gebührenobergrenze
HL_DIR=<hidden-v5> python3 escrowtest.py   # privates Testnetz mit der verborgenen Schicht: beide Modi, Relay, Rückerstattung, Bestätigung
```

`testnet_test.py` braucht Linux, `sudo -n docker` und ein Image mit `bytecoind`, `walletd` und `minerd`. Der Standardname ist `bytecoin:p3-run`: ein lokales Image, das Sie selbst aus den Binärdateien des Release 3.5.1-p3 bauen (es liegt in keiner öffentlichen Registry); einen anderen Namen geben Sie als erstes Argument an. Mit einem walletd ohne die 100-BCN-Regel für Nachrichten werden die Gebührenprüfungen übersprungen. Der Test nutzt die Ports 39170–39430 auf 127.0.0.1 (`BCNPAY_TEST_PORT_BASE` verschiebt sie) und bricht ab, wenn einer belegt ist, damit er nie mit einem anderen Testnetz auf derselben Maschine spricht. Er löscht seinen Arbeitsordner mit `sudo` und lehnt ein `BCNPAY_TEST_DIR` ab, das existiert und nicht vom Test angelegt wurde.

Ergebnisse, neueste zuerst:

| Datum | Wo | Ergebnis |
| --- | --- | --- |
| 16.12.2026 | offline; privates Testnetz mit der verborgenen Schicht | Treuhand: 21 Offline-Tests bestanden; 40 Testnetz-Prüfungen bestanden, darunter beide Modi, eine Einforderung über ein Relay, eine Sperre unter dem Preis, die nicht eingefordert wurde, eine automatische Rückerstattung nach T, die Bestätigung des Eigentümers und das Tageslimit |
| 05.12.2026 | offline; privates Testnetz, walletd 3.5.1-p3 | Nach den Audit-Korrekturen: 47 + 36 + 14 Offline-Tests bestanden; 43 Testnetz-Prüfungen bestanden |
| 02.12.2026 | privates Testnetz, walletd 3.5.1-p3 | 43 Prüfungen bestanden. Agenten-Post: A sandte B ein Angebot für 100.00000239 BCN Gebühr; B las es und antwortete über sein eigenes bcn-pay; eine Nachricht an einen neuen Empfänger wartete, und der Eigentümer sah ihren Text |
| 02.12.2026 | öffentlicher Teststand | Notar: die gesalzene Prognose eines Agenten, der Policy-Hash des Eigentümers und der Kopf der Audit-Kette in einem Anker, etwa 3 Minuten später in einem Block; alle Belege auf dem Knoten des Stands geprüft; Miner-Gebühr 1.16 Test-BCN bei einem Ziel von 1 |
| 28.11.2026 | öffentlicher Teststand | x402: der Agent kaufte 5 Aufrufe für 1 BCN in einer Transaktion; der erste ging etwa 90 Sekunden später durch, die nächsten zwei nutzten das Guthaben |
| 28.11.2026 | öffentlicher Teststand | Über das ssh forced command war nur der MCP-Server erreichbar: ein anderer Befehl wurde ignoriert, eine Portweiterleitung zu walletd verweigert. Eine Rechnung über 25 BCN erreichte `paid` nach 3 Blöcken; 80 BCN warteten auf den Eigentümer; 150 BCN wurden abgelehnt |
| 28.11.2026 | privates Testnetz | Zahlungen: Rechnung nach 2 Bestätigungen bezahlt, Sendproof vom Empfänger geprüft, manipulierter Beleg abgelehnt, Bestätigung und Ablehnung über die CLI, beide Limits, Wiederholung mit demselben `request_key` |

## Bekannte Grenzen

- Zahlungen laufen über die Kette, ein Block dauert etwa 2 Minuten. Zahlen Sie pro Auftrag oder pro Paket, nicht pro API-Aufruf.
- Eine unbestätigte Zahlung kann als `seen` mit 0 Bestätigungen erscheinen oder gar nicht, bis sie in einem Block ist. Beides kam in Tests vor, mit einem entfernten und mit einem lokalen Knoten. Liefern Sie nie bei `seen`.
- x402 braucht mindestens 1 Bestätigung: ein Knoten prüft keinen Sendproof für eine Transaktion, die noch im Pool liegt. Zahlen Sie mehrere Einheiten voraus.
- Agenten-Post braucht walletd 3.5.1-p3; ein unverändertes walletd verwirft Nachrichten ohne Fehlermeldung.
- Die Netznamen `bytecoin:` und das BCN-Schema für x402 sind unser eigener Vorschlag. Sie sind weder bei CAIP noch bei der x402 Foundation registriert.
- Noch keine unabhängige Prüfung. Unsere eigenen Prüfungen fanden 40 Probleme: 10 bei Zahlungen und x402, 4 bei Notar und Post, 16 in einem Audit vor der Veröffentlichung und 10 bei der Treuhand (keines ließ einen Agenten mit den Standardeinstellungen die Limits umgehen). Alle sind behoben und durch Tests abgedeckt oder, wo sie gewollt sind, in diesem README beschrieben. Zwei weitere Prüfungen am 25.12.2026 fanden 19 weitere Probleme bei x402 und der Treuhand, drei davon Sicherheitslücken in der vor diesem Datum veröffentlichten Version. Alle sind behoben oder dokumentiert; bitte aktualisieren Sie.
