#!/usr/bin/env python3
"""bcnnotary: a timestamping notary on the Bytecoin (BCN) chain, without any fork.

Clients send SHA-256 hashes (never the data). Every `batch_seconds` the notary builds a Merkle tree of the new
hashes and writes its root as the Payment ID of one ordinary transaction to its own address, with a fee of
`miner_fee_bcn` for the miner. A receipt (hash, Merkle path, root, transaction) can then be checked on any
Bytecoin node without trusting this notary: the root must be the Payment ID of a mined transaction.

  bcnnotary.py -c notary.json serve            HTTP API; put bcn402 in front to charge for it
  bcnnotary.py verify RECEIPT.json NODE_URL    check a receipt against a node

API: POST /submit {"hash": "<64 hex>"} or {"hashes": [...]} · GET /receipt/<hash> · GET / (status)

Python 3.8+, standard library only. Receipt format: see verify_receipt().

Copyright (C) 2026 Bytecoin Community. License: LGPL-3.0 (see LICENSE and COPYING).
"""
import contextlib, hashlib, json, os, re, sqlite3, sys, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = "0.1.0"
ATOMIC = 10 ** 8
HEX64 = re.compile(r"^[0-9a-f]{64}$")

DEFAULTS = {
    "listen": "127.0.0.1:29420",
    "network": "bytecoin:testnet",
    "walletd_url": "http://127.0.0.1:8070/json_rpc",   # the notary's own wallet: pays the anchoring fees
    "walletd_auth": "",
    "node_url": "https://node.bytecoin.community:443/json_rpc",
    "data_dir": "notary-data",
    "batch_seconds": 120,             # about one anchor per block
    "max_batch": 100000,
    "max_pending": 1000000,
    "miner_fee_bcn": "0",             # 0 = walletd's normal fee; e.g. "100" pays the miner 100 BCN per anchor
    "max_fees_per_day_bcn": "50",     # budget for anchor fees over 24 h; above it hashes wait in the queue. Anyone
                                      # who can submit one hash per batch makes the notary pay for an anchor, so
                                      # set this to what you are willing to spend (miner_fee x anchors per day)
    "anchor_amount_bcn": "0.01",      # sent to the notary's own address; it comes back as change
    "anonymity": 3,
    "final_depth": 10,                # after this many confirmations a receipt is frozen
    "requeue_after_hours": 6,         # an anchor the node no longer knows is redone after this
}


# ---------------------------------------------------------------- Merkle tree (shared format)

def _h(b):
    return hashlib.sha256(b).digest()


def leaf(h):
    return _h(b"\x00" + bytes.fromhex(h))


def merkle(hashes):
    """(root hex, [path for each leaf]); a path is a list of [side, sibling hex], side "L" or "R" of the sibling.
    An odd node at the end of a level moves up unchanged."""
    levels = merkle_levels(hashes)
    return levels[-1][0].hex(), [path_from(levels, i) for i in range(len(hashes))]


def merkle_levels(hashes):
    """All levels of the tree, leaves first, the root last."""
    level = [leaf(h) for h in hashes]
    levels = [level]
    while len(level) > 1:
        nxt = []
        for i in range(0, len(level), 2):
            if i + 1 < len(level):
                nxt.append(_h(b"\x01" + level[i] + level[i + 1]))
            else:
                nxt.append(level[i])
        levels.append(nxt)
        level = nxt
    return levels


def path_from(levels, idx):
    """Path of leaf number idx: log(n) steps, so one receipt never costs a whole tree."""
    path, p = [], idx
    for level in levels[:-1]:
        sib = p ^ 1
        if sib < len(level):
            path.append(["R" if sib > p else "L", level[sib].hex()])
        p //= 2
    return path


def fold(h, path):
    """Root that `path` gives for hash `h`."""
    x = leaf(h)
    for side, sib in path:
        s = bytes.fromhex(sib)
        x = _h(b"\x01" + (x + s if side == "R" else s + x))
    return x.hex()


