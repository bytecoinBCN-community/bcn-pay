#!/usr/bin/env python3
"""Offline tests of bcnnotary and of the notary tools, audit chain and policy hash in bcn-pay.
A fake walletd builds transactions with a Payment ID; a fake node (also over HTTP) reports them as mined.
Run: python3 -I test_notary.py"""
import hashlib, json, os, random, shutil, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bcnnotary as nt
import bcnpay as bp

NOTARY_ADDR = "bcnZ" + "N" * 94


class Chain:
    """walletd of the notary + the node that sees its transactions."""

    def __init__(self):
        self.txs, self.top, self.n, self.fail_build, self.calls = {}, 1000, 0, False, []
        self.lock = threading.Lock()

    # walletd
    def call(self, method, params=None, timeout=120):
        p = params or {}
        with self.lock:
            self.calls.append((method, p))
            if method == "get_addresses":
                return {"addresses": [NOTARY_ADDR]}
            if method == "create_transaction":
                if self.fail_build:
                    raise RuntimeError("walletd create_transaction: not enough money")
                fpb = int(p.get("fee_per_byte", 250))
                size = 744 if fpb < 50000 else 1350                     # a higher fee pulls in more inputs
                self.n += 1
                h = hashlib.sha256(b"anchor%d" % self.n).hexdigest()
                self.txs[h] = {"payment_id": p["transaction"]["payment_id"], "sent": False, "height": None}
                return {"transaction": {"hash": h, "fee": fpb * size}, "binary_transaction": "00" * size}
            if method == "send_transaction":
                for h, t in self.txs.items():
                    if not t["sent"] and len(p["binary_transaction"]) // 2 in (744, 1350):
                        pass
                last = list(self.txs)[-1]
                self.txs[last]["sent"] = True
                return {"send_result": "broadcast"}
        raise RuntimeError("unknown method " + method)

    def mine(self):
        with self.lock:
            self.top += 1
            for t in self.txs.values():
                if t["sent"] and t["height"] is None:
                    t["height"] = self.top

    def drop(self, h):
        with self.lock:
            del self.txs[h]

    # node
    def node(self, url, method, params, timeout=30):
        with self.lock:
            if method == "get_status":
                return {"result": {"top_block_height": self.top}}
            if method == "get_raw_transaction":
                t = self.txs.get(params["hash"])
                if not t or not t["sent"]:
                    return {"error": {"code": -5, "message": "not found"}}
                mined = t["height"] is not None
                return {"result": {"transaction": {
                    "payment_id": t["payment_id"], "block_height": t["height"] if mined else self.top + 1,
                    "block_hash": hashlib.sha256(b"block%d" % t["height"]).hexdigest() if mined else "",
                    "timestamp": 1796000000 + (t["height"] or 0) * 120}}}
        return {"error": {"code": -32601, "message": "method"}}


def serve(handler_cls):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def node_http(chain):
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            m = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            r = chain.node("", m["method"], m.get("params") or {})
            r.update(jsonrpc="2.0", id=m.get("id"))
            b = json.dumps(r).encode()
            self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers()
            self.wfile.write(b)

        def log_message(self, *a):
            pass
    return H


