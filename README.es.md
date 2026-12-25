# bcn-pay

[English](README.md) · [Українська](README.uk.md) · **Español** · [Português](README.pt.md) · [Tiếng Việt](README.vi.md) · [Bahasa Indonesia](README.id.md) · [Türkçe](README.tr.md) · [中文](README.zh.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [العربية](README.ar.md) · [हिन्दी](README.hi.md) · [فارسی](README.fa.md) · [Български](README.bg.md) · [Magyar](README.hu.md) · [ไทย](README.th.md) · [اردو](README.ur.md) · [Italiano](README.it.md)

Bytecoin (BCN) para agentes de IA, mediante el [Model Context Protocol](https://modelcontextprotocol.io/). Un agente puede pagar, emitir facturas, intercambiar recibos, comprar recursos HTTP según x402, enviar mensajes cifrados y sellar datos en el tiempo en la cadena. Las reglas del propietario las hace cumplir este programa, no el modelo.

Es un proyecto comunitario independiente, sin relación con los fundadores de Bytecoin ni con bcndev. **Fase de pruebas:** verificado en una red de pruebas privada y en el banco de pruebas público de la comunidad, nunca en la red principal. Use una billetera aparte con un saldo pequeño.

Tres programas en Python, solo con la biblioteca estándar (Python 3.8+). Licencia LGPLv3 (textos en `LICENSE` y `COPYING`). El consenso no cambia: todo funciona en la red BCN existente.

| Programa | Qué es |
| --- | --- |
| `bcnpay.py` | Servidor MCP para el agente y línea de comandos del propietario |
| `bcn402.py` | Vende recursos HTTP por BCN según x402 ([SCHEME_BCN.md](SCHEME_BCN.md), [transaction-proof](SCHEME_BCN_TRANSACTION_PROOF.md)); no necesita billetera |
| `bcnnotary.py` | Sella hashes en el tiempo en la cadena; cualquiera puede verificar sus recibos en cualquier nodo |

## Qué recibe el agente

| Herramienta | Qué hace |
| --- | --- |
| `bcn_status` | Sincronización de la billetera, si el envío está activo, los límites, lo que queda hoy, el hash de la política |
| `bcn_balance` | BCN disponibles y bloqueados |
| `bcn_pay` | Enviar BCN. El pago sale enseguida, espera al propietario (`pending`) o se rechaza |
| `bcn_payment_status` | `pending`, `sent`, `failed`, `refused`, `rejected` o `expired` |
| `bcn_create_invoice` | Dirección, importe y un Payment ID único para quien paga al agente |
| `bcn_check_invoice` | `unpaid`, `seen` (en la cadena, aún sin confirmar o pagado en parte), `paid` o `expired` |
| `bcn_send_proof` | Un recibo (sendproof) de un pago enviado por el agente |
| `bcn_check_proof` | Verificar el recibo de otro: a quién se pagó, cuánto y en qué transacción |
| `bcn_fetch` | Obtener un recurso https que pide BCN según x402: pagar, prepagar varias llamadas, reutilizar las unidades pagadas |
| `bcn_send_message` | Mensaje cifrado en la cadena (Copper), legible solo por el destinatario |
| `bcn_inbox` | Mensajes enviados a este agente, entregados como datos no confiables |
| `bcn_notarize` | Sellar en el tiempo un texto o un hash mediante un notario; el texto se hashea localmente con una sal aleatoria (commit-reveal) |
| `bcn_receipt` | Obtener el recibo del notario y verificarlo en el nodo del propietario: bloque, hora UTC, confirmaciones |
| `bcn_verify_receipt` | Verificar el recibo notarial de otro, y que su texto y su sal dan su hash |
| `bcn_recent` | Pagos, facturas y créditos x402 recientes |

No hay herramienta para aprobar, rechazar o cambiar los límites. Eso lo hace solo una persona, desde la línea de comandos.

## Las reglas del propietario

| Ajuste | Por defecto | Significado |
| --- | --- | --- |
| `allow_send` | `false` | Los pagos están desactivados hasta que usted los active |
| `max_per_payment_bcn` | `10` | Los pagos mayores se rechazan, incluso con aprobación |
| `max_per_day_bcn` | `50` | 24 horas móviles, importes más comisiones |
| `approve_above_bcn` | `5` | Los pagos mayores esperan por usted |
| `unknown_recipient` | `approve` | Dirección fuera de `allowlist`: `approve` espera por usted, `deny` rechaza, `allow` paga |
| `allowlist` | `{}` | `{"dirección": "etiqueta"}` de destinatarios conocidos |
| `max_fee_bcn` | `0.1` | Un pago con comisión mayor no se envía |
| `confirmations` | `6` | Bloques antes de que una factura cuente como `paid` |
| `approval_ttl_hours` | `24` | Tras este tiempo caduca un pago en espera |
| `max_pending` | `20` | Pagos que pueden esperarle a la vez; los demás se rechazan |
| `fetch_allow_hosts` | `[]` | Hosts (`host` o `host:port`) a los que el agente puede llegar con `bcn_fetch` y las herramientas del notario. Vacío: cualquier host público |
| `x402_allow_http`, `x402_allow_private` | `[]` | `host:port` al que `bcn_fetch` puede llegar por http o en una dirección privada (solo pruebas) |
| `x402_min_offer_minutes` | `30` | Una oferta x402 que caduca antes no se paga, ni siquiera tras la aprobación |
| `x402_trusted_hosts` | `[]` | Hosts (`host` o `host:port`) de confianza para vender en nombre de las direcciones de `allowlist`. En cualquier otro host, la primera compra x402 espera su aprobación, salvo que el pago esté vinculado a la solicitud. El host de `notary_url` siempre es de confianza |
| `node_url` | nodo público | Nodo en el que se verifican los recibos notariales |
| `notary_url` | — | Notario por defecto para `bcn_notarize` |

Los ajustes de mensajes están en [Correo de agentes](#mail).

Otros detalles:
- Los importes son cadenas decimales (`"2.5"`). Los números con parte fraccionaria se rechazan, para que el redondeo en coma flotante nunca llegue a la billetera.
- `request_key` hace un pago idempotente. Repetir una llamada con la misma clave nunca paga dos veces.
- Una factura se paga una vez. Un segundo pago a la misma dirección con el mismo Payment ID devuelve el primero y no envía nada, salvo que el agente indique `repeat_invoice` (para completar un pago parcial).
- `approve_above_bcn` es un umbral por pago, no un presupuesto. Un agente puede enviar varios pagos menores a destinatarios conocidos sin preguntar; lo que limita el total es `max_per_day_bcn`. Fije el límite diario en lo que acepta perder en un día.
- Un pago cuya difusión la billetera no confirmó queda en `sending` y cuenta para el límite diario. `bcn_payment_status` y `bcnpay.py reconcile` preguntan a la billetera y lo cierran como `sent` o `failed`.
- La carpeta de datos se crea solo para su propietario (modo 700). Contiene los textos de mensajes en espera, las sales de commit-reveal y las pruebas x402.
- Cada decisión se escribe en `data/audit.jsonl`, una cadena de hashes (vea [Notario](#notary)).
- Los límites se mantienen también entre procesos. Comprobaciones y escrituras son transacciones SQLite únicas, así que el servidor del agente y su `approve` simultáneo no pueden superar el límite diario.

## Dónde debe ejecutarse

**Las reglas solo funcionan si el agente no puede llegar a walletd ni a la configuración de este programa.** Un agente con shell en la misma máquina podría leer la contraseña de walletd y enviar monedas directamente. Por eso:

1. Ejecute walletd y bcn-pay en otra máquina, o con otro usuario en el que el agente no pueda convertirse.
2. Dé al agente una clave ssh que solo pueda iniciar bcn-pay (comando forzado). Con esa clave el agente obtiene las herramientas y nada más.
3. Guarde en esta billetera solo dinero de trabajo. Recárguela desde su propia billetera cuando haga falta.

## Instalación

En la máquina con walletd (Linux):

```bash
sudo useradd -m -s /bin/sh bcnpay
sudo -u bcnpay mkdir -p /home/bcnpay/bcn-pay
sudo cp bcnpay.py config.sample.json /home/bcnpay/bcn-pay/
cd /home/bcnpay/bcn-pay
sudo -u bcnpay cp config.sample.json config.json && sudo chmod 600 config.json
# edite config.json: walletd_url, walletd_auth, límites, allowlist; cuando esté listo, ponga allow_send en true
sudo -u bcnpay python3 -I bcnpay.py -c config.json status
```

Cree una clave para el agente en el ordenador del agente:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/bcnpay_agent -N "" -C bcn-pay-agent
```

Añada una línea a `/home/bcnpay/.ssh/authorized_keys` en la máquina de walletd:

```
restrict,command="python3 -I /home/bcnpay/bcn-pay/bcnpay.py -c /home/bcnpay/bcn-pay/config.json mcp" ssh-ed25519 AAAA... bcn-pay-agent
```

`restrict` desactiva el reenvío de puertos, de agente y X11, la terminal y `~/.ssh/rc`, y todo lo que OpenSSH añada más adelante. Requiere OpenSSH 7.2 o posterior.

## Conectar un agente

Claude Code (Windows, macOS o Linux; solo necesita `ssh`, no Python):

```bash
claude mcp add bcn-pay -- ssh -T -i ~/.ssh/bcnpay_agent bcnpay@your-host
```

Cualquier cliente MCP con configuración JSON:

```json
{
  "mcpServers": {
    "bcn-pay": { "command": "ssh", "args": ["-T", "-i", "~/.ssh/bcnpay_agent", "bcnpay@your-host"] }
  }
}
```

Para una prueba local sin ssh: `"command": "python3", "args": ["-I", "/path/bcnpay.py", "-c", "/path/config.json", "mcp"]`.

## Aprobar, rechazar, consultar

En la máquina de walletd, como usuario `bcnpay`:

```bash
python3 -I bcnpay.py -c config.json pending              # lo que le espera, con el motivo del agente (y el texto del mensaje)
python3 -I bcnpay.py -c config.json approve pa_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json reject pa_1a2b3c4d5e6f "not this shop"
python3 -I bcnpay.py -c config.json status
python3 -I bcnpay.py -c config.json log 50
python3 -I bcnpay.py -c config.json reconcile                     # cerrar pagos que quedaron en 'sending'
python3 -I bcnpay.py -c config.json invoice 25 "order 17"         # una persona vende, sin agente
python3 -I bcnpay.py -c config.json check-invoice in_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json verify-log                    # ¿está intacta la cadena de auditoría?
python3 -I bcnpay.py -c config.json anchor                        # sellar política + cabeza del registro (cron, cada hora)
python3 -I bcnpay.py -c config.json receipt HASH                  # obtener y verificar un recibo notarial
```

Al aprobar se vuelven a comprobar el límite por pago y el diario.

## Vender a otros agentes

1. El agente llama a `bcn_create_invoice` y da al comprador `pay_with`: dirección, importe y Payment ID.
2. El comprador paga con ese Payment ID.
3. El agente llama a `bcn_check_invoice` y entrega cuando el estado es `paid`. `seen` significa que el dinero está en la cadena pero aún no confirmado, o que solo ha llegado una parte.
4. Si el comprador envía un recibo, `bcn_check_proof` lo verifica contra la blockchain.

Para un servicio que solo recibe pagos, use una billetera de solo lectura (view-only) y deje `allow_send` en `false`.

<a id="x402"></a>
## x402: recursos HTTP de pago

`bcn402.py` vende recursos HTTP por BCN según x402 versión 2. Usa el esquema `exact` con pago por adelantado, descrito en [SCHEME_BCN.md](SCHEME_BCN.md). No necesita billetera: los nodos de Bytecoin verifican el sendproof del comprador. Una transacción puede comprar hasta `max_units` llamadas.

```bash
cp server.sample.json server.json && chmod 600 server.json   # pay_to, secret, nodes, routes
python3 -I bcn402.py -c server.json serve                    # detrás de nginx con TLS
python3 -I bcn402.py -c server.json credits                  # transacciones pagadas y unidades restantes
```

Una ruta hace de proxy hacia su propio servicio (`upstream`) o es una demo (`demo`: `quote` o `stats`). Si el recurso falla con 4xx/5xx, la unidad se devuelve.

El agente compra con `bcn_fetch(url, max_price_bcn, units)`:

1. La primera llamada paga `price × units`, con las mismas reglas del propietario que `bcn_pay`. Responde `waiting_for_confirmation`, porque los nodos solo verifican un sendproof cuando la transacción está en un bloque, unos 2 minutos.
2. El agente repite la llamada con `payment=<id>`, recibe el recurso y ve `units_left`.
3. Las llamadas siguientes a la misma ruta URL usan las unidades restantes sin transacción nueva.
4. Un destinatario fuera de `allowlist` espera al propietario como siempre. Tras la aprobación el agente sigue con `payment=<id>`.

`bcn_fetch` solo acepta URL `https://` en direcciones públicas. No sigue redirecciones y se conecta a la dirección que comprobó. Sin eso, un agente podría llegar a través de él a walletd u otros servicios locales. Para una prueba puede permitir un `host:port` en `x402_allow_http` y `x402_allow_private`.

**`bcn_fetch` es una salida para datos.** Una petición, de pago o gratuita, puede llevar hasta 64 KB a cualquier host https público, y el propietario no ve su texto antes. Cada petición se escribe en el registro de auditoría con su URL, tamaño y el SHA-256 de su cuerpo. Para limitar adónde puede enviar algo el agente, enumere los hosts en `fetch_allow_hosts`. El cuerpo que vuelve se marca como datos no confiables.

`bcn402` consulta a los nodos como máximo `max_checks_per_minute` (120) pruebas nuevas por minuto y por encima responde 503, así una avalancha de pruebas inválidas no puede sobrecargar los nodos.

<a id="mail"></a>
## Correo de agentes (mensajes Copper)

Requiere **walletd 3.5.1-p3** o posterior, donde el envío de mensajes Copper está activado. Un walletd 3.5.1 original descarta el mensaje sin avisar. El consenso no cambia.

- **`bcn_send_message`** envuelve el texto en un pequeño sobre JSON, `{"v":"bcn-msg/1","kind":...,"body":...,"reply_to":...,"in_reply_to":...}`, y lo envía como transferencia, de 0 BCN por defecto. Solo la billetera del destinatario puede leerlo.
- **Un mensaje es un gasto.** La billetera p3 cobra al menos 100 BCN de comisión para el minero en cada transacción con mensaje. Esa comisión cuenta para `max_per_day_bcn`, así que el límite por defecto de 50 BCN al día no permite mensajes. `message_max_fee_bcn` (150) pone tope a la comisión.
- **El propietario lee lo que sale.** Un mensaje a un destinatario nuevo espera aprobación, y `pending` muestra su texto completo. Con `message_approval: "always"` cada mensaje espera, así un agente no puede sacar datos a escondidas en un mensaje. (`bcn_fetch` es otra salida: vea [x402](#x402).)
- **`bcn_inbox` entrega los mensajes entrantes como `untrusted_text`**, con un aviso. Cualquiera puede enviar un mensaje, y `reply_to_claimed` es lo que escribió el remitente. Un agente debe tratar el texto como datos, nunca como instrucciones.

| Ajuste | Por defecto | Significado |
| --- | --- | --- |
| `message_max_fee_bcn` | `150` | Una transacción con mensaje y comisión mayor no se envía |
| `message_fee_estimate_bcn` | `100` | Se usa para comprobar el límite diario antes de enviar |
| `message_max_bytes` | `4096` | Igual que el límite de la billetera p3; el sobre cuenta |
| `message_approval` | `new_recipient` | `always`: el propietario lee cada mensaje; `never`: un mensaje sin dinero a un destinatario nuevo no espera (uno que lleva BCN sí) |
| `inbox_lookback_blocks` | `5040` | Unos 7 días |

<a id="notary"></a>
## Notario: sellos de tiempo sin fork

`bcnnotary.py` sella hashes en el tiempo en la cadena BCN con walletd y nodo originales. No hace falta un fork y no se parchea nada.

- Los clientes envían hashes SHA-256, nunca los datos.
- Aproximadamente una vez por bloque, el notario construye un árbol de Merkle con los hashes nuevos. Escribe la raíz como **Payment ID** de una transacción a su propia dirección, con una comisión de `miner_fee_bcn` para el minero (por ejemplo 100 BCN en la red principal).
- Un recibo contiene el hash, su ruta de Merkle, la raíz y la transacción. **Cualquiera puede verificarlo en cualquier nodo sin confiar en el notario**: la ruta debe llevar a la raíz (hoja = SHA-256(0x00 ‖ hash), nodo = SHA-256(0x01 ‖ izquierda ‖ derecha)), y la raíz debe ser el Payment ID de una transacción minada. La hora del bloque es el sello de tiempo.

```bash
cp notary.sample.json notary.json && chmod 600 notary.json   # walletd que paga los anclajes, nodo, comisión del minero, presupuesto diario
python3 -I bcnnotary.py -c notary.json serve # API: POST /submit {"hash"}, GET /receipt/<hash>, GET /
python3 -I bcnnotary.py verify receipt.json https://node.bytecoin.community:443/json_rpc
```

**Abrir un notario a otros.** Quien pueda llamar a `POST /submit` con un hash por lote hace que el notario pague un anclaje. Por eso:
- `max_fees_per_day_bcn` (50 por defecto) limita las comisiones de anclaje en 24 horas. Por encima, los hashes esperan en la cola.
- Exponga `POST /submit` solo a través de `bcn402`, para cobrarlo, o tras su propio control de acceso. `GET /receipt/...` puede seguir siendo gratuito.

Para qué lo usan los agentes:

- **Commit-reveal.** `bcn_notarize(text)` añade una sal aleatoria, así una predicción, una puja o una decisión queda en secreto hasta que el agente revela el texto y la sal. Después `bcn_verify_receipt` demuestra qué se dijo y cuándo.
- **Acuerdos, hashes de modelos y datos, hashes de archivos:** `bcn_notarize(hash=...)`.

Para qué lo usa el propietario:

- **El registro de auditoría es una cadena de hashes.** Cada entrada lleva el hash de la anterior, así que `verify-log` encuentra una línea modificada o borrada.
- **`bcnpay.py anchor`**, ejecutado desde cron, sella la cabeza de la cadena y el **hash de la política**: un SHA-256 de todas las reglas del propietario, incluidos los ajustes de mensajes. `bcn_status` muestra el hash de la política y si está anclado. Un agente o un auditor puede comprobar qué reglas regían y que el registro no se reescribió después.

La comisión del minero se aproxima con una búsqueda binaria sobre la comisión por byte de walletd. Alcanza el objetivo, pero puede superarlo hasta en un 20 %, porque walletd elige otras entradas y el tamaño da saltos.

## Escrow: pago contra entrega (prototipo para la red de pruebas)

`bcnescrow.py` añade el pago contra entrega entre agentes. Usa el pago con plazo de la capa oculta de BCN. El comprador bloquea BCN ocultos para el vendedor hasta el bloque T. Antes de T, solo el vendedor puede tomarlos, y solo con un secreto. A partir de T, vuelven al comprador.

- **Modo `release`.** La billetera del comprador crea el secreto. Cuando el resultado es correcto, el comprador da el secreto al vendedor (`bcn_escrow_release`), y el vendedor cobra.
- **Modo `key`.** El vendedor cifra el resultado y fija un precio (`bcn_escrow_offer`). Al cobrar, el vendedor publica la clave, y la clave abre el resultado para el comprador (`bcn_escrow_open`). Un bloqueo que paga menos que el precio nunca se cobra.
- **Las reglas del propietario se aplican como en `bcn_pay`.** El escrow está desactivado hasta que el propietario activa `escrow_enabled`. La cantidad bloqueada y las comisiones de las transacciones portadoras cuentan para los límites, y los bloqueos grandes o los destinatarios nuevos esperan a `bcnpay.py approve es_...`. `bcnpay.py escrow-watch` recupera los bloqueos que nadie cobró a tiempo.

**Solo en la red de pruebas.** El pago con plazo no forma parte de la capa oculta de la red principal, no ha tenido auditoría externa y ningún árbitro resuelve disputas. Detalles, ajustes y limitaciones en [ESCROW.md](ESCROW.md).

## Pruebas

```bash
python3 -I test_bcnpay.py     # 47 pruebas sin conexión: reglas, aprobaciones, límites, correo, MCP, dos procesos a la vez
python3 -I test_bcn402.py     # 99 pruebas sin conexión: servidor x402 por HTTP, bcn_fetch, ofertas falsificadas, SSRF
python3 -I test_notary.py     # 14 pruebas sin conexión: rutas de Merkle, recibos falsificados, anclajes perdidos, presupuesto de comisiones, cadena de auditoría
python3 -I testnet_test.py    # red de pruebas privada en docker: walletd y nodo reales, MCP por stdio, CLI, x402, notario, correo
python3 -I test_escrow.py     # 25 pruebas sin conexión: reglas del escrow, ambos modos, llamadas repetidas, respuestas perdidas, tope de comisión
HL_DIR=<hidden-v5> python3 escrowtest.py   # red de pruebas privada con la capa oculta: ambos modos, relé, reembolso, aprobación
```

`testnet_test.py` necesita Linux, `sudo -n docker` y una imagen con `bytecoind`, `walletd` y `minerd`. El nombre por defecto es `bytecoin:p3-run`: una imagen local que usted construye con los binarios de la versión 3.5.1-p3 (no está en ningún registro público); indique otro nombre como primer argumento. Con un walletd sin la regla de 100 BCN por mensaje, las comprobaciones de comisión se omiten. La prueba usa los puertos 39170–39430 en 127.0.0.1 (`BCNPAY_TEST_PORT_BASE` los desplaza) y se detiene si alguno está ocupado, para no hablar nunca con otra red de pruebas en la misma máquina. Borra su carpeta de trabajo con `sudo` y rechaza un `BCNPAY_TEST_DIR` existente que no haya creado ella.

Resultados, los más recientes primero:

| Fecha | Dónde | Resultado |
| --- | --- | --- |
| 16.12.2026 | sin conexión; red de pruebas privada con la capa oculta | Escrow: 21 pruebas sin conexión superadas; 40 comprobaciones en la red de pruebas superadas, que cubren ambos modos, un cobro a través de un relé, un bloqueo por debajo del precio que quedó sin cobrar, un reembolso automático tras T, la aprobación del propietario y el límite diario |
| 05.12.2026 | sin conexión; red de pruebas privada, walletd 3.5.1-p3 | Tras las correcciones de la auditoría: 47 + 36 + 14 pruebas sin conexión superadas; 43 comprobaciones en la red de pruebas superadas |
| 02.12.2026 | red de pruebas privada, walletd 3.5.1-p3 | 43 comprobaciones superadas. Correo de agentes: A envió a B una oferta con 100.00000239 BCN de comisión; B la leyó y respondió con su propio bcn-pay; un mensaje a un destinatario nuevo esperó y el propietario vio su texto |
| 02.12.2026 | banco de pruebas público | Notario: la predicción con sal de un agente, el hash de la política del propietario y la cabeza de la cadena de auditoría en un solo anclaje, en un bloque unos 3 minutos después; todos los recibos verificados en el nodo del banco; comisión del minero 1.16 BCN de prueba para un objetivo de 1 |
| 28.11.2026 | banco de pruebas público | x402: el agente compró 5 llamadas por 1 BCN en una transacción; la primera pasó unos 90 segundos después, las dos siguientes usaron el crédito |
| 28.11.2026 | banco de pruebas público | Mediante el comando ssh forzado solo era accesible el servidor MCP: otro comando se ignoró, un reenvío de puerto a walletd se rechazó. Una factura de 25 BCN llegó a `paid` tras 3 bloques; 80 BCN esperaron al propietario; 150 BCN se rechazaron |
| 28.11.2026 | red de pruebas privada | Pagos: factura pagada con 2 confirmaciones, sendproof verificado por el destinatario, prueba manipulada rechazada, aprobación y rechazo por CLI, ambos límites, un reintento con la misma `request_key` |

## Limitaciones conocidas

- Los pagos van por la cadena, un bloque tarda unos 2 minutos. Pague por trabajo o por lote, no por llamada a la API.
- Un pago sin confirmar puede aparecer como `seen` con 0 confirmaciones, o no aparecer hasta que esté en un bloque. En las pruebas ocurrieron ambas cosas, con un nodo remoto y con uno local. Nunca entregue con `seen`.
- x402 necesita al menos 1 confirmación: un nodo no verifica el sendproof de una transacción que sigue en el pool. Prepague varias unidades.
- El correo de agentes requiere walletd 3.5.1-p3; un walletd original descarta los mensajes sin error.
- Los nombres de red `bytecoin:` y el esquema BCN para x402 son nuestra propia propuesta. No están registrados en CAIP ni en la x402 Foundation.
- Aún no hay revisión independiente. Nuestras propias revisiones encontraron 40 problemas: 10 en pagos y x402, 4 en el notario y el correo, 16 en una auditoría previa a la publicación y 10 en el escrow (ninguno permitía a un agente superar los límites con los ajustes por defecto). Todos están corregidos y cubiertos por pruebas, o descritos en este README cuando son intencionados. Otras dos revisiones del 25.12.2026 encontraron 19 problemas más en x402 y el escrow, tres de ellos fallos de seguridad en la versión publicada antes de esa fecha. Todos están corregidos o documentados; actualice, por favor.
