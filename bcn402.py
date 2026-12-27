#!/usr/bin/env python3
"""bcn402: sell HTTP resources for Bytecoin (BCN) under x402 version 2, scheme `exact`, upfront flow.

The buyer pays with an ordinary BCN transaction and proves it with a sendproof. This server checks the proof on
Bytecoin nodes, so it needs no wallet and no keys. One payment can buy up to `max_units` calls. Spec: SCHEME_BCN.md.

With `view_wallet_url` it also takes the common x402 method `transaction-proof`: one payment buys one call, and a
view-only walletd recognises the payment. Spec: SCHEME_BCN_TRANSACTION_PROOF.md.

  bcn402.py -c server.json serve       HTTP server (put it behind nginx with TLS)
  bcn402.py -c server.json credits     paid transactions and the units left

Python 3.8+, standard library only.

Copyright (C) 2026 Bytecoin Community. License: LGPL-3.0 (see LICENSE and COPYING).
"""
import base64, contextlib, hashlib, hmac, json, os, random, re, secrets, sqlite3, sys, threading, time
import urllib.error, urllib.parse, urllib.request
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = "0.1.0"
ATOMIC = 10 ** 8
HEX64 = re.compile(r"^[0-9a-f]{64}$")
NETWORKS = ("bytecoin:mainnet", "bytecoin:testnet")
CALL_ID = re.compile(r"^[A-Za-z0-9_-]{16,128}$")      # x402 extension payment-identifier
CALL_ID_SCHEMA = {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object",
                  "properties": {"required": {"type": "boolean"},
                                 "id": {"type": "string", "minLength": 16, "maxLength": 128}},
                  "required": ["required"]}
TP = "transaction-proof"
TP_ERR = "invalid_exact_transaction_proof_"
# check_sendproof: -201 the node cannot read the proof; -203 it reads it, but the proof was altered or is not for this
# transaction. Told apart for the buyer: the first is a damaged copy, the second is never accepted.
PROOF_ERR = {-201: "invalid_exact_bcn_payload_proof_unreadable", -203: "invalid_exact_bcn_payload_proof_mismatch"}
# The node accepts the proof, nothing in it was changed, but it proves a payment that is not for this offer.
PROOF_OTHER = "invalid_exact_bcn_payload_proof_not_for_offer"
OTHER_ID = "another Payment ID than this offer's"
TP_DOMAIN = "x402:exact:transaction-proof:"
TP_REQUEST = ("requestBindingProfile", "requestBindingParams", "requestHash")
TX_VERSION = 4              # Amethyst. In older transactions, which the chain still accepts, the payer can repeat an output
                            # key: every copy looks like a payment, but the seller can spend only one of them

DEFAULTS = {
    "listen": "127.0.0.1:29400",
    "public_url": "",               # how buyers reach this server, e.g. https://api.example.org (resource.url)
    "network": "bytecoin:testnet",
    "pay_to": "",
    "secret": "",                   # 64 hex characters; signs offers so no state is kept for unpaid ones
    "nodes": [],                    # node JSON-RPC URLs; run by different people on the main network
    "quorum": 1,
    "min_confirmations": 1,
    "nonce_ttl_hours": 48,          # how long an offer stays payable (room for a person's approval)
    "settle_grace_minutes": 60,     # a payment made just before the deadline may still be in the pool then
    "data_dir": "bcn402-data",
    "max_checks_per_minute": 120,   # proofs sent to the nodes per minute, all buyers together; above it: HTTP 503.
                                    # transaction-proof has its own count, see _tp_budget
    "replay_hours": 24,             # keep a paid reply this long, for a buyer who lost it and asks again with the same
                                    # payment-identifier; 0 turns that off
    # x402 method transaction-proof; off while view_wallet_url is empty
    "view_wallet_url": "",          # JSON-RPC of a walletd that runs a VIEW-ONLY export of the pay_to wallet
    "view_wallet_auth": "",         # "user:password" of that walletd, if it has one
    "proof_max_age_seconds": 7200,  # how long after its block a payment can be presented
    "max_offer_bytes": 3000,        # a longer PAYMENT-REQUIRED header (an address with a long query) goes out without the
                                    # transaction-proof offer: nginx answers 502 if the headers do not fit into its
                                    # proxy_buffer_size, 4 KB by default. Raise both together
    "routes": {},                   # "/path": {"price_bcn", "description", "mime", "max_units", "upstream" | "demo",
                                    #           "charge_errors": true to charge for upstream 4xx answers too,
                                    #           "bind_request": false to let a transaction-proof payment buy any request
                                    #           at the same price, not only the one it was made for}
}

QUOTES = [
    "A payment you can prove is worth more than a promise you can repeat.",
    "Small blocks, long memory: every BCN block since 2012 is still there to check.",
    "An agent should spend like a careful intern: within budget, with receipts, and asking before anything big.",
    "Privacy for the payer, proof for the payee.",
    "The cheapest audit is the one written into the transaction.",
]


def atomic(value):
    d = Decimal(str(value))
    if not d.is_finite() or d <= 0 or d.as_tuple().exponent < -8:
        raise ValueError(f"bad BCN amount {value!r}")
    return int(d * ATOMIC)


def b64json(obj):
    return base64.b64encode(json.dumps(obj, separators=(",", ":")).encode()).decode()


def unb64json(text):
    return json.loads(base64.b64decode(text.strip(), validate=True))


class Pay402(Exception):
    """Payment not accepted: HTTP status, x402 error code, optional SettlementResponse, optional Retry-After."""

    def __init__(self, status, error, settlement=None, retry_after=None):
        super().__init__(error)
        self.status, self.error, self.settlement, self.retry_after = status, error, settlement, retry_after