def node_call(url, method, params, timeout=30):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(url, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def verify_receipt(receipt, node_url, node=node_call):
    """Independent check of a receipt on a node. Returns {"valid": bool, ...}; never trusts the notary."""
    try:
        h, root, tx, path = receipt["hash"].lower(), receipt["root"].lower(), receipt["tx"].lower(), receipt["path"]
        if not (HEX64.match(h) and HEX64.match(root) and HEX64.match(tx)) or len(path) > 64:
            return {"valid": False, "why": "malformed receipt"}
        if fold(h, path) != root:
            return {"valid": False, "why": "the Merkle path does not lead to the root"}
    except (KeyError, TypeError, ValueError, AttributeError):
        return {"valid": False, "why": "malformed receipt"}
    try:
        r = node(node_url, "get_raw_transaction", {"hash": tx})
        top = (node(node_url, "get_status", {}).get("result") or {}).get("top_block_height")
    except (OSError, ValueError) as e:
        return {"valid": False, "why": f"node not reachable: {e.__class__.__name__}"}
    t = (r.get("result") or {}).get("transaction") or {}
    if "error" in r or not t:
        return {"valid": False, "why": "the node does not know this transaction"}
    if (t.get("payment_id") or "").lower() != root:
        return {"valid": False, "why": "the transaction does not carry this root"}
    if not t.get("block_hash"):
        return {"valid": False, "pending": True, "why": "the transaction is not in a block yet"}
    height = int(t["block_height"])
    return {"valid": True, "hash": h, "tx": tx, "block_height": height, "block_hash": t["block_hash"],
            "timestamp": int(t.get("timestamp", 0)),
            "time_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(int(t.get("timestamp", 0)))),
            "confirmations": (int(top) - height + 1) if top is not None else None}


# ---------------------------------------------------------------- the notary

class Walletd:
    def __init__(self, url, auth=""):
        self.url, self.auth = url, auth

    def call(self, method, params=None, timeout=120):
        req = urllib.request.Request(self.url, json.dumps({"jsonrpc": "2.0", "id": 1, "method": method,
                                                           "params": params or {}}).encode(),
                                     {"Content-Type": "application/json"})
        if self.auth:
            import base64
            req.add_header("Authorization", "Basic " + base64.b64encode(self.auth.encode()).decode())
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read())
        if "error" in data:
            raise RuntimeError(f"walletd {method}: {(data['error'] or {}).get('message', 'error')}")
        return data.get("result") or {}


def atomic(value):
    from decimal import Decimal
    d = Decimal(str(value))
    if not d.is_finite() or d < 0 or d.as_tuple().exponent < -8:
        raise ValueError(f"bad BCN amount {value!r}")
    return int(d * ATOMIC)