class Merkle(unittest.TestCase):
    def test_every_path_folds_to_the_root(self):
        rnd = random.Random(7)
        for n in list(range(1, 40)) + [127, 128, 129]:
            hs = [hashlib.sha256(bytes([rnd.randrange(256) for _ in range(8)]) + bytes([i % 256, i // 256])).hexdigest()
                  for i in range(n)]
            root, paths = nt.merkle(hs)
            for h, p in zip(hs, paths):
                self.assertEqual(nt.fold(h, p), root)
                self.assertEqual(bp.merkle_fold(h, p), root)        # bcn-pay's own copy agrees
            if n > 1:
                self.assertNotEqual(nt.fold(hs[0], paths[1]), root)  # another leaf's path does not fit
                bad = [[s, ("0" if x[0] != "0" else "1") + x[1:]] for s, x in paths[0][:1]] + paths[0][1:]
                self.assertNotEqual(nt.fold(hs[0], bad), root)

    def test_leaf_and_node_are_domain_separated(self):
        a, b = "11" * 32, "22" * 32
        root, _ = nt.merkle([a, b])
        inner = hashlib.sha256(b"\x00" + bytes.fromhex(a)).digest() + hashlib.sha256(b"\x00" + bytes.fromhex(b)).digest()
        self.assertNotEqual(nt.fold(hashlib.sha256(inner).hexdigest(), []), root)   # an inner node is not a leaf


class NotaryCore(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.c = Chain()
        self.clock = [1796000000.0]

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def notary(self, **cfg):
        c = {"data_dir": self.dir, "node_url": "n", "miner_fee_bcn": "1"}
        c.update(cfg)
        n = nt.Notary(c, wallet=self.c, node=self.c.node, clock=lambda: self.clock[0])
        self.addCleanup(n.db.close)
        return n

    def test_batch_anchor_and_receipts(self):
        n = self.notary()
        hs = [hashlib.sha256(b"doc%d" % i).hexdigest() for i in range(5)]
        self.assertEqual({r["status"] for r in n.submit(hs)}, {"queued"})
        bid = n.anchor_once()
        self.assertIsNotNone(bid)
        self.assertIsNone(n.anchor_once())                       # nothing new to anchor
        r = n.receipt(hs[2])
        self.assertEqual(r["status"], "sent")
        self.c.mine()
        r = n.receipt(hs[2])
        self.assertEqual((r["status"], r["final"]), ("anchored", False))
        self.assertEqual(nt.fold(hs[2], r["path"]), r["root"])
        v = nt.verify_receipt(r, "n", node=self.c.node)
        self.assertTrue(v["valid"])
        self.assertEqual(v["confirmations"], 1)
        for _ in range(10):
            self.c.mine()
        self.assertTrue(n.receipt(hs[2])["final"])
        tx = [p for m, p in self.c.calls if m == "create_transaction"][-1]
        self.assertEqual(tx["transaction"]["payment_id"], r["root"])
        self.assertEqual(tx["transaction"]["transfers"][0]["address"], NOTARY_ADDR)  # to itself

    def test_receipts_do_not_rebuild_the_tree(self):
        n = self.notary()
        hs = sorted(hashlib.sha256(b"big%d" % i).hexdigest() for i in range(777))   # a batch is ordered by hash
        n.submit(hs); bid = n.anchor_once(); self.c.mine()
        root, paths = nt.merkle(hs)
        built = []
        real = nt.merkle_levels
        nt.merkle_levels = lambda x: built.append(len(x)) or real(x)
        try:
            for i in (0, 1, 388, 775, 776):
                r = n.receipt(hs[i])
                self.assertEqual((r["root"], r["path"]), (root, paths[i]))
        finally:
            nt.merkle_levels = real
        self.assertEqual(built, [777])                           # one tree for five receipts
        self.assertEqual(root, n.q("SELECT root FROM batches WHERE id = ?", (bid,))[0]["root"])
        for k in range(6):                                       # only the last few trees are kept in memory
            n.submit(["%064x" % k]); n.anchor_once(); self.c.mine()
            n.receipt("%064x" % k)
        self.assertLessEqual(len(n._trees), 4)

    def test_verify_rejects_forgeries(self):
        n = self.notary()
        h = "ab" * 32
        n.submit([h]); n.anchor_once(); self.c.mine()
        r = n.receipt(h)
        self.assertFalse(nt.verify_receipt(dict(r, hash="cd" * 32), "n", node=self.c.node)["valid"])
        self.assertFalse(nt.verify_receipt(dict(r, root="cd" * 32), "n", node=self.c.node)["valid"])
        self.assertFalse(nt.verify_receipt(dict(r, tx="cd" * 32), "n", node=self.c.node)["valid"])
        self.assertFalse(nt.verify_receipt({"hash": h}, "n", node=self.c.node)["valid"])

    def test_miner_fee_is_reached_but_not_overshot(self):
        n = self.notary(miner_fee_bcn="1")
        n.submit(["ab" * 32]); n.anchor_once()
        b = n.q("SELECT fee FROM batches")[0]
        self.assertTrue(10 ** 8 <= b["fee"] <= 1.1 * 10 ** 8, b["fee"])

    def test_build_failure_puts_hashes_back(self):
        n = self.notary()
        n.submit(["ab" * 32])
        self.c.fail_build = True
        n.anchor_once()
        self.assertEqual(n.receipt("ab" * 32)["status"], "queued")
        self.c.fail_build = False
        n.anchor_once(); self.c.mine()
        self.assertEqual(n.receipt("ab" * 32)["status"], "anchored")

    def test_lost_anchor_is_redone(self):
        n = self.notary(requeue_after_hours=1)
        n.submit(["ab" * 32]); n.anchor_once()
        first = n.q("SELECT tx FROM batches")[0]["tx"]
        self.c.drop(first)                                       # e.g. the transaction fell out of the pool
        self.clock[0] += 3601
        n.refresh_open()
        self.assertEqual(n.receipt("ab" * 32)["status"], "queued")
        n.anchor_once(); self.c.mine()
        r = n.receipt("ab" * 32)
        self.assertEqual(r["status"], "anchored")
        self.assertNotEqual(r["tx"], first)

    def test_daily_fee_budget(self):
        n = self.notary(miner_fee_bcn="1", max_fees_per_day_bcn="2.5")   # room for two anchors of ~1 BCN
        for i in range(3):
            n.submit([f"{i + 1:064x}"])
            n.anchor_once()
        self.assertEqual(n.receipt(f"{3:064x}")["status"], "queued")      # the third waits for the budget
        self.assertEqual(len(n.q("SELECT id FROM batches")), 2)
        self.clock[0] += 86401
        self.assertIsNotNone(n.anchor_once())
        self.assertEqual(n.receipt(f"{3:064x}")["status"], "sent")
        self.assertIn("fees_last_24h_bcn", n.status())

    def test_input_checks(self):
        n = self.notary(max_pending=3)
        for bad in ([], ["xyz"], ["AB" * 31], ["ab" * 32] * 1001):
            self.assertRaises(ValueError, n.submit, bad)
        n.submit(["01" * 32, "02" * 32, "03" * 32])
        self.assertRaises(OverflowError, n.submit, ["04" * 32])
        self.assertEqual(n.submit(["01" * 32])[0]["status"], "queued")   # a repeat is not a new entry


class AgentSide(unittest.TestCase):
    """bcn-pay talking to a real bcnnotary HTTP server, with receipts checked on a node over HTTP."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.c = Chain()
        self.node_srv = serve(node_http(self.c))
        node_url = "http://127.0.0.1:%d/json_rpc" % self.node_srv.server_address[1]
        self.n = nt.Notary({"data_dir": os.path.join(self.dir, "notary"), "node_url": node_url}, wallet=self.c,
                           node=self.c.node)
        self.nsrv = serve(nt.make_handler(self.n))
        host = "127.0.0.1:%d" % self.nsrv.server_address[1]
        self.url = "http://" + host
        from test_bcnpay import FakeWalletd
        self.p = bp.BcnPay({"data_dir": os.path.join(self.dir, "agent"), "notary_url": self.url, "node_url": node_url,
                            "x402_allow_http": [host], "x402_allow_private": [host]}, wallet=FakeWalletd())

    def tearDown(self):
        for s in (self.node_srv, self.nsrv):
            s.shutdown(); s.server_close()
        self.n.db.close(); self.p.store.close()
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_commit_reveal(self):
        text = "Forecast: BCN block 3,700,000 is mined before 2027-01-01. p=0.7"
        r = self.p.notarize(text=text, label="forecast")
        self.assertEqual(r["status"], "submitted")
        self.assertNotEqual(r["hash"], hashlib.sha256(text.encode()).hexdigest())   # salted: not guessable
        self.assertEqual(self.p.receipt(r["hash"])["status"], "queued")
        self.n.anchor_once()
        self.c.mine()
        rec = self.p.receipt(r["hash"])
        self.assertEqual(rec["status"], "verified")
        self.assertEqual(rec["salt"], r["salt"])
        receipt = json.dumps(rec["receipt"])
        ok = self.p.verify_receipt(receipt, text=text, salt=r["salt"])
        self.assertTrue(ok["valid"] and ok["text_matches"])
        bad = self.p.verify_receipt(receipt, text=text.replace("0.7", "0.9"), salt=r["salt"])
        self.assertFalse(bad["valid"])

    def test_unsalted_hash_and_errors(self):
        h = hashlib.sha256(b"model weights v1").hexdigest()
        self.assertEqual(self.p.notarize(hash=h)["hash"], h)
        self.assertRaises(bp.PayError, self.p.notarize, text="a", hash=h)
        self.assertRaises(bp.PayError, self.p.notarize)
        self.assertRaises(bp.PayError, self.p.notarize, hash="zz")
        with self.assertRaises(bp.PayError) as cm:                       # a retry with text would re-salt
            self.p.notarize(text="again", payment="pa_000000000000")
        self.assertIn("give the hash", str(cm.exception))
        bad = self.p.verify_receipt(json.dumps({"hash": h, "root": h, "tx": h, "path": []}), text="x", salt="zz")
        self.assertEqual((bad["valid"], bad["why"][:4]), (False, "salt"))

    def test_notary_is_not_trusted(self):
        h = hashlib.sha256(b"x").hexdigest()
        self.p.notarize(hash=h)
        self.n.anchor_once(); self.c.mine()
        real = self.n.receipt
        self.n.receipt = lambda x: dict(real(x), root="ee" * 32, path=[])  # a lying notary
        r = self.p.receipt(h)
        self.assertEqual(r["status"], "invalid")

    def test_audit_chain_and_policy(self):
        self.p.store.audit("a", x=1); self.p.store.audit("b", x=2); self.p.store.audit("c", x=3)
        v = self.p.store.verify_audit()
        self.assertTrue(v["intact"])
        self.assertEqual(v["head"], self.p.store.audit_head())
        path = os.path.join(self.dir, "agent", "audit.jsonl")
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
        with open(path, "w", encoding="utf-8") as f:                     # edit one record
            f.write("\n".join([lines[0], lines[1].replace('"x": 2', '"x": 9'), lines[2]]) + "\n")
        self.assertFalse(self.p.store.verify_audit()["intact"])
        with open(path, "w", encoding="utf-8") as f:                     # delete one record
            f.write("\n".join([lines[0], lines[2]]) + "\n")
        self.assertIn("deleted", " ".join(self.p.store.verify_audit()["problems"]))
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        h1 = self.p.policy_hash()
        for key, val in (("max_per_day_bcn", "51"), ("message_approval", "always"), ("allowlist", {"x": "y"})):
            old = self.p.cfg[key]
            self.p.cfg[key] = val
            self.assertNotEqual(self.p.policy_hash(), h1, key)            # every rule is in the hash
            self.p.cfg[key] = old
        self.assertEqual(self.p.policy_hash(), h1)
        res = self.p.anchor_own()
        self.assertEqual({res["policy"]["status"], res["audit-log"]["status"]}, {"submitted"})
        self.n.anchor_once(); self.c.mine()
        self.p.anchor_own()                                              # second run collects the receipts
        st = self.p.status()
        self.assertEqual(st["policy_hash"], h1)
        self.assertEqual(st["policy_anchored"]["status"], "verified")


if __name__ == "__main__":
    unittest.main(verbosity=1)