class NodeError(Exception):
    pass


def jcs(obj):
    """RFC 8785 for what is hashed here: objects and lists of ASCII strings."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("ascii")


def http1_hash(method, url, body, content_type):
    """requestHash of the profile http:1. Content-Type is the only header a paid resource gets from the buyer."""
    value = b"\x00" if content_type is None else b"\x01" + content_type.strip().encode("ascii")
    return hashlib.sha256(jcs({
        "domain": TP_DOMAIN + "http:1", "method": method, "url": url, "bodyHash": hashlib.sha256(body).hexdigest(),
        "headers": [{"name": "content-type", "valueHash": hashlib.sha256(value).hexdigest()}]})).hexdigest()


def commitment(network, amount, pay_to, request_hash, secret):
    """What the buyer puts into the Payment ID in the mode `commitment`; `secret` is 32 bytes."""
    return hashlib.sha256(jcs({"domain": TP_DOMAIN + "commit:1", "network": network, "asset": "BCN",
                               "amount": str(amount), "payTo": pay_to, "requestHash": request_hash}) + secret).hexdigest()


def node_call(url, method, params, timeout=30, auth=""):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(url, body, {"Content-Type": "application/json"})
    if auth:
        req.add_header("Authorization", "Basic " + base64.b64encode(auth.encode()).decode())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except (OSError, ValueError) as e:
        raise NodeError(f"{url}: {e.__class__.__name__}")


class Paywall:
    def __init__(self, cfg, clock=time.time, node=node_call, wallet=None):
        c = dict(DEFAULTS)
        c.update(cfg)
        if c["network"] not in NETWORKS:
            raise ValueError("network must be bytecoin:mainnet or bytecoin:testnet")
        if not re.match(r"^[0-9a-fA-F]{64}$", c["secret"] or ""):
            raise ValueError("secret must be 64 hex characters (python3 -c 'import secrets; print(secrets.token_hex(32))')")
        if not c["pay_to"] or not c["nodes"] or not 1 <= int(c["quorum"]) <= len(c["nodes"]):
            raise ValueError("pay_to, nodes and 1 <= quorum <= len(nodes) are required")
        if int(c["min_confirmations"]) < 1:
            raise ValueError("min_confirmations must be at least 1: nodes check proofs only for mined transactions")
        self.cfg, self.now, self.node = c, clock, node
        self.key = bytes.fromhex(c["secret"])
        self.routes = {}
        for path, r in c["routes"].items():
            self.routes[path] = dict(r, price=atomic(r["price_bcn"]), max_units=int(r.get("max_units", 1)),
                                     min_conf=max(int(c["min_confirmations"]), int(r.get("min_confirmations", 1))))
        self.wallet = wallet or (lambda method, params, timeout=30: node_call(c["view_wallet_url"], method, params,
                                                                             timeout, c["view_wallet_auth"]))
        self.tp, self.tp_age, self.tp_state = bool(c["view_wallet_url"]), int(c["proof_max_age_seconds"]), None
        if self.tp:
            if not re.match(r"^https?://[^/?#@\s]+(/[^?#\s]*)?$", c["public_url"]):
                raise ValueError("transaction-proof needs public_url: buyers bind their payment to the full address")
            # a block takes about 2 minutes; a buyer must have time to reach the confirmations and present the proof
            need = 600 + 240 * max([int(c["min_confirmations"])] + [r["min_conf"] for r in self.routes.values()])
            if self.tp_age < need:
                raise ValueError(f"proof_max_age_seconds must be at least {need} with these confirmations")
        self.checks = []                                # times of recent node checks, for max_checks_per_minute
        self.tp_checks, self.tp_strange = [], []        # the same for transaction-proof: (time, transaction)
        os.makedirs(c["data_dir"], mode=0o700, exist_ok=True)   # paid credits: not for other users of the machine
        self.db = sqlite3.connect(os.path.join(c["data_dir"], "bcn402.sqlite"), timeout=60, isolation_level=None,
                                  check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("CREATE TABLE IF NOT EXISTS credits (tx TEXT PRIMARY KEY, nonce TEXT NOT NULL, route TEXT NOT NULL, "
                        "amount INTEGER NOT NULL, units INTEGER NOT NULL, remaining INTEGER NOT NULL, created REAL NOT NULL, "
                        "last_used REAL)")
        # one row per paid call that carried a payment-identifier; status NULL while the call is still running
        self.db.execute("CREATE TABLE IF NOT EXISTS replies (tx TEXT NOT NULL, call_id TEXT NOT NULL, request TEXT NOT NULL, "
                        "status INTEGER, ctype TEXT, body BLOB, created REAL NOT NULL, PRIMARY KEY (tx, call_id))")
        self.lock = threading.RLock()

    @contextlib.contextmanager
    def tx(self):
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            self.db.execute("COMMIT")

    # -- offers

    def resource(self, path):
        r = self.routes[path]
        return {"url": self.cfg["public_url"].rstrip("/") + path, "description": r.get("description", ""),
                "mimeType": r.get("mime", "application/json")}

    def _nonce(self, network, pay_to, amount, url, issued, salt, max_units, min_conf):
        msg = f"bcn-x402-v1|{network}|{pay_to}|{amount}|{url}|{issued}|{salt}|{max_units}|{min_conf}"
        return hmac.new(self.key, msg.encode(), hashlib.sha256).hexdigest()

    def offer(self, path):
        r, url = self.routes[path], self.resource(path)["url"]
        issued, salt = int(self.now()), secrets.token_hex(16)
        return {"scheme": "exact", "network": self.cfg["network"], "amount": str(r["price"]), "asset": "BCN",
                "payTo": self.cfg["pay_to"], "maxTimeoutSeconds": int(float(self.cfg["nonce_ttl_hours"]) * 3600),
                "extra": {"paymentFlow": "upfront", "issued": issued, "salt": salt, "maxUnits": r["max_units"],
                          "minConfirmations": r["min_conf"],
                          "nonce": self._nonce(self.cfg["network"], self.cfg["pay_to"], r["price"], url, issued, salt,
                                               r["max_units"], r["min_conf"])}}

    def tp_offer(self, path, bound=None):
        """The transaction-proof offer. `bound` is the http:1 hash of the request it is made for."""
        r = self.routes[path]
        extra = {"assetTransferMethod": TP, "paymentFlow": "upfront", "bindingMode": "commitment",
                 "minConfirmations": r["min_conf"]}
        if r.get("bind_request", True):
            if bound is None:
                raise ValueError("this route binds the request")
            extra.update(requestBindingProfile="http:1", requestBindingParams={"headers": ["content-type"]},
                         requestHash=bound)
        return {"scheme": "exact", "network": self.cfg["network"], "amount": str(r["price"]), "asset": "BCN",
                "payTo": self.cfg["pay_to"], "maxTimeoutSeconds": self.tp_age, "extra": extra}

    def tp_kind(self):
        """What a facilitator lists in /supported for this method."""
        return {"x402Version": 2, "scheme": "exact", "network": self.cfg["network"],
                "extra": {TP: {"bindingModes": ["commitment"], "maxTimeoutSeconds": self.tp_age}}}

    def _wallet(self, method, params, timeout=30):
        r = self.wallet(method, params, timeout=timeout)
        if not isinstance(r, dict) or not isinstance(r.get("result"), dict):
            err = r.get("error") if isinstance(r, dict) else None
            raise NodeError(f"view wallet: {method}: {json.dumps(err)[:200]}")
        return r["result"]

    def tp_problem(self):
        """Why transaction-proof cannot be offered right now, or ''. A payment cannot be undone, so it is offered only
        while the wallet that must recognise it is up, in sync, view-only and the owner of pay_to."""
        try:
            info = self._wallet("get_wallet_info", {}, 5)
            if info.get("view_only") is not True:
                return "the wallet behind view_wallet_url can spend: run a view-only export of it here"
            if {"main": "bytecoin:mainnet", "test": "bytecoin:testnet"}.get(info.get("net")) != self.cfg["network"]:
                return f"the view wallet is on the network {info.get('net')!r}"
            self._wallet("get_balance", {"address": self.cfg["pay_to"]}, 5)
            s = self._wallet("get_status", {}, 5)
            if int(s["top_known_block_height"]) - int(s["top_block_height"]) > 3:
                return "the view wallet is not in sync yet"
            return ""
        except (NodeError, KeyError, TypeError, ValueError) as e:
            return f"the view wallet does not answer as expected: {e}"

    def tp_ready(self):
        if not self.tp:
            return False
        old = self.tp_state
        if old is None or time.monotonic() - old[0] > 15:
            new = (time.monotonic(), self.tp_problem())
            if old is None or old[1] != new[1]:
                print(f"bcn402: transaction-proof is {'off: ' + new[1] if new[1] else 'on'}", file=sys.stderr)
            self.tp_state = old = new
        return not old[1]

    def payment_required(self, path, error, url=None, bound=None):
        """`url`: the full address asked for, with its query; `bound`: http1_hash of this request."""
        res = self.resource(path)
        pr = {"x402Version": 2, "error": error, "resource": res, "accepts": [self.offer(path)],
              "extensions": {"payment-identifier": {"info": {"required": False}, "schema": CALL_ID_SCHEMA}}
              if float(self.cfg["replay_hours"]) > 0 else {}}
        if (bound or not self.routes[path].get("bind_request", True)) and self.tp_ready():
            # the bound address must be the one in the 402
            both = dict(pr, resource=dict(res, url=url or res["url"]), accepts=pr["accepts"] + [self.tp_offer(path, bound)])
            if len(b64json(both)) <= int(self.cfg["max_offer_bytes"]):
                return both
        return pr

    # -- settling

    @staticmethod
    def _call_id(p):
        call = (((p.get("extensions") or {}).get("payment-identifier") or {}).get("info") or {}).get("id")
        if call is not None and not CALL_ID.match(call):
            raise ValueError("bad payment-identifier")
        return call

    def settle(self, path, header, request="", bound=None):
        """PAYMENT-SIGNATURE value -> SettlementResponse dict, with one unit consumed. Raises Pay402.
        `request` is a hash of the HTTP request. If the buyer named the call (payment-identifier) and this same call
        was already answered, no unit is consumed and the stored reply is in the result under "_reply"."""
        net = self.cfg["network"]
        try:
            p = unb64json(header)
            acc, pl = p["accepted"], p["payload"]
            tp = self.tp and acc["extra"].get("assetTransferMethod") == TP
        except (ValueError, KeyError, TypeError, AttributeError):
            raise Pay402(400, "invalid_payload")
        if tp:
            return self._settle_tp(path, p, request, bound)
        try:
            tx, proof = str(pl["transaction"]).lower(), str(pl["sendproof"])
            ex = acc["extra"]
            amount, issued, max_units, min_conf = int(acc["amount"]), int(ex["issued"]), int(ex["maxUnits"]), \
                int(ex["minConfirmations"])
            nonce, salt, url = str(ex["nonce"]).lower(), str(ex["salt"]), \
                str(p["resource"]["url"]).split("?")[0]
            call = self._call_id(p) if float(self.cfg["replay_hours"]) > 0 else None
        except (ValueError, KeyError, TypeError, AttributeError):
            raise Pay402(400, "invalid_payload")
        if p.get("x402Version") != 2:
            raise Pay402(402, "invalid_x402_version")
        if acc.get("scheme") != "exact" or acc.get("asset") != "BCN" or ex.get("paymentFlow") != "upfront":
            raise Pay402(402, "unsupported_scheme")
        if acc.get("network") != net:
            raise Pay402(402, "invalid_network")
        if not HEX64.match(tx) or not HEX64.match(nonce) or len(proof) > 20000:
            raise Pay402(400, "invalid_payload")
        expect = self._nonce(net, acc.get("payTo"), amount, url, issued, salt, max_units, min_conf)
        if (acc.get("payTo") != self.cfg["pay_to"] or url != self.resource(path)["url"] or amount < 1
                or not hmac.compare_digest(expect, nonce) or min_conf < 1 or max_units < 1):
            raise Pay402(402, "invalid_payment_requirements")

        used = self._consume(tx, nonce, call, request)
        if used is not None:
            return self._settlement(tx, used, call)
        # the deadline comes from this server's config: maxTimeoutSeconds in the payload is not signed
        ttl = float(self.cfg["nonce_ttl_hours"]) * 3600 + float(self.cfg["settle_grace_minutes"]) * 60
        if self.now() > issued + ttl:
            raise Pay402(402, "invalid_payment_requirements")   # offer expired before it was paid and checked

        paid, conf = self._verify(tx, proof, nonce)
        if conf < min_conf:
            raise Pay402(402, "settlement_pending", {"success": False, "errorReason": "settlement_pending",
                                                    "transaction": tx, "network": net}, retry_after=60)
        units = min(max_units, paid // amount)
        if units < 1:
            raise Pay402(402, "insufficient_funds")
        with self.tx():
            if self.db.execute("SELECT 1 FROM credits WHERE tx = ?", (tx,)).fetchone() is None:
                self.db.execute("INSERT INTO credits (tx, nonce, route, amount, units, remaining, created) "
                                "VALUES (?,?,?,?,?,?,?)", (tx, nonce, path, paid, units, units, self.now()))
        used = self._consume(tx, nonce, call, request)
        if used is None:
            raise Pay402(402, "insufficient_funds")
        return self._settlement(tx, used, call)

    def _settle_tp(self, path, p, request, bound):
        """The parent spec's /settle for the mode `commitment`, in its order. The consumption key is the transaction:
        network and payTo are fixed for this store."""
        def fail(code, retry_after=None):
            return Pay402(402, code, {"success": False, "errorReason": code, "transaction": tx,
                                      "network": self.cfg["network"]}, retry_after=retry_after)

        # 1. structure; the terms come from this server, `accepted` is only compared with them
        try:
            need = self.tp_offer(path, bound)
        except ValueError:
            raise Pay402(500, "request_binding_unavailable")
        acc, pl, tx = p["accepted"], p["payload"], ""
        ex, want = acc["extra"], need["extra"]
        try:
            call = self._call_id(p) if float(self.cfg["replay_hours"]) > 0 else None
        except (ValueError, TypeError, AttributeError):
            raise Pay402(400, "invalid_payload")
        if p.get("x402Version") != 2:
            raise fail("invalid_x402_version")
        if acc.get("scheme") != "exact":
            raise fail("unsupported_scheme")
        if ex.get("paymentFlow") != "upfront":
            raise fail(TP_ERR + "payment_flow")
        if ex.get("bindingMode", "signature") != "commitment":
            raise fail(TP_ERR + "binding_mode")
        if any(acc.get(k) != need[k] for k in ("network", "asset", "amount", "payTo")):
            raise fail(TP_ERR + "requirements_mismatch")
        if any((k in ex) != (k in want) or ex.get(k) != want.get(k) for k in TP_REQUEST):
            raise fail(TP_ERR + "request_mismatch")
        if acc.get("maxTimeoutSeconds") != need["maxTimeoutSeconds"]:
            raise fail(TP_ERR + "max_timeout")
        if not isinstance(pl, dict) or set(pl) != {"transactionId", "secret"} \
                or not all(isinstance(v, str) and HEX64.fullmatch(v) for v in pl.values()):
            raise fail(TP_ERR + "payload")
        tx = pl["transactionId"]
        # 2. the commitment this payment must carry
        expect = commitment(need["network"], need["amount"], need["payTo"], want.get("requestHash", ""),
                            bytes.fromhex(pl["secret"]))

        def claim():
            try:
                used = self._consume(tx, expect, call, request)
            except Pay402 as e:
                code = {"invalid_payload": TP_ERR + "commitment", "duplicate_settlement": "duplicate_settlement"}.get(e.error)
                raise fail(code) if code else e
            return used and self._settlement(tx, used, call)

        # a transaction already recorded: the stored reply, the retry of a failed call, or a duplicate
        done = claim()
        if done:
            return done
        # 3. the transaction, its transfer, its commitment and its age
        self._tp_budget(tx, expect, int(need["amount"]))
        paid, pid, when, conf = self._look_up(tx, fail)
        if paid < 1:
            raise fail(TP_ERR + "transfer_mismatch")
        if paid < int(need["amount"]):
            raise fail(TP_ERR + "insufficient_amount")
        if pid != expect:
            raise fail(TP_ERR + "commitment")

        def in_time():
            return self.now() <= when + self.tp_age + 60
        if not in_time():
            raise fail(TP_ERR + "expired")
        # 4. finality
        if conf < want["minConfirmations"]:
            raise fail("settlement_pending", retry_after=60)
        # 5. the claim: one atomic insert decides between parallel presentations. A row is never deleted, so its
        # retention cannot run out
        with self.tx():
            if not in_time():
                raise fail(TP_ERR + "expired")
            self.db.execute("INSERT OR IGNORE INTO credits (tx, nonce, route, amount, units, remaining, created) "
                            "VALUES (?,?,?,?,1,1,?)", (tx, expect, path, paid, self.now()))
        return claim()

    def _look_up(self, tx, fail):
        """(atomic units paid to pay_to, Payment ID, block time, confirmations). The nodes vouch for the block and the
        Payment ID, the view wallet finds the coins that are ours; both must mean the same block."""
        absent, seen, errors = 0, {}, []
        for url in self.cfg["nodes"]:
            try:
                r = self.node(url, "get_raw_transaction", {"hash": tx})
                if "error" in r:
                    if (r["error"] or {}).get("code") != -5:
                        raise NodeError(f"{url}: {json.dumps(r['error'])[:200]}")
                    absent += 1
                    continue
                t = r["result"]["transaction"]
                if str(t["hash"]).lower() != tx:
                    raise ValueError("another transaction")
                block = str(t.get("block_hash") or "").lower()
                if not block.strip("0"):                # still in the pool
                    absent += 1
                    continue
                facts = (block, int(t["block_height"]), str(t.get("payment_id") or "").lower(), int(t["timestamp"]),
                         self._bad_coins(t, r["result"]))
                top = int(self.node(url, "get_status", {})["result"]["top_block_height"])
                seen.setdefault(facts, []).append((max(0, top - facts[1] + 1), url))
            except NodeError as e:
                errors.append(str(e))
            except (TypeError, ValueError, AttributeError, KeyError):
                errors.append(f"{url}: malformed answer")
        quorum = int(self.cfg["quorum"])
        agreed = [f for f, c in seen.items() if len(c) >= quorum]
        if len(seen) > 1 and len(agreed) != 1:
            raise Pay402(503, "nodes_disagree_or_unreachable")
        if not agreed:
            if absent and absent + sum(map(len, seen.values())) >= quorum:      # unknown, in the pool, or on its way
                raise fail(TP_ERR + "transaction_not_found", retry_after=60)
            print(f"bcn402: tx {tx} could not be checked: {errors}", file=sys.stderr)
            raise Pay402(503, "nodes_disagree_or_unreachable")
        if len(seen) > 1 or errors:
            print(f"bcn402: tx {tx}: {len(seen) - 1} other version(s), failed nodes: {errors}", file=sys.stderr)
        block, height, pid, when, bad = agreed[0]
        if bad:
            print(f"bcn402: tx {tx} pays with {bad}: refused", file=sys.stderr)
            raise fail(TP_ERR + "transfer_mismatch")
        paid, found = 0, False
        try:
            at = self._wallet("get_status", {})
            if int(at["top_block_height"]) < height:
                raise fail("settlement_pending", retry_after=15)                # the wallet has not read this block yet
            got = self._wallet("get_transfers", {"address": self.cfg["pay_to"], "from_height": height - 1,
                                                 "to_height": height, "forward": True})
            for b in got.get("blocks") or []:
                for t in b.get("transactions") or []:
                    if str(t.get("hash", "")).lower() != tx:
                        continue
                    if str(t.get("block_hash", "")).lower() != block or str(t.get("payment_id") or "").lower() != pid:
                        raise NodeError("view wallet: it sees this transaction in another block than the nodes")
                    found = True
                    paid += sum(int(x["amount"]) for x in t.get("transfers") or []
                                if x.get("ours") and x.get("address") == self.cfg["pay_to"] and int(x["amount"]) > 0)
        except (NodeError, TypeError, ValueError, AttributeError, KeyError) as e:
            print(f"bcn402: tx {tx} could not be checked: {e}", file=sys.stderr)
            raise Pay402(503, "nodes_disagree_or_unreachable")
        if not found and not all(self._in_chain(url, at.get("top_block_hash"), height) for _, url in seen[agreed[0]]):
            # "pays nobody here" is final for the buyer, so it must not come from a wallet on another branch
            print(f"bcn402: tx {tx}: the view wallet follows another branch than the nodes", file=sys.stderr)
            raise fail("settlement_pending", retry_after=15)
        return paid, pid, when, min(c for c, _ in seen[agreed[0]])

    def _in_chain(self, url, block, height):
        """Does this node have `block` in its main chain, at `height` or above?"""
        try:
            r = self.node(url, "get_block_header", {"hash": block})["result"]
            return r["orphan_status"] is False and int(r["block_header"]["height"]) >= height
        except (NodeError, TypeError, ValueError, KeyError):
            return False

    @staticmethod
    def _bad_coins(t, result):
        """Why the seller could not freely spend what this transaction pays, or ''. KeyError if the node does not say."""
        if int(t.get("unlock_block_or_timestamp") or t.get("unlock_time") or 0):
            return "time-locked coins"
        if t.get("coinbase"):
            return "a mining reward"
        return "" if int(result["raw_transaction"]["version"]) >= TX_VERSION else "an old transaction with repeatable keys"

    def _consume(self, tx, nonce, call=None, request=""):
        """One unit of a recorded payment, atomically. None if the transaction is unknown. Raises if it is used up
        or was recorded for another offer. A named call that was already answered consumes nothing."""
        with self.tx():
            row = self.db.execute("SELECT * FROM credits WHERE tx = ?", (tx,)).fetchone()
            if row is None:
                return None
            if row["nonce"] != nonce:
                raise Pay402(402, "invalid_payload")             # this transaction paid for another offer
            if call is not None:
                self.db.execute("DELETE FROM replies WHERE status IS NOT NULL AND created < ?",
                                (self.now() - float(self.cfg["replay_hours"]) * 3600,))
                old = self.db.execute("SELECT * FROM replies WHERE tx = ? AND call_id = ?", (tx, call)).fetchone()
                if old is not None:
                    if old["request"] != request:
                        raise Pay402(409, "payment_identifier_conflict")   # the same id for a different request
                    if old["status"] is None:
                        raise Pay402(409, "payment_identifier_in_progress", retry_after=5)
                    return dict(row, reply=(old["status"], old["ctype"], bytes(old["body"])))
            if row["remaining"] < 1:
                # recorded and used up: not "too little". Whoever asks may not be the payer, so nothing else is said
                raise Pay402(402, "duplicate_settlement")
            self.db.execute("UPDATE credits SET remaining = remaining - 1, last_used = ? WHERE tx = ?", (self.now(), tx))
            if call is not None:
                self.db.execute("INSERT INTO replies (tx, call_id, request, created) VALUES (?,?,?,?)",
                                (tx, call, request, self.now()))
            return dict(row, remaining=row["remaining"] - 1)

    def refund_unit(self, tx, call=None):
        """Give a unit back when the resource itself failed after payment. The call may then be tried again."""
        with self.tx():
            self.db.execute("UPDATE credits SET remaining = MIN(units, remaining + 1) WHERE tx = ?", (tx,))
            if call is not None:
                self.db.execute("DELETE FROM replies WHERE tx = ? AND call_id = ?", (tx, call))

    def keep_reply(self, tx, call, status, ctype, body):
        with self.tx():
            self.db.execute("UPDATE replies SET status = ?, ctype = ?, body = ?, created = ? WHERE tx = ? AND call_id = ?",
                            (status, ctype, body, self.now(), tx, call))

    def recover(self):
        """At server start: calls cut off by a crash or restart were never answered, so their units go back."""
        with self.tx():
            cut = self.db.execute("SELECT tx, call_id FROM replies WHERE status IS NULL").fetchall()
            for r in cut:
                self.db.execute("UPDATE credits SET remaining = MIN(units, remaining + 1) WHERE tx = ?", (r["tx"],))
            self.db.execute("DELETE FROM replies WHERE status IS NULL")
        return len(cut)

    def _budget(self):
        """Anyone can make this server ask the nodes: keep that within a budget."""
        with self.lock:
            t = self.now()
            self.checks = [x for x in self.checks if x > t - 60]
            if len(self.checks) >= int(self.cfg["max_checks_per_minute"]):
                raise Pay402(503, "too_many_payment_checks")
            self.checks.append(t)

    def _tp_budget(self, tx, expect, amount):
        """The same for transaction-proof, where anyone can name any transaction. The local view wallet is asked first:
        what looks like a real payment for this offer has a budget that made-up, foreign or old transactions cannot use up
        (they get a quarter of it). This only sorts requests; the decision is made by _look_up."""
        # The wallet is asked before any limit on purpose: a limit in front of it would let a flood of made-up
        # transactions shut out real payments. It is a local call; limit requests per address in nginx (limit_req).
        real = False
        try:
            r = self.wallet("get_transaction", {"hash": tx}, timeout=10)
            t = r["result"]["transaction"]
            paid = sum(int(x["amount"]) for x in t.get("transfers") or []
                       if x.get("ours") and x.get("address") == self.cfg["pay_to"] and int(x["amount"]) > 0)
            real = (str(t.get("payment_id") or "").lower() == expect and paid >= amount
                    and self.now() <= int(t["timestamp"]) + self.tp_age + 60)
        except (NodeError, TypeError, ValueError, AttributeError, KeyError):
            pass                                        # unknown to the wallet, or the wallet is behind or down
        top = int(self.cfg["max_checks_per_minute"])
        with self.lock:
            now = self.now()
            self.tp_checks = [x for x in self.tp_checks if x[0] > now - 60]
            self.tp_strange = [x for x in self.tp_strange if x[0] > now - 60]
            log, room = (self.tp_checks, top) if real else (self.tp_strange, max(1, top // 4))
            if len(log) >= room or (real and sum(x[1] == tx for x in log) >= 20):
                raise Pay402(503, "too_many_payment_checks")
            log.append((now, tx))

    def _verify(self, tx, proof, nonce):
        """(amount, confirmations) agreed by `quorum` nodes. Raises Pay402."""
        self._budget()
        answers, pending, errors = [], 0, []
        for url in self.cfg["nodes"]:
            try:
                r = self.node(url, "check_sendproof", {"sendproof": proof})
            except NodeError as e:
                errors.append(str(e))
                continue
            try:
                if "error" in r:
                    if (r["error"] or {}).get("code") == -202:      # not in a block yet
                        pending += 1
                    else:                                           # -201 cannot be read, -203 altered or another's
                        answers.append((PROOF_ERR.get((r["error"] or {}).get("code"), "bad"), None, None))
                    continue
                x = r.get("result") or {}
                ok = (str(x.get("transaction_hash", "")).lower() == tx and x.get("address") == self.cfg["pay_to"]
                      and x.get("message") == nonce)
                # a sendproof is valid also for coins locked for years or sent twice to one key, and does not say so
                bad = ok and self._unspendable(url, tx, nonce)
                # a true proof that is not for this offer: another transaction, recipient, message or Payment ID
                kind = "ok" if ok and not bad else PROOF_OTHER if not ok or bad == OTHER_ID else "bad"
                if bad:
                    print(f"bcn402: tx {tx} pays with {bad}: refused", file=sys.stderr)
                answers.append((kind, int(x.get("amount", 0)), max(0, -int(x.get("depth", 0)))))
            except NodeError as e:
                errors.append(str(e))
            except (TypeError, ValueError, AttributeError, KeyError):   # a node that answers nonsense is a failed node
                errors.append(f"{url}: malformed answer")
        quorum = int(self.cfg["quorum"])
        good = [a for a in answers if a[0] == "ok"]
        bad = len(answers) - len(good)
        if bad >= quorum and not good:
            # a refusal is named only when `quorum` nodes lead to the same one
            for kind in (*PROOF_ERR.values(), PROOF_OTHER):
                if sum(a[0] == kind for a in answers) >= quorum:
                    raise Pay402(402, kind)
            raise Pay402(402, "invalid_payload")
        if len(good) >= quorum and bad < quorum:
            amounts = {a[1] for a in good}
            if len(amounts) != 1:                       # "valid" answers with different amounts: refuse, do not guess
                raise Pay402(503, "nodes_disagree_or_unreachable")
            if bad or errors:
                print(f"bcn402: {bad} node(s) disagreed and {len(errors)} failed on tx {tx}; quorum of {len(good)} "
                      f"accepted it {errors}", file=sys.stderr)
            return amounts.pop(), min(a[2] for a in good)
        if pending >= quorum and len(good) < quorum:
            raise Pay402(402, "settlement_pending", {"success": False, "errorReason": "settlement_pending",
                                                    "transaction": tx, "network": self.cfg["network"]},
                         retry_after=60)
        raise Pay402(503, "nodes_disagree_or_unreachable")

    def _unspendable(self, url, tx, nonce):
        """Why this transaction cannot pay for the offer `nonce`, or ''."""
        r = self.node(url, "get_raw_transaction", {"hash": tx}).get("result") or {}
        t = r.get("transaction") or {}
        if str(t.get("hash", "")).lower() != tx:
            raise NodeError(f"{url}: no transaction data")
        # The message in a sendproof is written by the payer when the proof is made, for any transaction of theirs.
        # Only the Payment ID is fixed in the transaction itself: without this check an old payment to pay_to, made
        # for something else or recorded by another server, could be presented here as a new one.
        if str(t.get("payment_id") or "").lower() != nonce:
            return OTHER_ID
        return self._bad_coins(t, r)

    def _settlement(self, tx, row, call=None):
        """SettlementResponse, plus two private keys for the HTTP handler: _call (the id) and _reply (stored reply)."""
        s = {"success": True, "transaction": tx, "network": self.cfg["network"],
             "amount": str(row["amount"]),
             "extensions": {"bcn-credit": {"units": row["units"], "remaining": row["remaining"]}}}
        if call is not None:
            s["_call"] = call
        if row.get("reply"):
            s["_reply"] = row["reply"]
            s["extensions"]["bcn-credit"]["replayed"] = True
        return s

    def credits(self):
        return [dict(r) for r in self.db.execute("SELECT * FROM credits ORDER BY created DESC LIMIT 200")]

    # -- content

    def content(self, path, method, query, body, headers):
        """(status, content_type, bytes) of the paid resource."""
        r = self.routes[path]
        if r.get("demo") == "quote":
            return 200, "application/json", json.dumps({"quote": random.choice(QUOTES)}).encode()
        if r.get("demo") == "stats":
            s = (self.node(self.cfg["nodes"][0], "get_status", {}).get("result") or {})
            keep = ("top_block_height", "top_block_difficulty", "top_block_timestamp", "transaction_pool_version",
                    "top_block_cumulative_difficulty", "recommended_fee_per_byte")
            return 200, "application/json", json.dumps({k: s.get(k) for k in keep if k in s}).encode()
        up = r.get("upstream")
        if not up:
            return 500, "text/plain", b"route has no content"
        url = up + ("?" + query if query else "")
        req = urllib.request.Request(url, data=body if method == "POST" else None, method=method,
                                     headers={"Content-Type": headers.get("Content-Type", "application/octet-stream")})
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return resp.status, resp.headers.get("Content-Type", "application/octet-stream"), resp.read(16 << 20)
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.headers.get("Content-Type", "text/plain"), e.read(1 << 20)
        except OSError:
            return 502, "text/plain", b"upstream is not reachable"


def make_handler(wall):
    class H(BaseHTTPRequestHandler):
        server_version = "bcn402/" + VERSION
        timeout = 60

        def do_GET(self):
            self.handle_any("GET")

        def do_POST(self):
            self.handle_any("POST")

        def do_HEAD(self):
            """The offer without a body. Never looks at a payment, so a HEAD cannot use up a unit."""
            path = urllib.parse.urlsplit(self.path).path
            if path in wall.routes:
                try:
                    url, bound = self.bound("GET", b"")
                except ValueError:
                    return self.send(400, "text/plain", b"")
                pr = wall.payment_required(path, "PAYMENT-SIGNATURE header is required", url, bound)
                self.send(402, "application/json", json.dumps(pr).encode(), {"PAYMENT-REQUIRED": b64json(pr)})
            else:
                self.send(200 if path == "/" else 404, "application/json", b"")

        def bound(self, method, body):
            """(full address, http:1 hash) of this request. ValueError if the profile cannot describe it."""
            types = self.headers.get_all("Content-Type") or []
            if len(types) > 1:
                raise ValueError("more than one Content-Type")
            u = urllib.parse.urlsplit(self.path)
            target = self.path.split("#")[0] if self.path.startswith("/") else u.path + ("?" + u.query if u.query else "")
            url = wall.cfg["public_url"].rstrip("/") + target
            return url, http1_hash(method, url, body, types[0] if types else None)

        def send(self, status, ctype, body, extra=None):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")        # a cache must never give a paid reply to someone else
            self.send_header("Access-Control-Expose-Headers", "PAYMENT-REQUIRED, PAYMENT-RESPONSE")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def handle_any(self, method):
            u = urllib.parse.urlsplit(self.path)
            if self.headers.get("Transfer-Encoding"):   # not read here: the resource would get an empty body
                return self.send(411, "text/plain", b"send Content-Length")
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = -1
            if n < 0:
                return self.send(400, "text/plain", b"bad Content-Length")
            if n > (1 << 20):
                return self.send(413, "text/plain", b"too large")
            body = self.rfile.read(n) if n else b""
            if u.path == "/" and method == "GET":
                index = {"x402Version": 2, "network": wall.cfg["network"], "payTo": wall.cfg["pay_to"],
                         "resources": [dict(wall.resource(p), price_bcn=r["price_bcn"], maxUnits=r["max_units"])
                                       for p, r in wall.routes.items()]}
                if wall.tp_ready():
                    index["kinds"] = [wall.tp_kind()]
                return self.send(200, "application/json", json.dumps(index, indent=1).encode())
            if u.path not in wall.routes:
                return self.send(404, "text/plain", b"not found")
            try:
                url, bound = self.bound(method, body)
            except ValueError:                          # includes characters outside ASCII, which HTTP does not allow
                return self.send(400, "application/json", b'{"error": "bad address or Content-Type"}')
            sigs = self.headers.get_all("PAYMENT-SIGNATURE") or []
            if len(sigs) > 1:                           # a proxy and this server could each read a different one
                return self.send(400, "application/json", b'{"error": "more than one PAYMENT-SIGNATURE header"}')
            sig = sigs[0] if sigs else ""
            if not sig:
                pr = wall.payment_required(u.path, "PAYMENT-SIGNATURE header is required", url, bound)
                return self.send(402, "application/json", json.dumps(pr).encode(), {"PAYMENT-REQUIRED": b64json(pr)})
            try:
                request = hashlib.sha256(json.dumps([method, u.path, u.query, self.headers.get("Content-Type") or "",
                                                     hashlib.sha256(body).hexdigest()]).encode()).hexdigest()
                st = wall.settle(u.path, sig, request, bound)
            except Pay402 as e:
                if e.status in (409, 503):              # not about the payment: do not ask for a new one
                    return self.send(e.status, "application/json", json.dumps({"error": e.error}).encode(),
                                     {"Retry-After": str(e.retry_after or 30)} if e.status == 503 or e.retry_after else {})
                pr = wall.payment_required(u.path, e.error, url, bound)
                hdr = {"PAYMENT-REQUIRED": b64json(pr)}
                if e.settlement:
                    hdr["PAYMENT-RESPONSE"] = b64json(e.settlement)
                if e.retry_after:
                    hdr["Retry-After"] = str(e.retry_after)
                return self.send(e.status, "application/json", json.dumps(pr).encode(), hdr)
            call, reply = st.pop("_call", None), st.pop("_reply", None)
            if reply:
                return self.send(reply[0], reply[1], reply[2], {"PAYMENT-RESPONSE": b64json(st)})
            try:
                status, ctype, data = wall.content(u.path, method, u.query, body, self.headers)
            except Exception as e:                      # the buyer paid: never drop the unit with the connection
                sys.stderr.write(f"bcn402: content of {u.path} failed: {e!r}\n")
                status, ctype, data = 502, "text/plain", b"the resource failed; your unit was given back"
            # charge only for an answer: a failed resource, or a request the resource refused, costs nothing
            free = status >= 500 or (not 200 <= status < 300 and not wall.routes[u.path].get("charge_errors"))
            if not free and call is not None:
                wall.keep_reply(st["transaction"], call, status, ctype, data)
            if free:
                wall.refund_unit(st["transaction"], call)
                st = dict(st, extensions={"bcn-credit": dict(st["extensions"]["bcn-credit"],
                                                             remaining=st["extensions"]["bcn-credit"]["remaining"] + 1)})
            self.send(status, ctype, data, {"PAYMENT-RESPONSE": b64json(st)})

        def log_message(self, fmt, *args):
            sys.stderr.write("bcn402: %s\n" % (fmt % args))

    return H


def main(argv):
    args = list(argv)
    cfg_path = os.environ.get("BCN402_CONFIG", "server.json")
    if len(args) >= 2 and args[0] in ("-c", "--config"):
        cfg_path, args = args[1], args[2:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    with open(cfg_path, encoding="utf-8-sig") as f:
        cfg = json.load(f)
    base = os.path.dirname(os.path.abspath(cfg_path))
    if not os.path.isabs(cfg.get("data_dir", DEFAULTS["data_dir"])):
        cfg["data_dir"] = os.path.join(base, cfg.get("data_dir", DEFAULTS["data_dir"]))
    wall = Paywall(cfg)
    if args[0] == "serve":
        cut = wall.recover()
        if cut:
            print(f"bcn402: gave back {cut} unit(s) of calls cut off by the last stop", file=sys.stderr)
        if wall.tp and not wall.tp_ready() and "can spend" in wall.tp_state[1]:
            print("bcn402: stopped: keys that can spend do not belong on a shop server", file=sys.stderr)
            return 1
        host, port = wall.cfg["listen"].rsplit(":", 1)
        srv = ThreadingHTTPServer((host, int(port)), make_handler(wall))
        print(f"bcn402 {VERSION} on {wall.cfg['listen']}, {len(wall.routes)} paid routes, {wall.cfg['network']}",
              file=sys.stderr)
        srv.serve_forever()
        return 0
    if args[0] == "credits":
        print(json.dumps(wall.credits(), indent=1))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