class Notary:
    def __init__(self, cfg, wallet=None, node=node_call, clock=time.time):
        c = dict(DEFAULTS)
        c.update(cfg)
        self.cfg, self.node, self.now = c, node, clock
        self.wallet = wallet or Walletd(c["walletd_url"], c["walletd_auth"])
        self.miner_fee = atomic(c["miner_fee_bcn"])
        self.anchor_amount = atomic(c["anchor_amount_bcn"])
        self.fee_budget = atomic(c["max_fees_per_day_bcn"])
        os.makedirs(c["data_dir"], mode=0o700, exist_ok=True)
        self._trees = {}                                # batch id -> tree levels, the last few batches only
        self.db = sqlite3.connect(os.path.join(c["data_dir"], "notary.sqlite"), timeout=60, isolation_level=None,
                                  check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS hashes (hash TEXT PRIMARY KEY, submitted REAL NOT NULL, batch INTEGER);
            CREATE TABLE IF NOT EXISTS batches (id INTEGER PRIMARY KEY, created REAL NOT NULL, root TEXT NOT NULL,
              size INTEGER NOT NULL, tx TEXT, fee INTEGER, status TEXT NOT NULL, block_height INTEGER,
              block_hash TEXT, timestamp INTEGER, checked REAL, why TEXT);
            CREATE TABLE IF NOT EXISTS leaves (batch INTEGER NOT NULL, idx INTEGER NOT NULL, hash TEXT NOT NULL,
              PRIMARY KEY (batch, idx));
            CREATE INDEX IF NOT EXISTS hashes_batch ON hashes(batch);
            CREATE INDEX IF NOT EXISTS leaves_hash ON leaves(batch, hash);""")
        self.lock = threading.RLock()
        self._address = None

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

    def q(self, sql, args=()):
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def address(self):
        if self._address is None:
            self._address = self.wallet.call("get_addresses")["addresses"][0]
        return self._address

    # -- intake

    def submit(self, hashes):
        hs = [str(h).lower() for h in hashes]
        if not hs or len(hs) > 1000 or not all(HEX64.match(h) for h in hs):
            raise ValueError("send 1 to 1000 SHA-256 hashes as 64 hex characters")
        with self.tx():
            new = [h for h in dict.fromkeys(hs) if not self.q("SELECT 1 FROM hashes WHERE hash = ?", (h,))]
            pending = self.q("SELECT COUNT(*) AS n FROM hashes WHERE batch IS NULL")[0]["n"]
            if new and pending + len(new) > int(self.cfg["max_pending"]):
                raise OverflowError("the notary queue is full; try later")
            for h in new:
                self.db.execute("INSERT INTO hashes (hash, submitted) VALUES (?, ?)", (h, self.now()))
        return [self.receipt(h) for h in hs]

    # -- anchoring

    def _build(self, root):
        """create_transaction with the miner fee close to the target. A higher fee per byte can pull in more inputs
        and grow the transaction, so the fee per byte is adjusted a few times."""
        src = self.address()
        base = {"transaction": {"transfers": [{"address": src, "amount": self.anchor_amount}], "payment_id": root,
                                "anonymity": int(self.cfg["anonymity"])},
                "spend_addresses": [src], "change_address": src, "confirmed_height_or_depth": -6}
        r = self.wallet.call("create_transaction", base)
        if self.miner_fee <= 0:
            return r
        fee, size = int(r["transaction"]["fee"]), len(r["binary_transaction"]) // 2
        if self.miner_fee <= fee <= self.miner_fee * 1.1:
            return r
        # walletd picks other inputs at another fee per byte, so the size jumps: binary-search the smallest fee per
        # byte whose fee reaches the target, and keep the cheapest build that reaches it
        best = r if fee >= self.miner_fee else None
        lo, hi = (1, max(1, fee // max(size, 1))) if fee > self.miner_fee else (max(1, fee // max(size, 1)), None)
        if hi is None:                                  # find an upper bound first
            fpb = max(lo + 1, -(-self.miner_fee // max(size, 1)))
            for _ in range(6):
                r = self.wallet.call("create_transaction", dict(base, fee_per_byte=fpb))
                if int(r["transaction"]["fee"]) >= self.miner_fee:
                    best, hi = r, fpb
                    break
                lo, fpb = fpb, fpb * 2
        if hi is None:
            raise RuntimeError("could not reach the miner fee")
        for _ in range(12):
            if hi - lo <= 1:
                break
            mid = (lo + hi) // 2
            r = self.wallet.call("create_transaction", dict(base, fee_per_byte=mid))
            f = int(r["transaction"]["fee"])
            if f >= self.miner_fee:
                hi = mid
                if best is None or f < int(best["transaction"]["fee"]):
                    best = r
                if f <= self.miner_fee * 1.1:
                    break
            else:
                lo = mid
        return best

    def anchor_once(self):
        """Anchor the queued hashes in one transaction. Returns the batch id or None."""
        with self.lock:
            rows = self.q("SELECT hash FROM hashes WHERE batch IS NULL ORDER BY submitted, hash LIMIT ?",
                          (int(self.cfg["max_batch"]),))
            if not rows:
                return None
            spent = self.fees_last_day()
            if spent + max(self.miner_fee, 1) > self.fee_budget:
                print(f"bcnnotary: daily fee budget reached ({spent / ATOMIC:.8f} of "
                      f"{self.fee_budget / ATOMIC:.8f} BCN); {len(rows)} hash(es) wait", file=sys.stderr)
                return None
            hs = [r["hash"] for r in rows]
            root, _ = merkle(hs)
            with self.tx():
                cur = self.db.execute("INSERT INTO batches (created, root, size, status) VALUES (?,?,?, 'building')",
                                      (self.now(), root, len(hs)))
                bid = cur.lastrowid
                for i, h in enumerate(hs):
                    self.db.execute("INSERT INTO leaves (batch, idx, hash) VALUES (?,?,?)", (bid, i, h))
                    self.db.execute("UPDATE hashes SET batch = ? WHERE hash = ?", (bid, h))
        try:
            r = self._build(root)
            txh, fee = r["transaction"]["hash"], int(r["transaction"]["fee"])
            with self.tx():
                self.db.execute("UPDATE batches SET tx = ?, fee = ?, status = 'sending' WHERE id = ?", (txh, fee, bid))
            self.wallet.call("send_transaction", {"binary_transaction": r["binary_transaction"]})
        except Exception as e:
            with self.tx():
                st = self.q("SELECT status FROM batches WHERE id = ?", (bid,))[0]["status"]
                if st == "building":                   # nothing went out: put the hashes back in the queue
                    self.db.execute("UPDATE batches SET status = 'failed', why = ? WHERE id = ?", (str(e)[:200], bid))
                    self.db.execute("UPDATE hashes SET batch = NULL WHERE batch = ?", (bid,))
                else:                                   # may have gone out: keep it, the checker will decide
                    self.db.execute("UPDATE batches SET status = 'sent', why = ? WHERE id = ?", (str(e)[:200], bid))
            print(f"bcnnotary: batch {bid}: {e!r}", file=sys.stderr)
            return bid
        with self.tx():
            self.db.execute("UPDATE batches SET status = 'sent' WHERE id = ?", (bid,))
        return bid

    def fees_last_day(self):
        """Fees of anchors that went out (or may have) in the last 24 h."""
        return int(self.q("SELECT COALESCE(SUM(fee), 0) AS s FROM batches WHERE fee IS NOT NULL AND created > ? "
                          "AND status NOT IN ('failed', 'building')", (self.now() - 86400,))[0]["s"])

    def refresh(self, bid):
        """Ask the node about a batch's transaction; record its block, or redo the anchor if it vanished."""
        b = self.q("SELECT * FROM batches WHERE id = ?", (bid,))[0]
        if b["status"] not in ("sent", "mined") or not b["tx"]:
            return b
        try:
            r = self.node(self.cfg["node_url"], "get_raw_transaction", {"hash": b["tx"]})
            top = (self.node(self.cfg["node_url"], "get_status", {}).get("result") or {}).get("top_block_height", 0)
        except (OSError, ValueError):
            return b
        t = (r.get("result") or {}).get("transaction") or {}
        with self.tx():
            if t and (t.get("payment_id") or "").lower() == b["root"] and t.get("block_hash"):
                h = int(t["block_height"])
                final = int(top) - h + 1 >= int(self.cfg["final_depth"])
                self.db.execute("UPDATE batches SET status = ?, block_height = ?, block_hash = ?, timestamp = ?, "
                                "checked = ? WHERE id = ?", ("final" if final else "mined", h, t["block_hash"],
                                                             int(t.get("timestamp", 0)), self.now(), bid))
            elif t:                                     # in the pool, or knocked out of its block by a reorg
                self.db.execute("UPDATE batches SET status = 'sent', block_height = NULL, block_hash = NULL, "
                                "checked = ? WHERE id = ?", (self.now(), bid))
            elif self.now() - b["created"] > float(self.cfg["requeue_after_hours"]) * 3600:
                self.db.execute("UPDATE batches SET status = 'lost', why = 'node no longer knows the transaction' "
                                "WHERE id = ?", (bid,))
                self.db.execute("UPDATE hashes SET batch = NULL WHERE batch = ?", (bid,))
        return self.q("SELECT * FROM batches WHERE id = ?", (bid,))[0]

    def refresh_open(self):
        for b in self.q("SELECT id FROM batches WHERE status IN ('sent', 'mined')"):
            self.refresh(b["id"])

    # -- receipts

    def receipt(self, h):
        h = str(h).lower()
        if not HEX64.match(h):
            raise ValueError("not a 64-hex hash")
        row = self.q("SELECT * FROM hashes WHERE hash = ?", (h,))
        if not row:
            return {"hash": h, "status": "unknown"}
        if row[0]["batch"] is None:
            return {"hash": h, "status": "queued", "submitted": int(row[0]["submitted"])}
        b = self.q("SELECT * FROM batches WHERE id = ?", (row[0]["batch"],))[0]
        if b["status"] in ("sent", "mined"):
            b = self.refresh(b["id"])
        if b["status"] in ("building", "lost", "failed"):
            return {"hash": h, "status": "queued"}
        idx = self.q("SELECT idx FROM leaves WHERE batch = ? AND hash = ?", (b["id"], h))[0]["idx"]
        levels = self._tree(b["id"])
        out = {"version": 1, "hash": h, "root": levels[-1][0].hex(), "path": path_from(levels, idx), "tx": b["tx"],
               "network": self.cfg["network"], "status": "anchored" if b["block_hash"] else "sent"}
        if b["block_hash"]:
            out.update(block_height=b["block_height"], block_hash=b["block_hash"], timestamp=b["timestamp"],
                       time_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(b["timestamp"])),
                       final=b["status"] == "final")
        return out

    def _tree(self, bid):
        """Tree of a batch, built once and kept for the last few batches: a public GET /receipt must stay cheap."""
        with self.lock:
            levels = self._trees.pop(bid, None)
            if levels is None:
                levels = merkle_levels([r["hash"] for r in
                                        self.q("SELECT hash FROM leaves WHERE batch = ? ORDER BY idx", (bid,))])
            self._trees[bid] = levels                   # most recently used last
            while len(self._trees) > 4:
                del self._trees[next(iter(self._trees))]
            return levels

    def status(self):
        n = self.q("SELECT COUNT(*) AS n FROM hashes WHERE batch IS NULL")[0]["n"]
        last = self.q("SELECT id, created, size, tx, fee, status, block_height FROM batches ORDER BY id DESC LIMIT 1")
        return {"service": "bcnnotary", "version": VERSION, "network": self.cfg["network"], "queued": n,
                "batch_seconds": int(self.cfg["batch_seconds"]), "miner_fee_bcn": self.cfg["miner_fee_bcn"],
                "fees_last_24h_bcn": f"{self.fees_last_day() / ATOMIC:.8f}".rstrip("0").rstrip("."),
                "max_fees_per_day_bcn": self.cfg["max_fees_per_day_bcn"],
                "last_batch": last[0] if last else None,
                "how_to_verify": "receipt.root must be the Payment ID of the mined transaction receipt.tx; "
                                 "fold receipt.hash along receipt.path with SHA-256 (leaf 0x00, node 0x01) to get the root"}

    def loop(self, stop):
        while not stop.wait(float(self.cfg["batch_seconds"])):
            try:
                self.refresh_open()
                self.anchor_once()
            except Exception as e:                      # keep the service alive; the owner sees the log
                print(f"bcnnotary: loop: {e!r}", file=sys.stderr)


