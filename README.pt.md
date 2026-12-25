# bcn-pay

[English](README.md) · [Українська](README.uk.md) · [Español](README.es.md) · **Português** · [Tiếng Việt](README.vi.md) · [Bahasa Indonesia](README.id.md) · [Türkçe](README.tr.md) · [中文](README.zh.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [العربية](README.ar.md) · [हिन्दी](README.hi.md) · [فارسی](README.fa.md) · [Български](README.bg.md) · [Magyar](README.hu.md) · [ไทย](README.th.md) · [اردو](README.ur.md) · [Italiano](README.it.md)

Bytecoin (BCN) para agentes de IA, através do [Model Context Protocol](https://modelcontextprotocol.io/). Um agente pode pagar, emitir faturas, trocar recibos, comprar recursos HTTP segundo o x402, enviar mensagens cifradas e carimbar dados no tempo na cadeia. As regras do proprietário são impostas por este programa, não pelo modelo.

Projeto comunitário independente, sem ligação aos fundadores da Bytecoin nem à bcndev. **Fase de testes:** verificado numa rede de testes privada e na bancada de testes pública da comunidade, nunca na rede principal. Use uma carteira separada com saldo pequeno.

Três programas em Python, apenas biblioteca padrão (Python 3.8+). Licença LGPLv3 (textos em `LICENSE` e `COPYING`). O consenso não muda: tudo funciona na rede BCN existente.

| Programa | O que é |
| --- | --- |
| `bcnpay.py` | Servidor MCP para o agente e linha de comandos do proprietário |
| `bcn402.py` | Vende recursos HTTP por BCN segundo o x402 ([SCHEME_BCN.md](SCHEME_BCN.md), [transaction-proof](SCHEME_BCN_TRANSACTION_PROOF.md)); não precisa de carteira |
| `bcnnotary.py` | Carimba hashes no tempo na cadeia; qualquer pessoa pode verificar os seus recibos em qualquer nó |

## O que o agente recebe

| Ferramenta | O que faz |
| --- | --- |
| `bcn_status` | Sincronização da carteira, se o envio está ligado, os limites, o que resta hoje, o hash da política |
| `bcn_balance` | BCN disponíveis e bloqueados |
| `bcn_pay` | Enviar BCN. O pagamento sai de imediato, espera pelo proprietário (`pending`) ou é recusado |
| `bcn_payment_status` | `pending`, `sent`, `failed`, `refused`, `rejected` ou `expired` |
| `bcn_create_invoice` | Endereço, valor e um Payment ID único para quem paga ao agente |
| `bcn_check_invoice` | `unpaid`, `seen` (na cadeia, ainda não confirmado ou pago em parte), `paid` ou `expired` |
| `bcn_send_proof` | Um recibo (sendproof) de um pagamento enviado pelo agente |
| `bcn_check_proof` | Verificar o recibo de outra pessoa: a quem foi pago, quanto, em que transação |
| `bcn_fetch` | Obter um recurso https que pede BCN segundo o x402: pagar, pré-pagar várias chamadas, reutilizar as unidades pagas |
| `bcn_send_message` | Mensagem cifrada na cadeia (Copper), legível apenas pelo destinatário |
| `bcn_inbox` | Mensagens enviadas a este agente, entregues como dados não confiáveis |
| `bcn_notarize` | Carimbar no tempo um texto ou hash através de um notário; o texto é hasheado localmente com um sal aleatório (commit-reveal) |
| `bcn_receipt` | Obter o recibo do notário e verificá-lo no nó do proprietário: bloco, hora UTC, confirmações |
| `bcn_verify_receipt` | Verificar o recibo notarial de outra pessoa, e que o seu texto e sal dão o hash |
| `bcn_recent` | Pagamentos, faturas e créditos x402 recentes |

Não há ferramenta para aprovar, rejeitar ou alterar limites. Isso só uma pessoa o faz, pela linha de comandos.

## As regras do proprietário

| Definição | Predefinição | Significado |
| --- | --- | --- |
| `allow_send` | `false` | Os pagamentos ficam desligados até os ligar |
| `max_per_payment_bcn` | `10` | Pagamentos maiores são recusados, mesmo com aprovação |
| `max_per_day_bcn` | `50` | 24 horas móveis, valores mais taxas |
| `approve_above_bcn` | `5` | Pagamentos maiores esperam por si |
| `unknown_recipient` | `approve` | Endereço fora de `allowlist`: `approve` espera por si, `deny` recusa, `allow` paga |
| `allowlist` | `{}` | `{"endereço": "rótulo"}` dos destinatários conhecidos |
| `max_fee_bcn` | `0.1` | Um pagamento com taxa maior não é enviado |
| `confirmations` | `6` | Blocos até uma fatura contar como `paid` |
| `approval_ttl_hours` | `24` | Um pagamento em espera expira após este tempo |
| `max_pending` | `20` | Pagamentos que podem esperar por si ao mesmo tempo; os restantes são recusados |
| `fetch_allow_hosts` | `[]` | Hosts (`host` ou `host:port`) que o agente pode contactar com `bcn_fetch` e as ferramentas do notário. Vazio: qualquer host público |
| `x402_allow_http`, `x402_allow_private` | `[]` | `host:port` que `bcn_fetch` pode alcançar por http ou num endereço privado (só para testes) |
| `x402_min_offer_minutes` | `30` | Uma oferta x402 que expira antes não é paga, nem depois de aprovada |
| `x402_trusted_hosts` | `[]` | Hosts (`host` ou `host:port`) de confiança para vender em nome dos endereços de `allowlist`. Em qualquer outro host, a primeira compra x402 espera por você, salvo se o pagamento estiver vinculado ao pedido. O host de `notary_url` é sempre de confiança |
| `node_url` | nó público | Nó onde se verificam os recibos notariais |
| `notary_url` | — | Notário predefinido para `bcn_notarize` |

As definições de mensagens estão em [Correio dos agentes](#mail).

Outros detalhes:
- Os valores são cadeias decimais (`"2.5"`). Números com parte fracionária são recusados, para que o arredondamento em vírgula flutuante nunca chegue à carteira.
- `request_key` torna um pagamento idempotente. Repetir uma chamada com a mesma chave nunca paga duas vezes.
- Uma fatura é paga uma vez. Um segundo pagamento para o mesmo endereço com o mesmo Payment ID devolve o primeiro e não envia nada, a menos que o agente indique `repeat_invoice` (para completar um pagamento parcial).
- `approve_above_bcn` é um limiar por pagamento, não um orçamento. Um agente pode enviar vários pagamentos menores a destinatários conhecidos sem perguntar; o que limita o total é `max_per_day_bcn`. Defina o limite diário naquilo que aceita perder num dia.
- Um pagamento cuja difusão a carteira não confirmou fica em `sending` e conta para o limite diário. `bcn_payment_status` e `bcnpay.py reconcile` perguntam à carteira e fecham-no como `sent` ou `failed`.
- A pasta de dados é criada apenas para o seu proprietário (modo 700). Contém os textos das mensagens em espera, os sais de commit-reveal e as provas x402.
- Cada decisão é escrita em `data/audit.jsonl`, uma cadeia de hashes (veja [Notário](#notary)).
- Os limites mantêm-se também entre processos. Verificações e escritas são transações SQLite únicas, por isso o servidor do agente e o seu `approve` em simultâneo não podem ultrapassar o limite diário.

## Onde deve correr

**As regras só funcionam se o agente não conseguir chegar ao walletd nem à configuração deste programa.** Um agente com shell na mesma máquina poderia ler a palavra-passe do walletd e enviar moedas diretamente. Por isso:

1. Corra o walletd e o bcn-pay noutra máquina, ou com outro utilizador em que o agente não se possa tornar.
2. Dê ao agente uma chave ssh que só pode iniciar o bcn-pay (comando forçado). Com essa chave o agente obtém as ferramentas e nada mais.
3. Guarde nesta carteira apenas dinheiro de trabalho. Reabasteça-a a partir da sua própria carteira quando for preciso.

## Instalação

Na máquina com o walletd (Linux):

```bash
sudo useradd -m -s /bin/sh bcnpay
sudo -u bcnpay mkdir -p /home/bcnpay/bcn-pay
sudo cp bcnpay.py config.sample.json /home/bcnpay/bcn-pay/
cd /home/bcnpay/bcn-pay
sudo -u bcnpay cp config.sample.json config.json && sudo chmod 600 config.json
# edite config.json: walletd_url, walletd_auth, limites, allowlist; quando estiver pronto, ponha allow_send a true
sudo -u bcnpay python3 -I bcnpay.py -c config.json status
```

Crie uma chave para o agente no computador do agente:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/bcnpay_agent -N "" -C bcn-pay-agent
```

Acrescente uma linha a `/home/bcnpay/.ssh/authorized_keys` na máquina do walletd:

```
restrict,command="python3 -I /home/bcnpay/bcn-pay/bcnpay.py -c /home/bcnpay/bcn-pay/config.json mcp" ssh-ed25519 AAAA... bcn-pay-agent
```

`restrict` desliga o reencaminhamento de portas, de agente e X11, o terminal e `~/.ssh/rc`, e tudo o que o OpenSSH venha a acrescentar. Requer OpenSSH 7.2 ou posterior.

## Ligar um agente

Claude Code (Windows, macOS ou Linux; só precisa de `ssh`, não de Python):

```bash
claude mcp add bcn-pay -- ssh -T -i ~/.ssh/bcnpay_agent bcnpay@your-host
```

Qualquer cliente MCP com configuração JSON:

```json
{
  "mcpServers": {
    "bcn-pay": { "command": "ssh", "args": ["-T", "-i", "~/.ssh/bcnpay_agent", "bcnpay@your-host"] }
  }
}
```

Para um teste local sem ssh: `"command": "python3", "args": ["-I", "/path/bcnpay.py", "-c", "/path/config.json", "mcp"]`.

## Aprovar, rejeitar, consultar

Na máquina do walletd, como utilizador `bcnpay`:

```bash
python3 -I bcnpay.py -c config.json pending              # o que espera por si, com o motivo do agente (e o texto da mensagem)
python3 -I bcnpay.py -c config.json approve pa_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json reject pa_1a2b3c4d5e6f "not this shop"
python3 -I bcnpay.py -c config.json status
python3 -I bcnpay.py -c config.json log 50
python3 -I bcnpay.py -c config.json reconcile                     # fechar pagamentos que ficaram em 'sending'
python3 -I bcnpay.py -c config.json invoice 25 "order 17"         # uma pessoa a vender, sem agente
python3 -I bcnpay.py -c config.json check-invoice in_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json verify-log                    # a cadeia de auditoria está intacta?
python3 -I bcnpay.py -c config.json anchor                        # carimbar política + cabeça do registo (cron, de hora a hora)
python3 -I bcnpay.py -c config.json receipt HASH                  # obter e verificar um recibo notarial
```

Na aprovação, o limite por pagamento e o diário são verificados de novo.

## Vender a outros agentes

1. O agente chama `bcn_create_invoice` e dá ao comprador `pay_with`: endereço, valor e Payment ID.
2. O comprador paga com esse Payment ID.
3. O agente chama `bcn_check_invoice` e entrega quando o estado é `paid`. `seen` significa que o dinheiro está na cadeia mas ainda não confirmado, ou que só chegou uma parte.
4. Se o comprador enviar um recibo, `bcn_check_proof` verifica-o contra a blockchain.

Para um serviço que só recebe pagamentos, use uma carteira só de visualização (view-only) e deixe `allow_send` em `false`.

<a id="x402"></a>
## x402: recursos HTTP pagos

`bcn402.py` vende recursos HTTP por BCN segundo o x402 versão 2. Usa o esquema `exact` com pagamento antecipado, descrito em [SCHEME_BCN.md](SCHEME_BCN.md). Não precisa de carteira: os nós Bytecoin verificam o sendproof do comprador. Uma transação pode comprar até `max_units` chamadas.

```bash
cp server.sample.json server.json && chmod 600 server.json   # pay_to, secret, nodes, routes
python3 -I bcn402.py -c server.json serve                    # atrás de nginx com TLS
python3 -I bcn402.py -c server.json credits                  # transações pagas e unidades restantes
```

Uma rota faz proxy para o seu próprio serviço (`upstream`) ou é uma demonstração (`demo`: `quote` ou `stats`). Se o recurso falhar com 4xx/5xx, a unidade é devolvida.

O agente compra com `bcn_fetch(url, max_price_bcn, units)`:

1. A primeira chamada paga `price × units`, com as mesmas regras do proprietário que `bcn_pay`. Responde `waiting_for_confirmation`, porque os nós só verificam um sendproof depois de a transação estar num bloco, cerca de 2 minutos.
2. O agente repete a chamada com `payment=<id>`, recebe o recurso e vê `units_left`.
3. As chamadas seguintes ao mesmo caminho URL usam as unidades restantes sem nova transação.
4. Um destinatário fora de `allowlist` espera pelo proprietário como de costume. Após a aprovação, o agente continua com `payment=<id>`.

`bcn_fetch` só aceita URL `https://` em endereços públicos. Não segue redirecionamentos e liga-se ao endereço que verificou. Sem isso, um agente poderia chegar através dele ao walletd ou a outros serviços locais. Para um teste pode permitir um `host:port` em `x402_allow_http` e `x402_allow_private`.

**`bcn_fetch` é uma saída para dados.** Um pedido, pago ou gratuito, pode levar até 64 KB a qualquer host https público, e o proprietário não vê o seu texto antes. Cada pedido é escrito no registo de auditoria com o URL, o tamanho e o SHA-256 do corpo. Para limitar para onde o agente pode enviar o que quer que seja, liste os hosts em `fetch_allow_hosts`. O corpo devolvido é marcado como dados não confiáveis.

`bcn402` pergunta aos nós no máximo `max_checks_per_minute` (120) provas novas por minuto e acima disso responde 503, para que uma avalanche de provas inválidas não sobrecarregue os nós.

<a id="mail"></a>
## Correio dos agentes (mensagens Copper)

Requer **walletd 3.5.1-p3** ou posterior, onde o envio de mensagens Copper está ativado. Um walletd 3.5.1 original descarta a mensagem em silêncio. O consenso não muda.

- **`bcn_send_message`** coloca o texto num pequeno envelope JSON, `{"v":"bcn-msg/1","kind":...,"body":...,"reply_to":...,"in_reply_to":...}`, e envia-o como transferência, de 0 BCN por predefinição. Só a carteira do destinatário o pode ler.
- **Uma mensagem é uma despesa.** A carteira p3 cobra pelo menos 100 BCN de taxa para o minerador em cada transação com mensagem. Essa taxa conta para `max_per_day_bcn`, por isso o limite predefinido de 50 BCN por dia não permite mensagens. `message_max_fee_bcn` (150) limita a taxa.
- **O proprietário lê o que sai.** Uma mensagem para um destinatário novo espera aprovação, e `pending` mostra o texto completo. Com `message_approval: "always"` todas as mensagens esperam, por isso um agente não pode tirar dados às escondidas numa mensagem. (`bcn_fetch` é outra saída: veja [x402](#x402).)
- **`bcn_inbox` entrega as mensagens recebidas como `untrusted_text`**, com um aviso. Qualquer pessoa pode enviar uma mensagem, e `reply_to_claimed` é o que o remetente escreveu. Um agente deve tratar o texto como dados, nunca como instruções.

| Definição | Predefinição | Significado |
| --- | --- | --- |
| `message_max_fee_bcn` | `150` | Uma transação com mensagem e taxa maior não é enviada |
| `message_fee_estimate_bcn` | `100` | Usado para verificar o limite diário antes do envio |
| `message_max_bytes` | `4096` | Igual ao limite da carteira p3; o envelope conta |
| `message_approval` | `new_recipient` | `always`: o proprietário lê todas as mensagens; `never`: uma mensagem sem dinheiro para um destinatário novo não espera (uma que leva BCN espera) |
| `inbox_lookback_blocks` | `5040` | Cerca de 7 dias |

<a id="notary"></a>
## Notário: carimbos de tempo sem fork

`bcnnotary.py` carimba hashes no tempo na cadeia BCN com o walletd e o nó originais. Não é preciso fork, e nada é alterado.

- Os clientes enviam hashes SHA-256, nunca os dados.
- Mais ou menos uma vez por bloco, o notário constrói uma árvore de Merkle com os hashes novos. Escreve a raiz como **Payment ID** de uma transação para o seu próprio endereço, com uma taxa de `miner_fee_bcn` para o minerador (por exemplo 100 BCN na rede principal).
- Um recibo contém o hash, o seu caminho de Merkle, a raiz e a transação. **Qualquer pessoa pode verificá-lo em qualquer nó sem confiar no notário**: o caminho tem de levar à raiz (folha = SHA-256(0x00 ‖ hash), nó = SHA-256(0x01 ‖ esquerda ‖ direita)), e a raiz tem de ser o Payment ID de uma transação minerada. A hora do bloco é o carimbo de tempo.

```bash
cp notary.sample.json notary.json && chmod 600 notary.json   # walletd que paga as âncoras, nó, taxa do minerador, orçamento diário
python3 -I bcnnotary.py -c notary.json serve # API: POST /submit {"hash"}, GET /receipt/<hash>, GET /
python3 -I bcnnotary.py verify receipt.json https://node.bytecoin.community:443/json_rpc
```

**Abrir um notário a outros.** Quem consiga chamar `POST /submit` com um hash por lote faz o notário pagar uma âncora. Por isso:
- `max_fees_per_day_bcn` (50 por predefinição) limita as taxas de âncora em 24 horas. Acima disso, os hashes esperam na fila.
- Exponha `POST /submit` apenas através do `bcn402`, para cobrar por ele, ou atrás do seu próprio controlo de acesso. `GET /receipt/...` pode continuar gratuito.

Para que o usam os agentes:

- **Commit-reveal.** `bcn_notarize(text)` acrescenta um sal aleatório, para que uma previsão, um lance ou uma decisão fique secreta até o agente revelar o texto e o sal. Depois `bcn_verify_receipt` prova o que foi dito e quando.
- **Acordos, hashes de modelos e dados, hashes de ficheiros:** `bcn_notarize(hash=...)`.

Para que o usa o proprietário:

- **O registo de auditoria é uma cadeia de hashes.** Cada entrada leva o hash da anterior, por isso `verify-log` encontra uma linha alterada ou apagada.
- **`bcnpay.py anchor`**, corrido a partir do cron, carimba a cabeça da cadeia e o **hash da política**: um SHA-256 de todas as regras do proprietário, incluindo as definições de mensagens. `bcn_status` mostra o hash da política e se está ancorado. Um agente ou auditor pode então verificar que regras vigoravam e que o registo não foi reescrito depois.

A taxa do minerador é aproximada por pesquisa binária sobre a taxa por byte do walletd. Atinge o alvo, mas pode excedê-lo até cerca de 20 %, porque o walletd escolhe outras entradas e o tamanho dá saltos.

## Escrow: pagamento na entrega (protótipo para a rede de testes)

`bcnescrow.py` acrescenta o pagamento na entrega entre agentes. Usa o pagamento com prazo da camada oculta do BCN. O comprador bloqueia BCN ocultos para o vendedor até ao bloco T. Antes de T, só o vendedor os pode levantar, e só com um segredo. A partir de T, voltam para o comprador.

- **Modo `release`.** A carteira do comprador cria o segredo. Quando o resultado está certo, o comprador dá o segredo ao vendedor (`bcn_escrow_release`), e o vendedor levanta.
- **Modo `key`.** O vendedor cifra o resultado e fixa um preço (`bcn_escrow_offer`). Ao levantar, o vendedor publica a chave, e a chave abre o resultado para o comprador (`bcn_escrow_open`). Um bloqueio que paga menos do que o preço nunca é levantado.
- **As regras do proprietário aplicam-se como no `bcn_pay`.** O escrow está desligado até o proprietário definir `escrow_enabled`. O montante bloqueado e as taxas das transações portadoras contam para os limites, e os bloqueios grandes ou os destinatários novos esperam por `bcnpay.py approve es_...`. `bcnpay.py escrow-watch` recupera os bloqueios que ninguém levantou a tempo.

**Apenas na rede de testes.** O pagamento com prazo não faz parte da camada oculta da rede principal, não teve auditoria externa e nenhum árbitro resolve disputas. Detalhes, definições e limitações em [ESCROW.md](ESCROW.md).

## Testes

```bash
python3 -I test_bcnpay.py     # 47 testes offline: regras, aprovações, limites, correio, MCP, dois processos ao mesmo tempo
python3 -I test_bcn402.py     # 99 testes offline: servidor x402 por HTTP, bcn_fetch, ofertas forjadas, SSRF
python3 -I test_notary.py     # 14 testes offline: caminhos de Merkle, recibos forjados, âncoras perdidas, orçamento de taxas, cadeia de auditoria
python3 -I testnet_test.py    # rede de testes privada em docker: walletd e nó reais, MCP por stdio, CLI, x402, notário, correio
python3 -I test_escrow.py     # 25 testes offline: regras do escrow, ambos os modos, chamadas repetidas, respostas perdidas, teto de taxa
HL_DIR=<hidden-v5> python3 escrowtest.py   # rede de testes privada com a camada oculta: ambos os modos, relay, reembolso, aprovação
```

`testnet_test.py` precisa de Linux, `sudo -n docker` e de uma imagem com `bytecoind`, `walletd` e `minerd`. O nome predefinido é `bytecoin:p3-run`: uma imagem local que constrói a partir dos binários da versão 3.5.1-p3 (não está em nenhum registo público); indique outro nome como primeiro argumento. Com um walletd sem a regra de 100 BCN por mensagem, as verificações de taxa são saltadas. O teste usa as portas 39170–39430 em 127.0.0.1 (`BCNPAY_TEST_PORT_BASE` desloca-as) e para se alguma estiver ocupada, para nunca falar com outra rede de testes na mesma máquina. Apaga a sua pasta de trabalho com `sudo` e recusa um `BCNPAY_TEST_DIR` existente que não tenha criado.

Resultados, os mais recentes primeiro:

| Data | Onde | Resultado |
| --- | --- | --- |
| 16.12.2026 | offline; rede de testes privada com a camada oculta | Escrow: 21 testes offline passaram; 40 verificações na rede de testes passaram, cobrindo ambos os modos, um levantamento através de um relay, um bloqueio abaixo do preço que ficou por levantar, um reembolso automático após T, a aprovação do proprietário e o limite diário |
| 05.12.2026 | offline; rede de testes privada, walletd 3.5.1-p3 | Após as correções da auditoria: 47 + 36 + 14 testes offline passaram; 43 verificações na rede de testes passaram |
| 02.12.2026 | rede de testes privada, walletd 3.5.1-p3 | 43 verificações passaram. Correio dos agentes: A enviou a B uma oferta com 100.00000239 BCN de taxa; B leu-a e respondeu pelo seu próprio bcn-pay; uma mensagem para um destinatário novo esperou e o proprietário viu o texto |
| 02.12.2026 | bancada de testes pública | Notário: a previsão com sal de um agente, o hash da política do proprietário e a cabeça da cadeia de auditoria numa só âncora, num bloco cerca de 3 minutos depois; todos os recibos verificados no nó da bancada; taxa do minerador 1.16 BCN de teste para um alvo de 1 |
| 28.11.2026 | bancada de testes pública | x402: o agente comprou 5 chamadas por 1 BCN numa transação; a primeira passou cerca de 90 segundos depois, as duas seguintes usaram o crédito |
| 28.11.2026 | bancada de testes pública | Pelo comando ssh forçado só o servidor MCP era acessível: outro comando foi ignorado, um reencaminhamento de porta para o walletd foi recusado. Uma fatura de 25 BCN chegou a `paid` após 3 blocos; 80 BCN esperaram pelo proprietário; 150 BCN foram recusados |
| 28.11.2026 | rede de testes privada | Pagamentos: fatura paga com 2 confirmações, sendproof verificado pelo destinatário, prova adulterada recusada, aprovação e rejeição por CLI, ambos os limites, uma repetição com a mesma `request_key` |

## Limitações conhecidas

- Os pagamentos passam pela cadeia, um bloco leva cerca de 2 minutos. Pague por tarefa ou por lote, não por chamada à API.
- Um pagamento não confirmado pode aparecer como `seen` com 0 confirmações, ou não aparecer até estar num bloco. Ambos aconteceram nos testes, com um nó remoto e com um local. Nunca entregue com `seen`.
- O x402 precisa de pelo menos 1 confirmação: um nó não verifica o sendproof de uma transação ainda no pool. Pré-pague várias unidades.
- O correio dos agentes requer walletd 3.5.1-p3; um walletd original descarta as mensagens sem erro.
- Os nomes de rede `bytecoin:` e o esquema BCN para x402 são a nossa própria proposta. Não estão registados na CAIP nem na x402 Foundation.
- Ainda não há revisão independente. As nossas próprias revisões encontraram 40 problemas: 10 nos pagamentos e no x402, 4 no notário e no correio, 16 numa auditoria antes da publicação e 10 no escrow (nenhum permitia a um agente ultrapassar os limites com as definições predefinidas). Todos estão corrigidos e cobertos por testes, ou descritos neste README quando são intencionais. Mais duas revisões, em 25.12.2026, encontraram outros 19 problemas no x402 e no escrow, três deles falhas de segurança na versão publicada antes dessa data. Todos estão corrigidos ou documentados; atualize, por favor.
