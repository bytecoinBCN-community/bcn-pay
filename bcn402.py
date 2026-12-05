#!/usr/bin/env python3
"""bcn402: sell HTTP resources for Bytecoin (BCN) under x402 version 2, scheme `exact`, upfront flow.

The buyer pays with an ordinary BCN transaction and proves it with a sendproof. This server checks the proof on
Bytecoin nodes, so it needs no wallet and no keys. One payment can buy up to `max_units` calls. Spec: SCHEME_BCN.md.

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
    "max_checks_per_minute": 120,   # proofs sent to the nodes per minute, all buyers together; above it: HTTP 503
    "routes": {},                   # "/path": {"price_bcn", "description", "mime", "max_units", "upstream" | "demo"}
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


def node_call(url, method, params, timeout=30):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(url, body, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except (OSError, ValueError) as e:
        raise NodeError(f"{url}: {e.__class__.__name__}")


class Paywall:
    def __init__(self, cfg, clock=time.time, node=node_call):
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
        self.checks = []                                # times of recent node checks, for max_checks_per_minute
        os.makedirs(c["data_dir"], mode=0o700, exist_ok=True)   # paid credits: not for other users of the machine
        self.db = sqlite3.connect(os.path.join(c["data_dir"], "bcn402.sqlite"), timeout=60, isolation_level=None,
                                  check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("CREATE TABLE IF NOT EXISTS credits (tx TEXT PRIMARY KEY, nonce TEXT NOT NULL, route TEXT NOT NULL, "
                        "amount INTEGER NOT NULL, units INTEGER NOT NULL, remaining INTEGER NOT NULL, created REAL NOT NULL, "
                        "last_used REAL)")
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
        issued, salt = int(self.now()), secrets.token_hex(8)
        return {"scheme": "exact", "network": self.cfg["network"], "amount": str(r["price"]), "asset": "BCN",
                "payTo": self.cfg["pay_to"], "maxTimeoutSeconds": int(float(self.cfg["nonce_ttl_hours"]) * 3600),
                "extra": {"paymentFlow": "upfront", "issued": issued, "salt": salt, "maxUnits": r["max_units"],
                          "minConfirmations": r["min_conf"],
                          "nonce": self._nonce(self.cfg["network"], self.cfg["pay_to"], r["price"], url, issued, salt,
                                               r["max_units"], r["min_conf"])}}

    def payment_required(self, path, error):
        return {"x402Version": 2, "error": error, "resource": self.resource(path), "accepts": [self.offer(path)],
                "extensions": {}}

    # -- settling

    def settle(self, path, header):
        """PAYMENT-SIGNATURE value -> SettlementResponse dict, with one unit consumed. Raises Pay402."""
        net = self.cfg["network"]
        try:
            p = unb64json(header)
            acc, pl = p["accepted"], p["payload"]
            tx, proof = str(pl["transaction"]).lower(), str(pl["sendproof"])
            ex = acc["extra"]
            amount, issued, max_units, min_conf = int(acc["amount"]), int(ex["issued"]), int(ex["maxUnits"]), \
                int(ex["minConfirmations"])
            nonce, salt, url = str(ex["nonce"]).lower(), str(ex["salt"]), str(p["resource"]["url"])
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

        used = self._consume(tx, nonce)
        if used is not None:
            return self._settlement(tx, used)
        # the deadline comes from this server's config: maxTimeoutSeconds in the payload is not signed
        ttl = float(self.cfg["nonce_ttl_hours"]) * 3600 + float(self.cfg["settle_grace_minutes"]) * 60
        if self.now() > issued + ttl:
            raise Pay402(402, "invalid_payment_requirements")   # offer expired before it was paid and checked

        paid, conf = self._verify(tx, proof, nonce)
        if conf < min_conf:
            raise Pay402(402, "settlement_pending", {"success": False, "errorReason": "settlement_pending",
                                                    "transaction": tx, "network": net, "payer": ""}, retry_after=60)
        units = min(max_units, paid // amount)
        if units < 1:
            raise Pay402(402, "insufficient_funds")
        with self.tx():
            if self.db.execute("SELECT 1 FROM credits WHERE tx = ?", (tx,)).fetchone() is None:
                self.db.execute("INSERT INTO credits (tx, nonce, route, amount, units, remaining, created) "
                                "VALUES (?,?,?,?,?,?,?)", (tx, nonce, path, paid, units, units, self.now()))
        used = self._consume(tx, nonce)
        if used is None:
            raise Pay402(402, "insufficient_funds")
        return self._settlement(tx, used)

    def _consume(self, tx, nonce):
        """One unit of a recorded payment, atomically. None if the transaction is unknown. Raises if it is used up
        or was recorded for another offer."""
        with self.tx():
            row = self.db.execute("SELECT * FROM credits WHERE tx = ?", (tx,)).fetchone()
            if row is None:
                return None
            if row["nonce"] != nonce:
                raise Pay402(402, "invalid_payload")             # this transaction paid for another offer
            if row["remaining"] < 1:
                raise Pay402(402, "insufficient_funds")
            self.db.execute("UPDATE credits SET remaining = remaining - 1, last_used = ? WHERE tx = ?", (self.now(), tx))
            return dict(row, remaining=row["remaining"] - 1)

    def refund_unit(self, tx):
        """Give a unit back when the resource itself failed after payment."""
        with self.tx():
            self.db.execute("UPDATE credits SET remaining = MIN(units, remaining + 1) WHERE tx = ?", (tx,))

    def _verify(self, tx, proof, nonce):
        """(amount, confirmations) agreed by `quorum` nodes. Raises Pay402."""
        # anyone holding a fresh offer can make this server ask the nodes: keep that within a budget
        with self.lock:
            t = self.now()
            self.checks = [x for x in self.checks if x > t - 60]
            if len(self.checks) >= int(self.cfg["max_checks_per_minute"]):
                raise Pay402(503, "too_many_payment_checks")
            self.checks.append(t)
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
                    else:
                        answers.append(("bad", None, None))
                    continue
                x = r.get("result") or {}
                ok = (str(x.get("transaction_hash", "")).lower() == tx and x.get("address") == self.cfg["pay_to"]
                      and x.get("message") == nonce)
                answers.append(("ok" if ok else "bad", int(x.get("amount", 0)), max(0, -int(x.get("depth", 0)))))
            except (TypeError, ValueError, AttributeError):         # a node that answers nonsense is a failed node
                errors.append(f"{url}: malformed answer")
        quorum = int(self.cfg["quorum"])
        good = [a for a in answers if a[0] == "ok"]
        bad = len(answers) - len(good)
        if bad >= quorum and not good:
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
                                                    "transaction": tx, "network": self.cfg["network"], "payer": ""},
                         retry_after=60)
        raise Pay402(503, "nodes_disagree_or_unreachable")

    def _settlement(self, tx, row):
        return {"success": True, "transaction": tx, "network": self.cfg["network"], "payer": "",
                "amount": str(row["amount"]),
                "extensions": {"bcn-credit": {"units": row["units"], "remaining": row["remaining"]}}}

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

        def send(self, status, ctype, body, extra=None):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Expose-Headers", "PAYMENT-REQUIRED, PAYMENT-RESPONSE")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def handle_any(self, method):
            u = urllib.parse.urlsplit(self.path)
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
                return self.send(200, "application/json", json.dumps(index, indent=1).encode())
            if u.path not in wall.routes:
                return self.send(404, "text/plain", b"not found")
            sig = self.headers.get("PAYMENT-SIGNATURE")
            if not sig:
                pr = wall.payment_required(u.path, "PAYMENT-SIGNATURE header is required")
                return self.send(402, "application/json", json.dumps(pr).encode(), {"PAYMENT-REQUIRED": b64json(pr)})
            try:
                st = wall.settle(u.path, sig)
            except Pay402 as e:
                if e.status == 503:
                    return self.send(503, "application/json", json.dumps({"error": e.error}).encode(), {"Retry-After": "30"})
                pr = wall.payment_required(u.path, e.error)
                hdr = {"PAYMENT-REQUIRED": b64json(pr)}
                if e.settlement:
                    hdr["PAYMENT-RESPONSE"] = b64json(e.settlement)
                if e.retry_after:
                    hdr["Retry-After"] = str(e.retry_after)
                return self.send(e.status, "application/json", json.dumps(pr).encode(), hdr)
            try:
                status, ctype, data = wall.content(u.path, method, u.query, body, self.headers)
            except Exception as e:                      # the buyer paid: never drop the unit with the connection
                sys.stderr.write(f"bcn402: content of {u.path} failed: {e!r}\n")
                status, ctype, data = 502, "text/plain", b"the resource failed; your unit was given back"
            if status >= 500:
                wall.refund_unit(st["transaction"])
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