def make_handler(notary):
    class H(BaseHTTPRequestHandler):
        server_version = "bcnnotary/" + VERSION
        timeout = 30

        def send(self, code, obj):
            b = json.dumps(obj, indent=1).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            if self.path == "/":
                return self.send(200, notary.status())
            m = re.match(r"^/receipt/([0-9a-fA-F]{64})$", self.path)
            if m:
                return self.send(200, notary.receipt(m.group(1)))
            self.send(404, {"error": "not found"})

        def do_POST(self):
            if self.path != "/submit":
                return self.send(404, {"error": "not found"})
            try:
                n = int(self.headers.get("Content-Length") or 0)
                if not 0 < n <= 100000:
                    raise ValueError("bad body size")
                m = json.loads(self.rfile.read(n))
                hs = m.get("hashes") if isinstance(m.get("hashes"), list) else [m.get("hash")]
                res = notary.submit(hs)
            except OverflowError as e:
                return self.send(503, {"error": str(e)})
            except (ValueError, AttributeError) as e:
                return self.send(400, {"error": str(e) if isinstance(e, ValueError) else "bad request"})
            self.send(200, res[0] if len(res) == 1 else {"receipts": res})

        def log_message(self, fmt, *args):
            sys.stderr.write("bcnnotary: %s\n" % (fmt % args))

    return H


def main(argv):
    args = list(argv)
    if args[:1] == ["verify"] and len(args) == 3:
        with open(args[1], encoding="utf-8") as f:
            print(json.dumps(verify_receipt(json.load(f), args[2]), indent=1))
        return 0
    if len(args) >= 3 and args[0] in ("-c", "--config") and args[2] == "serve":
        with open(args[1], encoding="utf-8-sig") as f:
            cfg = json.load(f)
        base = os.path.dirname(os.path.abspath(args[1]))
        if not os.path.isabs(cfg.get("data_dir", DEFAULTS["data_dir"])):
            cfg["data_dir"] = os.path.join(base, cfg.get("data_dir", DEFAULTS["data_dir"]))
        notary = Notary(cfg)
        stop = threading.Event()
        threading.Thread(target=notary.loop, args=(stop,), daemon=True).start()
        host, port = notary.cfg["listen"].rsplit(":", 1)
        print(f"bcnnotary {VERSION} on {notary.cfg['listen']}, anchor every {notary.cfg['batch_seconds']} s, "
              f"miner fee {notary.cfg['miner_fee_bcn']} BCN", file=sys.stderr)
        ThreadingHTTPServer((host, int(port)), make_handler(notary)).serve_forever()
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
