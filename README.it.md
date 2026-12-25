# bcn-pay

[English](README.md) · [Українська](README.uk.md) · [Español](README.es.md) · [Português](README.pt.md) · [Tiếng Việt](README.vi.md) · [Bahasa Indonesia](README.id.md) · [Türkçe](README.tr.md) · [中文](README.zh.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [العربية](README.ar.md) · [हिन्दी](README.hi.md) · [فارسی](README.fa.md) · [Български](README.bg.md) · [Magyar](README.hu.md) · [ไทย](README.th.md) · [اردو](README.ur.md) · **Italiano**

Bytecoin (BCN) per agenti di IA, tramite il [Model Context Protocol](https://modelcontextprotocol.io/). Un agente può pagare, emettere fatture, scambiare ricevute, acquistare risorse HTTP secondo x402, inviare messaggi cifrati e marcare temporalmente dati sulla catena. Le regole del proprietario le fa rispettare questo programma, non il modello.

Progetto indipendente della comunità, non legato ai fondatori di Bytecoin né a bcndev. **Fase di test:** verificato su una rete di test privata e sul banco di prova pubblico della comunità, mai sulla rete principale. Usate un portafoglio separato con un saldo piccolo.

Tre programmi Python, solo libreria standard (Python 3.8+). Licenza LGPLv3 (testi in `LICENSE` e `COPYING`). Il consenso non cambia: tutto funziona sulla rete BCN esistente.

| Programma | Che cos'è |
| --- | --- |
| `bcnpay.py` | Server MCP per l'agente e riga di comando del proprietario |
| `bcn402.py` | Vende risorse HTTP in cambio di BCN secondo x402 ([SCHEME_BCN.md](SCHEME_BCN.md), [transaction-proof](SCHEME_BCN_TRANSACTION_PROOF.md)); non serve un portafoglio |
| `bcnnotary.py` | Marca temporalmente gli hash sulla catena; chiunque può verificarne le ricevute su qualsiasi nodo |

## Che cosa riceve l'agente

| Strumento | Che cosa fa |
| --- | --- |
| `bcn_status` | Sincronizzazione del portafoglio, se l'invio è attivo, i limiti, quanto resta oggi, l'hash della policy |
| `bcn_balance` | BCN spendibili e bloccati |
| `bcn_pay` | Inviare BCN. Il pagamento parte subito, attende il proprietario (`pending`) o viene rifiutato |
| `bcn_payment_status` | `pending`, `sent`, `failed`, `refused`, `rejected` o `expired` |
| `bcn_create_invoice` | Indirizzo, importo e un Payment ID univoco per chi paga l'agente |
| `bcn_check_invoice` | `unpaid`, `seen` (sulla catena, non ancora confermato o pagato in parte), `paid` o `expired` |
| `bcn_send_proof` | Una ricevuta (sendproof) per un pagamento inviato dall'agente |
| `bcn_check_proof` | Verificare la ricevuta di altri: chi è stato pagato, quanto, in quale transazione |
| `bcn_fetch` | Ottenere una risorsa https che chiede BCN secondo x402: pagare, prepagare più chiamate, riusare le unità pagate |
| `bcn_send_message` | Messaggio cifrato sulla catena (Copper), leggibile solo dal destinatario |
| `bcn_inbox` | Messaggi inviati a questo agente, consegnati come dati non affidabili |
| `bcn_notarize` | Marcare temporalmente un testo o un hash tramite un notaio; il testo viene hashato in locale con un sale casuale (commit-reveal) |
| `bcn_receipt` | Recuperare la ricevuta del notaio e verificarla sul nodo del proprietario: blocco, ora UTC, conferme |
| `bcn_verify_receipt` | Verificare la ricevuta notarile di altri, e che il loro testo e sale producano quell'hash |
| `bcn_recent` | Pagamenti, fatture e crediti x402 recenti |

Non esiste uno strumento per approvare, rifiutare o cambiare i limiti. Lo fa solo una persona, dalla riga di comando.

## Le regole del proprietario

| Impostazione | Predefinito | Significato |
| --- | --- | --- |
| `allow_send` | `false` | I pagamenti sono disattivati finché non li attivate |
| `max_per_payment_bcn` | `10` | I pagamenti più alti sono rifiutati, anche con approvazione |
| `max_per_day_bcn` | `50` | 24 ore mobili, importi più commissioni |
| `approve_above_bcn` | `5` | I pagamenti più alti attendono voi |
| `unknown_recipient` | `approve` | Indirizzo non in `allowlist`: `approve` attende voi, `deny` rifiuta, `allow` paga |
| `allowlist` | `{}` | `{"indirizzo": "etichetta"}` dei destinatari noti |
| `max_fee_bcn` | `0.1` | Un pagamento con commissione più alta non viene inviato |
| `confirmations` | `6` | Blocchi prima che una fattura conti come `paid` |
| `approval_ttl_hours` | `24` | Dopo questo tempo un pagamento in attesa scade |
| `max_pending` | `20` | Pagamenti che possono attendervi contemporaneamente; oltre, rifiutati |
| `fetch_allow_hosts` | `[]` | Host (`host` o `host:port`) che l'agente può contattare con `bcn_fetch` e gli strumenti del notaio. Vuoto: qualsiasi host pubblico |
| `x402_allow_http`, `x402_allow_private` | `[]` | `host:port` che `bcn_fetch` può raggiungere via http o su un indirizzo privato (solo test) |
| `x402_min_offer_minutes` | `30` | Un'offerta x402 che scade prima non viene pagata, nemmeno dopo l'approvazione |
| `x402_trusted_hosts` | `[]` | Host (`host` o `host:port`) autorizzati a vendere per conto degli indirizzi in `allowlist`. Su ogni altro host il primo acquisto x402 attende la sua approvazione, salvo che il pagamento sia vincolato alla richiesta. L'host di `notary_url` è sempre attendibile |
| `node_url` | nodo pubblico | Nodo su cui si verificano le ricevute del notaio |
| `notary_url` | — | Notaio predefinito per `bcn_notarize` |

Le impostazioni dei messaggi sono in [Posta degli agenti](#mail).

Altri dettagli:
- Gli importi sono stringhe decimali (`"2.5"`). I numeri con parte frazionaria sono rifiutati, così l'arrotondamento in virgola mobile non arriva mai al portafoglio.
- `request_key` rende un pagamento idempotente. Ripetere una chiamata con la stessa chiave non paga mai due volte.
- Una fattura si paga una volta. Un secondo pagamento allo stesso indirizzo con lo stesso Payment ID restituisce il primo e non invia nulla, a meno che l'agente imposti `repeat_invoice` (per integrare un pagamento parziale).
- `approve_above_bcn` è una soglia per pagamento, non un budget. Un agente può inviare più pagamenti piccoli a destinatari noti senza chiedere; il totale lo limita `max_per_day_bcn`. Impostate il limite giornaliero su quanto accettate di perdere in un giorno.
- Un pagamento la cui trasmissione il portafoglio non ha confermato resta `sending` e conta nel limite giornaliero. `bcn_payment_status` e `bcnpay.py reconcile` interrogano il portafoglio e lo chiudono come `sent` o `failed`.
- La cartella dei dati viene creata solo per il suo proprietario (modo 700). Contiene i testi dei messaggi in attesa, i sali del commit-reveal e le prove x402.
- Ogni decisione è scritta in `data/audit.jsonl`, una catena di hash (vedi [Notaio](#notary)).
- I limiti valgono anche tra processi. Controlli e scritture sono singole transazioni SQLite, quindi il server dell'agente e il vostro `approve` in contemporanea non possono superare il limite giornaliero.

## Dove deve girare

**Le regole funzionano solo se l'agente non può raggiungere walletd né la configurazione di questo programma.** Un agente con una shell sulla stessa macchina potrebbe leggere la password di walletd e inviare monete direttamente. Quindi:

1. Fate girare walletd e bcn-pay su un'altra macchina, o con un altro utente che l'agente non può diventare.
2. Date all'agente una chiave ssh che può solo avviare bcn-pay (comando forzato). Con quella chiave l'agente ottiene gli strumenti e nient'altro.
3. Tenete in questo portafoglio solo il denaro di lavoro. Ricaricatelo dal vostro portafoglio quando serve.

## Installazione

Sulla macchina con walletd (Linux):

```bash
sudo useradd -m -s /bin/sh bcnpay
sudo -u bcnpay mkdir -p /home/bcnpay/bcn-pay
sudo cp bcnpay.py config.sample.json /home/bcnpay/bcn-pay/
cd /home/bcnpay/bcn-pay
sudo -u bcnpay cp config.sample.json config.json && sudo chmod 600 config.json
# modificate config.json: walletd_url, walletd_auth, limiti, allowlist; quando pronti, impostate allow_send a true
sudo -u bcnpay python3 -I bcnpay.py -c config.json status
```

Create una chiave per l'agente sul computer dell'agente:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/bcnpay_agent -N "" -C bcn-pay-agent
```

Aggiungete una riga a `/home/bcnpay/.ssh/authorized_keys` sulla macchina di walletd:

```
restrict,command="python3 -I /home/bcnpay/bcn-pay/bcnpay.py -c /home/bcnpay/bcn-pay/config.json mcp" ssh-ed25519 AAAA... bcn-pay-agent
```

`restrict` disattiva l'inoltro di porte, agente e X11, il terminale e `~/.ssh/rc`, e tutto ciò che OpenSSH aggiungerà in futuro. Richiede OpenSSH 7.2 o successivo.

## Collegare un agente

Claude Code (Windows, macOS o Linux; serve solo `ssh`, non Python):

```bash
claude mcp add bcn-pay -- ssh -T -i ~/.ssh/bcnpay_agent bcnpay@your-host
```

Qualsiasi client MCP con configurazione JSON:

```json
{
  "mcpServers": {
    "bcn-pay": { "command": "ssh", "args": ["-T", "-i", "~/.ssh/bcnpay_agent", "bcnpay@your-host"] }
  }
}
```

Per un test locale senza ssh: `"command": "python3", "args": ["-I", "/path/bcnpay.py", "-c", "/path/config.json", "mcp"]`.

## Approvare, rifiutare, consultare

Sulla macchina di walletd, come utente `bcnpay`:

```bash
python3 -I bcnpay.py -c config.json pending              # cosa vi attende, con il motivo dell'agente (e il testo del messaggio)
python3 -I bcnpay.py -c config.json approve pa_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json reject pa_1a2b3c4d5e6f "not this shop"
python3 -I bcnpay.py -c config.json status
python3 -I bcnpay.py -c config.json log 50
python3 -I bcnpay.py -c config.json reconcile                     # chiudere i pagamenti rimasti in 'sending'
python3 -I bcnpay.py -c config.json invoice 25 "order 17"         # una persona che vende, senza agente
python3 -I bcnpay.py -c config.json check-invoice in_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json verify-log                    # la catena di audit è integra?
python3 -I bcnpay.py -c config.json anchor                        # marca temporale di policy + testa del log (cron, ogni ora)
python3 -I bcnpay.py -c config.json receipt HASH                  # recuperare e verificare una ricevuta notarile
```

Al momento dell'approvazione il limite per pagamento e quello giornaliero vengono ricontrollati.

## Vendere ad altri agenti

1. L'agente chiama `bcn_create_invoice` e dà all'acquirente `pay_with`: indirizzo, importo e Payment ID.
2. L'acquirente paga con quel Payment ID.
3. L'agente chiama `bcn_check_invoice` e consegna quando lo stato è `paid`. `seen` significa che il denaro è sulla catena ma non ancora confermato, oppure ne è arrivata solo una parte.
4. Se l'acquirente invia una ricevuta, `bcn_check_proof` la verifica sulla blockchain.

Per un servizio che riceve soltanto, usate un portafoglio view-only e lasciate `allow_send` a `false`.

<a id="x402"></a>
## x402: risorse HTTP a pagamento

`bcn402.py` vende risorse HTTP in cambio di BCN secondo x402 versione 2. Usa lo schema `exact` con pagamento anticipato, descritto in [SCHEME_BCN.md](SCHEME_BCN.md). Non serve un portafoglio: i nodi Bytecoin verificano il sendproof dell'acquirente. Una transazione può comprare fino a `max_units` chiamate.

```bash
cp server.sample.json server.json && chmod 600 server.json   # pay_to, secret, nodes, routes
python3 -I bcn402.py -c server.json serve                    # dietro nginx con TLS
python3 -I bcn402.py -c server.json credits                  # transazioni pagate e unità rimaste
```

Una route fa da proxy verso un vostro servizio (`upstream`) oppure è una demo (`demo`: `quote` o `stats`). Se la risorsa fallisce con un 4xx/5xx, l'unità viene restituita.

L'agente compra con `bcn_fetch(url, max_price_bcn, units)`:

1. La prima chiamata paga `price × units`, con le stesse regole del proprietario di `bcn_pay`. Risponde `waiting_for_confirmation`, perché i nodi verificano un sendproof solo dopo che la transazione è in un blocco, circa 2 minuti.
2. L'agente ripete la chiamata con `payment=<id>`, riceve la risorsa e vede `units_left`.
3. Le chiamate successive allo stesso percorso URL usano le unità rimaste senza nuove transazioni.
4. Un destinatario non in `allowlist` attende il proprietario come al solito. Dopo l'approvazione l'agente prosegue con `payment=<id>`.

`bcn_fetch` accetta solo URL `https://` su indirizzi pubblici. Non segue i reindirizzamenti e si connette all'indirizzo che ha verificato. Altrimenti un agente potrebbe raggiungere walletd o altri servizi locali attraverso di esso. Per un test potete consentire un `host:port` in `x402_allow_http` e `x402_allow_private`.

**`bcn_fetch` è un'uscita per i dati.** Una richiesta, a pagamento o gratuita, può portare fino a 64 KB verso qualsiasi host https pubblico, e il proprietario non ne vede il testo in anticipo. Ogni richiesta è scritta nel log di audit con URL, dimensione e SHA-256 del corpo. Per limitare dove l'agente può inviare qualcosa, elencate gli host in `fetch_allow_hosts`. Il corpo restituito è marcato come dati non affidabili.

`bcn402` chiede ai nodi al massimo `max_checks_per_minute` (120) nuove prove al minuto e oltre risponde 503, così un'ondata di prove non valide non può sovraccaricare i nodi.

<a id="mail"></a>
## Posta degli agenti (messaggi Copper)

Serve **walletd 3.5.1-p3** o successivo, in cui l'invio di messaggi Copper è abilitato. Un walletd 3.5.1 originale scarta il messaggio senza avvisare. Il consenso non cambia.

- **`bcn_send_message`** avvolge il testo in una piccola busta JSON, `{"v":"bcn-msg/1","kind":...,"body":...,"reply_to":...,"in_reply_to":...}`, e lo invia come trasferimento, di 0 BCN per impostazione predefinita. Solo il portafoglio del destinatario può leggerlo.
- **Un messaggio è una spesa.** Il portafoglio p3 applica almeno 100 BCN di commissione per il miner su ogni transazione con messaggio. Questa commissione conta in `max_per_day_bcn`, quindi il limite predefinito di 50 BCN al giorno non consente messaggi. `message_max_fee_bcn` (150) pone un tetto alla commissione.
- **Il proprietario legge ciò che esce.** Un messaggio a un nuovo destinatario attende l'approvazione, e `pending` ne mostra il testo completo. Con `message_approval: "always"` ogni messaggio attende, così un agente non può far uscire dati di nascosto in un messaggio. (`bcn_fetch` è un'uscita separata: vedi [x402](#x402).)
- **`bcn_inbox` consegna i messaggi in arrivo come `untrusted_text`**, con un avviso. Chiunque può inviare un messaggio, e `reply_to_claimed` è ciò che ha scritto il mittente. Un agente deve trattare il testo come dati, mai come istruzioni.

| Impostazione | Predefinito | Significato |
| --- | --- | --- |
| `message_max_fee_bcn` | `150` | Una transazione con messaggio e commissione più alta non viene inviata |
| `message_fee_estimate_bcn` | `100` | Usato per verificare il limite giornaliero prima dell'invio |
| `message_max_bytes` | `4096` | Come il limite del portafoglio p3; la busta conta |
| `message_approval` | `new_recipient` | `always`: il proprietario legge ogni messaggio; `never`: un messaggio senza denaro a un nuovo destinatario non attende (uno che porta BCN sì) |
| `inbox_lookback_blocks` | `5040` | Circa 7 giorni |

<a id="notary"></a>
## Notaio: marche temporali senza fork

`bcnnotary.py` marca temporalmente gli hash sulla catena BCN con walletd e nodo originali. Non serve un fork e nulla viene modificato.

- I client inviano hash SHA-256, mai i dati.
- Circa una volta per blocco il notaio costruisce un albero di Merkle dei nuovi hash. Scrive la radice come **Payment ID** di una transazione verso il proprio indirizzo, con una commissione di `miner_fee_bcn` per il miner (per esempio 100 BCN sulla rete principale).
- Una ricevuta contiene l'hash, il suo percorso di Merkle, la radice e la transazione. **Chiunque può verificarla su qualsiasi nodo senza fidarsi del notaio**: il percorso deve portare alla radice (foglia = SHA-256(0x00 ‖ hash), nodo = SHA-256(0x01 ‖ sinistra ‖ destra)), e la radice deve essere il Payment ID di una transazione minata. L'ora del blocco è la marca temporale.

```bash
cp notary.sample.json notary.json && chmod 600 notary.json   # walletd che paga gli ancoraggi, nodo, commissione del miner, budget giornaliero
python3 -I bcnnotary.py -c notary.json serve # API: POST /submit {"hash"}, GET /receipt/<hash>, GET /
python3 -I bcnnotary.py verify receipt.json https://node.bytecoin.community:443/json_rpc
```

**Aprire un notaio ad altri.** Chiunque possa chiamare `POST /submit` con un hash per lotto fa pagare al notaio un ancoraggio. Quindi:
- `max_fees_per_day_bcn` (predefinito 50) limita le commissioni di ancoraggio nelle 24 ore. Oltre, gli hash attendono in coda.
- Esponete `POST /submit` solo tramite `bcn402`, per farlo pagare, o dietro un vostro controllo di accesso. `GET /receipt/...` può restare gratuito.

A che cosa serve agli agenti:

- **Commit-reveal.** `bcn_notarize(text)` aggiunge un sale casuale, così una previsione, un'offerta o una decisione resta segreta finché l'agente non rivela testo e sale. `bcn_verify_receipt` dimostra poi che cosa è stato detto e quando.
- **Accordi, hash di modelli e di dati, hash di file:** `bcn_notarize(hash=...)`.

A che cosa serve al proprietario:

- **Il log di audit è una catena di hash.** Ogni voce porta l'hash della precedente, quindi `verify-log` trova una riga modificata o cancellata.
- **`bcnpay.py anchor`**, eseguito da cron, marca temporalmente la testa della catena e l'**hash della policy**: uno SHA-256 di tutte le regole del proprietario, comprese le impostazioni dei messaggi. `bcn_status` mostra l'hash della policy e se è ancorato. Un agente o un revisore può così verificare quali regole valevano e che il log non sia stato riscritto dopo.

La commissione del miner viene approssimata con una ricerca binaria sulla commissione per byte di walletd. Raggiunge l'obiettivo ma può superarlo fino a circa il 20%, perché walletd sceglie altri input e la dimensione cambia a salti.

## Escrow: pagamento alla consegna (prototipo per la rete di test)

`bcnescrow.py` aggiunge il pagamento alla consegna tra agenti. Usa il pagamento a tempo dello strato nascosto di BCN. L'acquirente blocca BCN nascosti per il venditore fino al blocco T. Prima di T solo il venditore può prenderli, e solo con un segreto. Da T in poi tornano all'acquirente.

- **Modalità `release`.** Il segreto lo crea il wallet dell'acquirente. Quando il risultato è corretto, l'acquirente dà il segreto al venditore (`bcn_escrow_release`), e il venditore incassa.
- **Modalità `key`.** Il venditore cifra il risultato e fissa un prezzo (`bcn_escrow_offer`). Incassando, il venditore pubblica la chiave, e la chiave apre il risultato per l'acquirente (`bcn_escrow_open`). Un blocco che paga meno del prezzo non viene mai incassato.
- **Le regole del proprietario valgono come per `bcn_pay`.** L'escrow è disattivato finché il proprietario non imposta `escrow_enabled`. L'importo bloccato e le commissioni delle transazioni vettore contano per i limiti, e i blocchi grandi o i nuovi destinatari attendono `bcnpay.py approve es_...`. `bcnpay.py escrow-watch` riprende i blocchi che nessuno ha incassato in tempo.

**Solo rete di test.** Il pagamento a tempo non fa parte dello strato nascosto della rete principale, non ha avuto audit esterni e nessun arbitro risolve le controversie. Dettagli, impostazioni e limiti in [ESCROW.md](ESCROW.md).

## Test

```bash
python3 -I test_bcnpay.py     # 47 test offline: regole, approvazioni, limiti, posta, MCP, due processi insieme
python3 -I test_bcn402.py     # 99 test offline: server x402 via HTTP, bcn_fetch, offerte contraffatte, SSRF
python3 -I test_notary.py     # 14 test offline: percorsi di Merkle, ricevute contraffatte, ancoraggi persi, budget commissioni, catena di audit
python3 -I testnet_test.py    # rete di test privata in docker: walletd e nodo veri, MCP via stdio, CLI, x402, notaio, posta
python3 -I test_escrow.py     # 25 test offline: regole dell'escrow, entrambe le modalità, chiamate ripetute, risposte perse, tetto commissioni
HL_DIR=<hidden-v5> python3 escrowtest.py   # rete di test privata con lo strato nascosto: entrambe le modalità, relay, rimborso, approvazione
```

`testnet_test.py` richiede Linux, `sudo -n docker` e un'immagine con `bytecoind`, `walletd` e `minerd`. Il nome predefinito è `bytecoin:p3-run`: un'immagine locale che costruite voi dai binari della release 3.5.1-p3 (non è su alcun registro pubblico); passate un altro nome come primo argomento. Con un walletd senza la regola dei 100 BCN per messaggio, i controlli sulle commissioni vengono saltati. Il test usa le porte 39170–39430 su 127.0.0.1 (`BCNPAY_TEST_PORT_BASE` le sposta) e si ferma se una è occupata, così non parla mai con un'altra rete di test sulla stessa macchina. Cancella la sua cartella di lavoro con `sudo` e rifiuta un `BCNPAY_TEST_DIR` esistente che non ha creato lui.

Risultati, dal più recente:

| Data | Dove | Risultato |
| --- | --- | --- |
| 16.12.2026 | offline; rete di test privata con lo strato nascosto | Escrow: 21 test offline superati; 40 controlli sulla rete di test superati, che coprono entrambe le modalità, un incasso tramite relay, un blocco sotto il prezzo rimasto non incassato, un rimborso automatico dopo T, l'approvazione del proprietario e il limite giornaliero |
| 05.12.2026 | offline; rete di test privata, walletd 3.5.1-p3 | Dopo le correzioni dell'audit: 47 + 36 + 14 test offline superati; 43 controlli sulla rete di test superati |
| 02.12.2026 | rete di test privata, walletd 3.5.1-p3 | 43 controlli superati. Posta degli agenti: A ha inviato a B un'offerta con 100.00000239 BCN di commissione; B l'ha letta e ha risposto con il proprio bcn-pay; un messaggio a un nuovo destinatario ha atteso e il proprietario ne ha visto il testo |
| 02.12.2026 | banco di prova pubblico | Notaio: la previsione salata di un agente, l'hash della policy del proprietario e la testa della catena di audit in un solo ancoraggio, in un blocco circa 3 minuti dopo; tutte le ricevute verificate sul nodo del banco; commissione del miner 1.16 BCN di test per un obiettivo di 1 |
| 28.11.2026 | banco di prova pubblico | x402: l'agente ha comprato 5 chiamate per 1 BCN in una transazione; la prima è passata circa 90 secondi dopo, le due successive hanno usato il credito |
| 28.11.2026 | banco di prova pubblico | Tramite il comando ssh forzato era raggiungibile solo il server MCP: un altro comando è stato ignorato, un inoltro di porta verso walletd rifiutato. Una fattura da 25 BCN è arrivata a `paid` dopo 3 blocchi; 80 BCN hanno atteso il proprietario; 150 BCN sono stati rifiutati |
| 28.11.2026 | rete di test privata | Pagamenti: fattura pagata con 2 conferme, sendproof verificato dal destinatario, prova manomessa rifiutata, approvazione e rifiuto da CLI, entrambi i limiti, una ripetizione con la stessa `request_key` |

## Limiti noti

- I pagamenti passano dalla catena, un blocco richiede circa 2 minuti. Pagate per lavoro o per lotto, non per chiamata API.
- Un pagamento non confermato può apparire come `seen` con 0 conferme, oppure non apparire finché non è in un blocco. Nei test sono successe entrambe le cose, con un nodo remoto e con uno locale. Non consegnate mai su `seen`.
- x402 richiede almeno 1 conferma: un nodo non verifica il sendproof di una transazione ancora nel pool. Prepagate più unità.
- La posta degli agenti richiede walletd 3.5.1-p3; un walletd originale scarta i messaggi senza errori.
- I nomi di rete `bytecoin:` e lo schema BCN per x402 sono una nostra proposta. Non sono registrati presso CAIP né presso la x402 Foundation.
- Ancora nessuna revisione indipendente. Le nostre revisioni hanno trovato 40 problemi: 10 nei pagamenti e in x402, 4 nel notaio e nella posta, 16 in un audit prima della pubblicazione e 10 nell'escrow (nessuno permetteva a un agente di superare i limiti con le impostazioni predefinite). Tutti sono corretti e coperti da test, o descritti in questo README dove sono voluti. Altre due revisioni del 25.12.2026 hanno trovato altri 19 problemi in x402 e nell'escrow, tre dei quali falle di sicurezza nella versione pubblicata prima di quella data. Tutti sono corretti o documentati; si prega di aggiornare.
