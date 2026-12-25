# bcn-pay

[English](README.md) · [Українська](README.uk.md) · [Español](README.es.md) · [Português](README.pt.md) · [Tiếng Việt](README.vi.md) · [Bahasa Indonesia](README.id.md) · [Türkçe](README.tr.md) · [中文](README.zh.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [Deutsch](README.de.md) · **Français** · [العربية](README.ar.md) · [हिन्दी](README.hi.md) · [فارسی](README.fa.md) · [Български](README.bg.md) · [Magyar](README.hu.md) · [ไทย](README.th.md) · [اردو](README.ur.md) · [Italiano](README.it.md)

Bytecoin (BCN) pour les agents d'IA, via le [Model Context Protocol](https://modelcontextprotocol.io/). Un agent peut payer, émettre des factures, échanger des reçus, acheter des ressources HTTP selon x402, envoyer des messages chiffrés et horodater des données dans la chaîne. Les règles du propriétaire sont appliquées par ce programme, pas par le modèle.

Projet communautaire indépendant, sans lien avec les fondateurs de Bytecoin ni avec bcndev. **Phase de test :** vérifié sur un réseau de test privé et sur le banc de test public de la communauté, jamais sur le réseau principal. Utilisez un portefeuille séparé avec un petit solde.

Trois programmes Python, bibliothèque standard uniquement (Python 3.8+). Licence LGPLv3 (textes dans `LICENSE` et `COPYING`). Le consensus est inchangé : tout fonctionne sur le réseau BCN existant.

| Programme | Ce que c'est |
| --- | --- |
| `bcnpay.py` | Serveur MCP pour l'agent, et ligne de commande du propriétaire |
| `bcn402.py` | Vend des ressources HTTP contre des BCN selon x402 ([SCHEME_BCN.md](SCHEME_BCN.md), [transaction-proof](SCHEME_BCN_TRANSACTION_PROOF.md)) ; aucun portefeuille nécessaire |
| `bcnnotary.py` | Horodate des empreintes dans la chaîne ; n'importe qui peut vérifier ses reçus sur n'importe quel nœud |

## Ce que reçoit l'agent

| Outil | Ce qu'il fait |
| --- | --- |
| `bcn_status` | Synchronisation du portefeuille, envoi activé ou non, limites, reste du jour, empreinte de la politique |
| `bcn_balance` | BCN disponibles et bloqués |
| `bcn_pay` | Envoyer des BCN. Le paiement part aussitôt, attend le propriétaire (`pending`) ou est refusé |
| `bcn_payment_status` | `pending`, `sent`, `failed`, `refused`, `rejected` ou `expired` |
| `bcn_create_invoice` | Adresse, montant et Payment ID unique pour quelqu'un qui paie l'agent |
| `bcn_check_invoice` | `unpaid`, `seen` (dans la chaîne, pas encore confirmé ou payé en partie), `paid` ou `expired` |
| `bcn_send_proof` | Un reçu (sendproof) pour un paiement envoyé par l'agent |
| `bcn_check_proof` | Vérifier le reçu d'un tiers : qui a été payé, combien, dans quelle transaction |
| `bcn_fetch` | Obtenir une ressource https qui demande des BCN selon x402 : payer, prépayer plusieurs appels, réutiliser les unités payées |
| `bcn_send_message` | Message chiffré dans la chaîne (Copper), lisible seulement par le destinataire |
| `bcn_inbox` | Messages adressés à cet agent, livrés comme données non fiables |
| `bcn_notarize` | Horodater un texte ou une empreinte via un notaire ; le texte est haché localement avec un sel aléatoire (commit-reveal) |
| `bcn_receipt` | Récupérer le reçu du notaire et le vérifier sur le nœud du propriétaire : bloc, heure UTC, confirmations |
| `bcn_verify_receipt` | Vérifier le reçu de notaire d'un tiers, et que son texte et son sel donnent bien l'empreinte |
| `bcn_recent` | Paiements, factures et crédits x402 récents |

Aucun outil ne permet d'approuver, de rejeter ou de modifier les limites. Seule une personne le fait, en ligne de commande.

## Les règles du propriétaire

| Paramètre | Défaut | Signification |
| --- | --- | --- |
| `allow_send` | `false` | Les paiements sont désactivés jusqu'à ce que vous les activiez |
| `max_per_payment_bcn` | `10` | Les paiements plus élevés sont refusés, même avec approbation |
| `max_per_day_bcn` | `50` | Sur 24 heures glissantes, montants plus frais |
| `approve_above_bcn` | `5` | Les paiements plus élevés vous attendent |
| `unknown_recipient` | `approve` | Adresse absente de `allowlist` : `approve` vous attend, `deny` refuse, `allow` paie |
| `allowlist` | `{}` | `{"adresse": "libellé"}` des destinataires connus |
| `max_fee_bcn` | `0.1` | Un paiement aux frais plus élevés n'est pas envoyé |
| `confirmations` | `6` | Blocs avant qu'une facture compte comme `paid` |
| `approval_ttl_hours` | `24` | Un paiement en attente expire après ce délai |
| `max_pending` | `20` | Paiements qui peuvent vous attendre en même temps ; au-delà, refusés |
| `fetch_allow_hosts` | `[]` | Hôtes (`host` ou `host:port`) que l'agent peut contacter avec `bcn_fetch` et les outils du notaire. Vide : tout hôte public |
| `x402_allow_http`, `x402_allow_private` | `[]` | `host:port` que `bcn_fetch` peut joindre en http ou sur une adresse privée (tests seulement) |
| `x402_min_offer_minutes` | `30` | Une offre x402 qui expire plus tôt n'est pas payée, même après approbation |
| `x402_trusted_hosts` | `[]` | Hôtes (`host` ou `host:port`) autorisés à vendre pour les adresses de `allowlist`. Sur tout autre hôte, le premier achat x402 attend votre accord, sauf si le paiement est lié à la requête. L'hôte de `notary_url` est toujours de confiance |
| `node_url` | nœud public | Nœud sur lequel les reçus du notaire sont vérifiés |
| `notary_url` | — | Notaire par défaut pour `bcn_notarize` |

Les paramètres des messages sont dans [Courrier des agents](#mail).

Autres détails :
- Les montants sont des chaînes décimales (`"2.5"`). Les nombres à virgule sont refusés, pour que l'arrondi en virgule flottante n'atteigne jamais le portefeuille.
- `request_key` rend un paiement idempotent. Répéter un appel avec la même clé ne paie jamais deux fois.
- Une facture est payée une fois. Un second paiement à la même adresse avec le même Payment ID renvoie le premier et n'envoie rien, sauf si l'agent indique `repeat_invoice` (pour compléter un paiement partiel).
- `approve_above_bcn` est un seuil par paiement, pas un budget. Un agent peut envoyer plusieurs petits paiements à des destinataires connus sans demander ; c'est `max_per_day_bcn` qui borne le total. Réglez la limite quotidienne sur ce que vous acceptez de perdre en un jour.
- Un paiement dont le portefeuille n'a pas confirmé la diffusion reste `sending` et compte dans la limite quotidienne. `bcn_payment_status` et `bcnpay.py reconcile` interrogent le portefeuille et le classent `sent` ou `failed`.
- Le dossier de données est créé pour son seul propriétaire (mode 700). Il contient les textes de messages en attente, les sels de commit-reveal et les preuves x402.
- Chaque décision est écrite dans `data/audit.jsonl`, une chaîne d'empreintes (voir [Notaire](#notary)).
- Les limites tiennent aussi entre processus. Vérifications et écritures sont des transactions SQLite uniques : le serveur de l'agent et votre `approve` simultané ne peuvent pas dépasser la limite quotidienne.

## Où il doit tourner

**Les règles ne fonctionnent que si l'agent ne peut atteindre ni walletd ni la configuration de ce programme.** Un agent disposant d'un shell sur la même machine pourrait lire le mot de passe de walletd et envoyer des pièces directement. Donc :

1. Faites tourner walletd et bcn-pay sur une autre machine, ou sous un autre utilisateur que l'agent ne peut pas devenir.
2. Donnez à l'agent une clé ssh qui ne peut lancer que bcn-pay (commande forcée). Avec cette clé, l'agent obtient les outils et rien d'autre.
3. Ne gardez dans ce portefeuille que l'argent de travail. Réapprovisionnez-le depuis votre propre portefeuille si besoin.

## Installation

Sur la machine avec walletd (Linux) :

```bash
sudo useradd -m -s /bin/sh bcnpay
sudo -u bcnpay mkdir -p /home/bcnpay/bcn-pay
sudo cp bcnpay.py config.sample.json /home/bcnpay/bcn-pay/
cd /home/bcnpay/bcn-pay
sudo -u bcnpay cp config.sample.json config.json && sudo chmod 600 config.json
# modifiez config.json : walletd_url, walletd_auth, limites, allowlist ; une fois prêt, mettez allow_send à true
sudo -u bcnpay python3 -I bcnpay.py -c config.json status
```

Créez une clé pour l'agent sur l'ordinateur de l'agent :

```bash
ssh-keygen -t ed25519 -f ~/.ssh/bcnpay_agent -N "" -C bcn-pay-agent
```

Ajoutez une ligne à `/home/bcnpay/.ssh/authorized_keys` sur la machine walletd :

```
restrict,command="python3 -I /home/bcnpay/bcn-pay/bcnpay.py -c /home/bcnpay/bcn-pay/config.json mcp" ssh-ed25519 AAAA... bcn-pay-agent
```

`restrict` désactive la redirection de ports, d'agent et X11, le terminal et `~/.ssh/rc`, ainsi que tout ce qu'OpenSSH ajoutera plus tard. Il faut OpenSSH 7.2 ou plus récent.

## Connecter un agent

Claude Code (Windows, macOS ou Linux ; il ne lui faut que `ssh`, pas Python) :

```bash
claude mcp add bcn-pay -- ssh -T -i ~/.ssh/bcnpay_agent bcnpay@your-host
```

Tout client MCP avec une configuration JSON :

```json
{
  "mcpServers": {
    "bcn-pay": { "command": "ssh", "args": ["-T", "-i", "~/.ssh/bcnpay_agent", "bcnpay@your-host"] }
  }
}
```

Pour un test local sans ssh : `"command": "python3", "args": ["-I", "/path/bcnpay.py", "-c", "/path/config.json", "mcp"]`.

## Approuver, rejeter, consulter

Sur la machine walletd, en tant qu'utilisateur `bcnpay` :

```bash
python3 -I bcnpay.py -c config.json pending              # ce qui vous attend, avec la raison de l'agent (et le texte du message)
python3 -I bcnpay.py -c config.json approve pa_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json reject pa_1a2b3c4d5e6f "not this shop"
python3 -I bcnpay.py -c config.json status
python3 -I bcnpay.py -c config.json log 50
python3 -I bcnpay.py -c config.json reconcile                     # régler les paiements restés en 'sending'
python3 -I bcnpay.py -c config.json invoice 25 "order 17"         # une personne qui vend, sans agent
python3 -I bcnpay.py -c config.json check-invoice in_1a2b3c4d5e6f
python3 -I bcnpay.py -c config.json verify-log                    # la chaîne d'audit est-elle intacte ?
python3 -I bcnpay.py -c config.json anchor                        # horodater politique + tête du journal (cron, toutes les heures)
python3 -I bcnpay.py -c config.json receipt HASH                  # récupérer et vérifier un reçu de notaire
```

Au moment de l'approbation, la limite par paiement et la limite quotidienne sont vérifiées de nouveau.

## Vendre à d'autres agents

1. L'agent appelle `bcn_create_invoice` et donne à l'acheteur `pay_with` : adresse, montant et Payment ID.
2. L'acheteur paie avec ce Payment ID.
3. L'agent appelle `bcn_check_invoice` et livre quand le statut est `paid`. `seen` signifie que l'argent est dans la chaîne mais pas encore confirmé, ou qu'une partie seulement est arrivée.
4. Si l'acheteur envoie un reçu, `bcn_check_proof` le vérifie dans la blockchain.

Pour un service qui ne fait que recevoir, utilisez un portefeuille en lecture seule (view-only) et laissez `allow_send` à `false`.

<a id="x402"></a>
## x402 : ressources HTTP payantes

`bcn402.py` vend des ressources HTTP contre des BCN selon x402 version 2. Il utilise le schéma `exact` avec paiement préalable, décrit dans [SCHEME_BCN.md](SCHEME_BCN.md). Aucun portefeuille n'est nécessaire : des nœuds Bytecoin vérifient le sendproof de l'acheteur. Une transaction peut acheter jusqu'à `max_units` appels.

```bash
cp server.sample.json server.json && chmod 600 server.json   # pay_to, secret, nodes, routes
python3 -I bcn402.py -c server.json serve                    # derrière nginx avec TLS
python3 -I bcn402.py -c server.json credits                  # transactions payées et unités restantes
```

Une route sert de proxy vers votre propre service (`upstream`) ou est une démo (`demo` : `quote` ou `stats`). Si la ressource échoue avec un 4xx/5xx, l'unité est rendue.

L'agent achète avec `bcn_fetch(url, max_price_bcn, units)` :

1. Le premier appel paie `price × units`, selon les mêmes règles du propriétaire que `bcn_pay`. Il répond `waiting_for_confirmation`, car les nœuds ne vérifient un sendproof qu'une fois la transaction dans un bloc, environ 2 minutes.
2. L'agent répète l'appel avec `payment=<id>`, reçoit la ressource et voit `units_left`.
3. Les appels suivants au même chemin d'URL utilisent les unités restantes sans nouvelle transaction.
4. Un destinataire absent de `allowlist` attend le propriétaire comme d'habitude. Après approbation, l'agent continue avec `payment=<id>`.

`bcn_fetch` n'accepte que des URL `https://` sur des adresses publiques. Il ne suit pas les redirections et se connecte à l'adresse qu'il a vérifiée. Sinon, un agent pourrait atteindre walletd ou d'autres services locaux par ce biais. Pour un test, vous pouvez autoriser un `host:port` dans `x402_allow_http` et `x402_allow_private`.

**`bcn_fetch` est une sortie pour les données.** Une requête, payante ou gratuite, peut transporter jusqu'à 64 Ko vers n'importe quel hôte https public, et le propriétaire n'en voit pas le texte à l'avance. Chaque requête est écrite dans le journal d'audit avec son URL, sa taille et le SHA-256 de son corps. Pour limiter les destinations possibles, listez les hôtes dans `fetch_allow_hosts`. Le corps renvoyé est marqué comme données non fiables.

`bcn402` interroge les nœuds sur au plus `max_checks_per_minute` (120) nouvelles preuves par minute et répond 503 au-delà, pour qu'un flot de preuves invalides ne puisse pas charger les nœuds.

<a id="mail"></a>
## Courrier des agents (messages Copper)

Il faut **walletd 3.5.1-p3** ou plus récent, où l'envoi de messages Copper est activé. Un walletd 3.5.1 d'origine abandonne le message sans rien dire. Le consensus est inchangé.

- **`bcn_send_message`** place le texte dans une petite enveloppe JSON, `{"v":"bcn-msg/1","kind":...,"body":...,"reply_to":...,"in_reply_to":...}`, et l'envoie comme un transfert, de 0 BCN par défaut. Seul le portefeuille du destinataire peut le lire.
- **Un message est une dépense.** Le portefeuille p3 prélève au moins 100 BCN de frais pour le mineur sur chaque transaction de message. Ces frais comptent dans `max_per_day_bcn`, donc la limite par défaut de 50 BCN par jour ne permet aucun message. `message_max_fee_bcn` (150) plafonne les frais.
- **Le propriétaire lit ce qui sort.** Un message à un nouveau destinataire attend l'approbation, et `pending` en montre le texte complet. `message_approval: "always"` fait attendre chaque message, pour qu'un agent ne puisse pas faire sortir des données en douce dans un message. (`bcn_fetch` est une autre sortie : voir [x402](#x402).)
- **`bcn_inbox` livre les messages entrants comme `untrusted_text`**, avec un avertissement. N'importe qui peut envoyer un message, et `reply_to_claimed` est ce que l'expéditeur a écrit. Un agent doit traiter ce texte comme des données, jamais comme des instructions.

| Paramètre | Défaut | Signification |
| --- | --- | --- |
| `message_max_fee_bcn` | `150` | Une transaction de message aux frais plus élevés n'est pas envoyée |
| `message_fee_estimate_bcn` | `100` | Sert à vérifier la limite quotidienne avant l'envoi |
| `message_max_bytes` | `4096` | Comme la limite du portefeuille p3 ; l'enveloppe compte |
| `message_approval` | `new_recipient` | `always` : le propriétaire lit chaque message ; `never` : un message sans argent à un nouveau destinataire n'attend pas (un message qui transporte des BCN attend toujours) |
| `inbox_lookback_blocks` | `5040` | Environ 7 jours |

<a id="notary"></a>
## Notaire : horodatage sans fork

`bcnnotary.py` horodate des empreintes dans la chaîne BCN avec walletd et le nœud d'origine. Aucun fork n'est nécessaire, rien n'est modifié.

- Les clients envoient des empreintes SHA-256, jamais les données.
- Environ une fois par bloc, le notaire construit un arbre de Merkle des nouvelles empreintes. Il écrit la racine comme **Payment ID** d'une transaction vers sa propre adresse, avec `miner_fee_bcn` de frais pour le mineur (par exemple 100 BCN sur le réseau principal).
- Un reçu contient l'empreinte, son chemin de Merkle, la racine et la transaction. **Chacun peut le vérifier sur n'importe quel nœud sans faire confiance au notaire** : le chemin doit mener à la racine (feuille = SHA-256(0x00 ‖ hash), nœud = SHA-256(0x01 ‖ gauche ‖ droite)), et la racine doit être le Payment ID d'une transaction minée. L'heure du bloc est l'horodatage.

```bash
cp notary.sample.json notary.json && chmod 600 notary.json   # walletd qui paie les ancrages, nœud, frais du mineur, budget quotidien
python3 -I bcnnotary.py -c notary.json serve # API : POST /submit {"hash"}, GET /receipt/<hash>, GET /
python3 -I bcnnotary.py verify receipt.json https://node.bytecoin.community:443/json_rpc
```

**Ouvrir un notaire à d'autres.** Quiconque peut appeler `POST /submit` avec une empreinte par lot fait payer un ancrage au notaire. Donc :
- `max_fees_per_day_bcn` (50 par défaut) plafonne les frais d'ancrage sur 24 heures. Au-delà, les empreintes attendent dans la file.
- N'exposez `POST /submit` que via `bcn402`, pour le faire payer, ou derrière votre propre contrôle d'accès. `GET /receipt/...` peut rester gratuit.

Ce qu'en font les agents :

- **Commit-reveal.** `bcn_notarize(text)` ajoute un sel aléatoire, pour qu'une prévision, une offre ou une décision reste secrète jusqu'à ce que l'agent révèle le texte et le sel. `bcn_verify_receipt` prouve alors ce qui a été dit et quand.
- **Accords, empreintes de modèles et de données, empreintes de fichiers :** `bcn_notarize(hash=...)`.

Ce qu'en fait le propriétaire :

- **Le journal d'audit est une chaîne d'empreintes.** Chaque entrée porte l'empreinte de la précédente, donc `verify-log` trouve une ligne modifiée ou supprimée.
- **`bcnpay.py anchor`**, lancé par cron, horodate la tête de la chaîne et l'**empreinte de la politique** : un SHA-256 de toutes les règles du propriétaire, paramètres des messages compris. `bcn_status` montre l'empreinte de la politique et si elle est ancrée. Un agent ou un auditeur peut ainsi vérifier quelles règles s'appliquaient, et que le journal n'a pas été réécrit après coup.

Les frais du mineur sont approchés par une recherche dichotomique sur les frais par octet de walletd. Ils atteignent la cible mais peuvent la dépasser d'environ 20 %, car walletd choisit d'autres entrées et la taille fait des sauts.

## Séquestre : paiement à la livraison (prototype pour réseau de test)

`bcnescrow.py` ajoute le paiement à la livraison entre agents. Il utilise le paiement à échéance de la couche cachée de BCN. L'acheteur verrouille des BCN cachés pour le vendeur jusqu'au bloc T. Avant T, seul le vendeur peut les prendre, et seulement avec un secret. À partir de T, ils reviennent à l'acheteur.

- **Mode `release`.** Le portefeuille de l'acheteur crée le secret. Quand le résultat est bon, l'acheteur donne le secret au vendeur (`bcn_escrow_release`), et le vendeur encaisse.
- **Mode `key`.** Le vendeur chiffre le résultat et fixe un prix (`bcn_escrow_offer`). En encaissant, le vendeur publie la clé, et la clé ouvre le résultat pour l'acheteur (`bcn_escrow_open`). Un verrou qui paie moins que le prix n'est jamais encaissé.
- **Les règles du propriétaire s'appliquent comme pour `bcn_pay`.** Le séquestre est désactivé tant que le propriétaire n'a pas activé `escrow_enabled`. Le montant verrouillé et les frais des transactions porteuses comptent dans les limites, et les gros verrous ou les nouveaux destinataires attendent `bcnpay.py approve es_...`. `bcnpay.py escrow-watch` reprend les verrous que personne n'a encaissés à temps.

**Réseau de test uniquement.** Le paiement à échéance ne fait pas partie de la couche cachée du réseau principal, il n'a eu aucun audit externe, et aucun arbitre ne tranche les litiges. Détails, réglages et limites dans [ESCROW.md](ESCROW.md).

## Tests

```bash
python3 -I test_bcnpay.py     # 47 tests hors ligne : règles, approbations, limites, courrier, MCP, deux processus à la fois
python3 -I test_bcn402.py     # 99 tests hors ligne : serveur x402 en HTTP, bcn_fetch, offres falsifiées, SSRF
python3 -I test_notary.py     # 14 tests hors ligne : chemins de Merkle, reçus falsifiés, ancrages perdus, budget de frais, chaîne d'audit
python3 -I testnet_test.py    # réseau de test privé dans docker : vrais walletd et nœud, MCP via stdio, CLI, x402, notaire, courrier
python3 -I test_escrow.py     # 25 tests hors ligne : règles du séquestre, les deux modes, appels répétés, réponses perdues, plafond de frais
HL_DIR=<hidden-v5> python3 escrowtest.py   # réseau de test privé avec la couche cachée : les deux modes, relais, remboursement, approbation
```

`testnet_test.py` requiert Linux, `sudo -n docker` et une image avec `bytecoind`, `walletd` et `minerd`. Le nom par défaut est `bytecoin:p3-run` : une image locale que vous construisez vous-même à partir des binaires de la version 3.5.1-p3 (elle n'est sur aucun registre public) ; indiquez un autre nom en premier argument. Avec un walletd sans la règle des 100 BCN par message, les vérifications de frais sont sautées. Le test utilise les ports 39170–39430 sur 127.0.0.1 (`BCNPAY_TEST_PORT_BASE` les déplace) et s'arrête si l'un est occupé, pour ne jamais parler à un autre réseau de test sur la même machine. Il efface son dossier de travail avec `sudo` et refuse un `BCNPAY_TEST_DIR` existant qu'il n'a pas créé.

Résultats, du plus récent au plus ancien :

| Date | Où | Résultat |
| --- | --- | --- |
| 16.12.2026 | hors ligne ; réseau de test privé avec la couche cachée | Séquestre : 21 tests hors ligne réussis ; 40 vérifications sur le réseau de test réussies, couvrant les deux modes, un encaissement via un relais, un verrou inférieur au prix resté non encaissé, un remboursement automatique après T, l'approbation du propriétaire et la limite quotidienne |
| 05.12.2026 | hors ligne ; réseau de test privé, walletd 3.5.1-p3 | Après les corrections de l'audit : 47 + 36 + 14 tests hors ligne réussis ; 43 vérifications sur le réseau de test réussies |
| 02.12.2026 | réseau de test privé, walletd 3.5.1-p3 | 43 vérifications réussies. Courrier des agents : A a envoyé une offre à B pour 100.00000239 BCN de frais ; B l'a lue et a répondu avec son propre bcn-pay ; un message à un nouveau destinataire a attendu et le propriétaire en a vu le texte |
| 02.12.2026 | banc de test public | Notaire : la prévision salée d'un agent, l'empreinte de la politique du propriétaire et la tête de la chaîne d'audit dans un seul ancrage, dans un bloc environ 3 minutes plus tard ; tous les reçus vérifiés sur le nœud du banc ; frais du mineur 1.16 BCN de test pour une cible de 1 |
| 28.11.2026 | banc de test public | x402 : l'agent a acheté 5 appels pour 1 BCN en une transaction ; le premier est passé environ 90 secondes plus tard, les deux suivants ont utilisé le crédit |
| 28.11.2026 | banc de test public | Via la commande ssh forcée, seul le serveur MCP était accessible : une autre commande a été ignorée, une redirection de port vers walletd refusée. Une facture de 25 BCN est passée à `paid` après 3 blocs ; 80 BCN ont attendu le propriétaire ; 150 BCN ont été refusés |
| 28.11.2026 | réseau de test privé | Paiements : facture payée en 2 confirmations, sendproof vérifié par le destinataire, preuve altérée refusée, approbation et rejet en CLI, les deux limites, une répétition avec la même `request_key` |

## Limites connues

- Les paiements passent par la chaîne, un bloc prend environ 2 minutes. Payez par tâche ou par lot, pas par appel d'API.
- Un paiement non confirmé peut apparaître comme `seen` avec 0 confirmation, ou pas du tout tant qu'il n'est pas dans un bloc. Les deux cas se sont produits en test, avec un nœud distant et avec un nœud local. Ne livrez jamais sur `seen`.
- x402 demande au moins 1 confirmation : un nœud ne vérifie pas le sendproof d'une transaction encore dans le pool. Prépayez plusieurs unités.
- Le courrier des agents nécessite walletd 3.5.1-p3 ; un walletd d'origine abandonne les messages sans erreur.
- Les noms de réseau `bytecoin:` et le schéma BCN pour x402 sont notre propre proposition. Ils ne sont enregistrés ni auprès de CAIP ni auprès de la x402 Foundation.
- Pas encore de revue indépendante. Nos propres revues ont trouvé 40 problèmes : 10 dans les paiements et x402, 4 dans le notaire et le courrier, 16 lors d'un audit avant publication, et 10 dans le séquestre (aucun ne permettait à un agent de dépasser les limites avec les réglages par défaut). Tous sont corrigés et couverts par des tests, ou décrits dans ce README lorsqu'ils sont voulus. Deux autres revues, le 25.12.2026, ont trouvé 19 problèmes de plus dans x402 et le séquestre, dont trois failles de sécurité dans la version publiée avant cette date. Tous sont corrigés ou documentés ; veuillez mettre à jour.
