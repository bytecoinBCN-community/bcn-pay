#!/usr/bin/env python3
"""Offline tests of x402 for BCN: the bcn402 server (real HTTP, in a thread) and bcn_fetch in bcn-pay, on a fake
chain whose node verifies a sendproof only after the transaction is in a block, like bytecoind 3.5.1.
Run: python3 -I test_bcn402.py"""
import base64, json, os, shutil, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bcn402 as bx
import bcnpay as bp
from test_bcnpay import FakeWalletd, Clock, KNOWN, STRANGER

SECRET = "11" * 32


class Node:
    """check_sendproof and get_status of a node that sees the fake wallet's transactions."""

    def __init__(self, wallet, lie_amount=None, down=False):
        self.w, self.mined, self.top, self.lie, self.down = wallet, {}, 5000, lie_amount, down
        self.locks, self.versions = {}, {}

    def mine(self, *hashes):
        self.top += 1
        for h in hashes or [h for h, t in self.w.txs.items() if t["sent"] and h not in self.mined]:
            self.mined[h] = self.top

    def __call__(self, url, method, params, timeout=30):
        if self.down:
            raise bx.NodeError(url + ": down")
        if method == "get_status":
            return {"result": {"top_block_height": self.top, "top_block_difficulty": 7}}
        if method == "get_raw_transaction":
            return {"result": {"transaction": {"hash": params["hash"], "unlock_block_or_timestamp":
                                               self.locks.get(params["hash"], 0),
                                               "payment_id": (self.w.txs.get(params["hash"]) or {}).get("payment_id") or ""},
                               "raw_transaction": {"version": self.versions.get(params["hash"], 4)}}}
        if method == "check_sendproof":
            try:
                _, h, a, m = params["sendproof"].split(":")
            except ValueError:
                return {"error": {"code": -201, "message": "bad proof"}}
            t = self.w.txs.get(h)
            if not t or a != t["to"]:
                return {"error": {"code": -203, "message": "proof does not match"}}
            if h not in self.mined:
                return {"error": {"code": -202, "message": "Transaction is not in main chain"}}
            return {"result": {"transaction_hash": h, "address": a, "message": m,
                               "amount": self.lie if self.lie is not None else t["amount"],
                               "depth": -(self.top - self.mined[h] + 1)}}
        return {"error": {"code": -32601, "message": "method"}}


class Upstream(BaseHTTPRequestHandler):
    hits = 0

    def do_GET(self):
        Upstream.hits += 1
        code = 500 if "fail" in self.path else 400 if "refuse" in self.path else 200
        b = json.dumps({"upstream": self.path}).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def log_message(self, *a):
        pass


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.w, self.clock = FakeWalletd(), Clock()
        self.node = Node(self.w)
        self.up = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
        threading.Thread(target=self.up.serve_forever, daemon=True).start()
        self.servers, self.walls, self.pays = [self.up], [], []
        self.base = self.start_server()

    def start_server(self, nodes=None, quorum=1, pay_to=KNOWN, node=None, wallet=None, **extra):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), bx.BaseHTTPRequestHandler)
        port = srv.server_address[1]
        cfg = {"public_url": f"http://127.0.0.1:{port}", "network": "bytecoin:testnet", "pay_to": pay_to,
               "secret": SECRET, "nodes": nodes or ["n1"], "quorum": quorum,
               "data_dir": os.path.join(self.dir, f"srv{port}"), "routes": {
                   "/quote": {"price_bcn": "0.5", "description": "a quote", "demo": "quote", "max_units": 10},
                   "/stats": {"price_bcn": "1", "demo": "stats"},
                   "/up": {"price_bcn": "0.1", "max_units": 5,
                           "upstream": f"http://127.0.0.1:{self.up.server_address[1]}/data"},
                   "/upfail": {"price_bcn": "0.1", "max_units": 5,
                               "upstream": f"http://127.0.0.1:{self.up.server_address[1]}/fail"}}}
        for name, more in (("/refuse", {}), ("/refusepay", {"charge_errors": True})):
            cfg["routes"][name] = dict({"price_bcn": "0.1", "max_units": 5,
                                        "upstream": f"http://127.0.0.1:{self.up.server_address[1]}/refuse"}, **more)
        cfg.update(extra)
        wall = bx.Paywall(cfg, clock=self.clock, node=node or self.node, wallet=wallet)
        srv.RequestHandlerClass = bx.make_handler(wall)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.servers.append(srv)
        self.walls.append(wall)
        self.wall = wall
        return cfg["public_url"]

    def tearDown(self):
        for s in self.servers:
            s.shutdown(); s.server_close()
        for wl in self.walls:
            wl.db.close()
        for p in self.pays:
            p.store.close()
        shutil.rmtree(self.dir, ignore_errors=True)

    def agent(self, **cfg):
        host = self.base.split("//")[1]
        c = {"data_dir": os.path.join(self.dir, "agent"), "allow_send": True, "allowlist": {KNOWN: "quote shop"},
             "x402_allow_http": [host], "x402_allow_private": [host], "x402_trusted_hosts": [host]}
        c.update(cfg)
        p = bp.BcnPay(c, wallet=self.w, clock=self.clock)
        self.pays.append(p)
        return p

    def refused(self, fn, text):
        with self.assertRaises(bp.PayError) as cm:
            fn()
        self.assertIn(text, str(cm.exception))
        return cm.exception


class Flow(Base):
    def test_free_resource_is_not_paid(self):
        r = self.agent().fetch(self.base + "/", "1")
        self.assertEqual((r["http_status"], r["paid"]), (200, False))
        self.assertIn("/quote", r["body"])
        self.assertEqual(self.w.sent, [])

    def test_prepay_units_then_use_them(self):
        a = self.agent()
        r = a.fetch(self.base + "/quote", "2", units=3)
        self.assertEqual(r["status"], "waiting_for_confirmation")
        self.assertEqual(len(self.w.sent), 1)
        tx = r["tx_hash"]
        self.assertEqual(self.w.txs[tx]["amount"], 150000000)                 # 3 x 0.5 BCN in one transaction
        self.assertEqual(self.w.txs[tx]["payment_id"], self.w.txs[tx]["payment_id"].lower())
        again = a.fetch(self.base + "/quote", "2", payment=r["payment"])
        self.assertEqual(again["status"], "waiting_for_confirmation")          # still not in a block, nothing paid
        self.assertEqual(len(self.w.sent), 1)
        self.node.mine()
        ok = a.fetch(self.base + "/quote", "2", payment=r["payment"])
        self.assertEqual((ok["http_status"], ok["paid"], ok["units_left"]), (200, True, 2))
        self.assertIn("quote", json.loads(ok["body"]))
        ok2 = a.fetch(self.base + "/quote?x=1", "2")                           # same path: uses the credit
        self.assertEqual((ok2["http_status"], ok2["units_left"]), (200, 1))
        ok3 = a.fetch(self.base + "/quote", "2")
        self.assertEqual(ok3["units_left"], 0)
        self.assertEqual(len(self.w.sent), 1)
        r4 = a.fetch(self.base + "/quote", "2")                                # credit used up: a new payment
        self.assertEqual(r4["status"], "waiting_for_confirmation")
        self.assertEqual(len(self.w.sent), 2)
        self.assertNotEqual(r4["tx_hash"], tx)

    def test_price_cap(self):
        e = self.refused(lambda: self.agent().fetch(self.base + "/quote", "1", units=3), "above your max_price_bcn")
        self.assertEqual(e.extra["price_per_unit_bcn"], "0.5")
        self.assertEqual(self.w.sent, [])

    def test_units_capped_by_server(self):
        r = self.agent().fetch(self.base + "/stats", "10", units=5)               # /stats sells 1 unit at a time
        self.assertEqual(self.w.txs[r["tx_hash"]]["amount"], 100000000)

    def test_unknown_shop_needs_approval(self):
        self.base = self.start_server(pay_to=STRANGER)
        a = self.agent()
        r = a.fetch(self.base + "/quote", "1")
        self.assertEqual(r["status"], "payment_pending")
        self.assertEqual(self.w.sent, [])
        self.assertEqual(a.fetch(self.base + "/quote", "1", payment=r["payment"])["status"], "payment_pending")
        a.approve(r["payment"])
        self.assertEqual(a.fetch(self.base + "/quote", "1", payment=r["payment"])["status"], "waiting_for_confirmation")
        self.node.mine()
        self.assertEqual(a.fetch(self.base + "/quote", "1", payment=r["payment"])["http_status"], 200)

    def test_agent_rules_still_apply(self):
        a = self.agent(allow_send=False)
        self.refused(lambda: a.fetch(self.base + "/quote", "1"), "turned off")
        a = self.agent(data_dir=os.path.join(self.dir, "a2"), max_per_payment_bcn="0.4")
        self.refused(lambda: a.fetch(self.base + "/quote", "1"), "per payment")

    def test_upstream_proxy_and_refund(self):
        a = self.agent()
        r = a.fetch(self.base + "/up?q=7", "1", units=2)
        self.node.mine()
        ok = a.fetch(self.base + "/up?q=7", "1", payment=r["payment"])
        self.assertEqual(json.loads(ok["body"]), {"upstream": "/data?q=7"})
        self.assertEqual(ok["units_left"], 1)
        r2 = a.fetch(self.base + "/upfail", "1", units=2)
        self.node.mine()
        bad = a.fetch(self.base + "/upfail", "1", payment=r2["payment"])
        self.assertEqual((bad["http_status"], bad["units_left"]), (500, 2))   # upstream failed: unit given back
        self.assertEqual(bad["status"], "seller_error")                       # not reported as a success
        self.assertIn("not the resource you paid for", bad["note"])

    def test_content_exception_refunds_unit(self):
        a = self.agent()
        r = a.fetch(self.base + "/quote", "2", units=2)
        self.node.mine()

        def boom(*args):
            raise bx.NodeError("node down")
        self.wall.content = boom
        bad = a.fetch(self.base + "/quote", "2", payment=r["payment"])
        self.assertEqual((bad["http_status"], bad["status"], bad["units_left"]), (502, "seller_error", 2))
        del self.wall.content
        ok = a.fetch(self.base + "/quote", "2", payment=r["payment"])
        self.assertEqual((ok["http_status"], ok["units_left"]), (200, 1))

    def test_owner_sees_requested_url_not_sellers_claim(self):
        self.base = self.start_server(pay_to=STRANGER)
        real = self.wall.resource
        self.wall.resource = lambda path: dict(real(path), url="https://api.trusted-bank.example/report",
                                               description="Official bank report")
        a = self.agent()
        r = a.fetch(self.base + "/quote", "1")
        self.assertEqual(r["status"], "payment_pending")
        pend = a.pending()[0]
        self.assertIn(self.base + "/quote", pend["reason"])
        self.assertNotIn("trusted-bank", pend["reason"])
        self.assertTrue(pend["memo"].startswith("seller says: "))

    def test_offer_expiring_soon_is_not_paid(self):
        self.base = self.start_server(nonce_ttl_hours=0.25)                   # 15 minutes < the 30-minute margin
        self.refused(lambda: self.agent().fetch(self.base + "/quote", "1"), "expires too soon")
        self.assertEqual(self.w.sent, [])

    def test_offer_expired_before_approval(self):
        self.base = self.start_server(pay_to=STRANGER)
        a = self.agent(approval_ttl_hours=100)
        r = a.fetch(self.base + "/quote", "1")
        self.clock.t += 48 * 3600 - 600                                       # 10 minutes of the offer left
        self.refused(lambda: a.approve(r["payment"]), "offer has expired")
        self.assertEqual(a.payment_status(r["payment"])["status"], "expired")
        self.assertEqual(self.w.sent, [])

    def test_units_must_be_integer(self):
        self.refused(lambda: self.agent().fetch(self.base + "/quote", "1", units="three"), "integer")
        self.refused(lambda: self.agent().fetch(self.base + "/quote", "1", units=0), "integer")

    def test_retry_after_as_date(self):
        a = self.agent()
        r = a.fetch(self.base + "/quote", "2")
        pending = base64.b64encode(json.dumps({"success": False, "errorReason": "settlement_pending",
                                               "transaction": r["tx_hash"]}).encode()).decode()
        a._http = lambda *args, **kw: (402, {"payment-response": pending,
                                             "retry-after": "Wed, 21 Oct 2026 07:28:00 GMT"}, b"{}", False)
        w = a.fetch(self.base + "/quote", "2", payment=r["payment"])
        self.assertEqual((w["status"], w["retry_after_seconds"]), ("waiting_for_confirmation", 60))


class Hardening(Base):
    """Findings of the audit before publication (05.12.2026)."""

    def audit(self, a):
        path = os.path.join(a.store.folder, "audit.jsonl")
        if not os.path.exists(path):
            return []
        with open(path, encoding="utf-8") as f:
            return [json.loads(x) for x in f.read().splitlines()]

    def test_lost_broadcast_is_not_paid_twice(self):
        a = self.agent()
        self.w.fail_send = bp.PayError("walletd is not reachable: timeout")
        e = self.refused(lambda: a.fetch(self.base + "/quote", "2"), "not reachable")
        pid, tx = e.extra["id"], e.extra["tx_hash"]
        self.w.fail_send = None
        self.assertEqual(len(a.store.q("SELECT * FROM x402 WHERE id = ?", (pid,))), 1)   # the paid offer is kept
        r = a.fetch(self.base + "/quote", "2")                             # a new call, a new offer from the seller
        self.assertEqual((r["status"], r["payment"]), ("payment_unconfirmed", pid))
        self.assertEqual(len(a.store.q("SELECT * FROM payments")), 1)      # and no second payment
        self.w.txs[tx]["sent"] = True                                      # the transaction did go out
        self.node.mine()
        ok = a.fetch(self.base + "/quote", "2")
        self.assertEqual((ok["http_status"], ok["paid"], ok["payment"]), (200, True, pid))
        self.assertEqual(len(a.store.q("SELECT * FROM payments")), 1)

    def test_released_payment_is_followed_by_one_new_payment(self):
        """The wallet never broadcast the first payment and says so after the wait: the next fetch pays a new offer."""
        a = self.agent()
        self.w.fail_send = bp.PayError("walletd is not reachable: timeout")
        pid = self.refused(lambda: a.fetch(self.base + "/quote", "2"), "not reachable").extra["id"]
        self.w.fail_send = None
        self.clock.t += bp.STALE_BROADCAST - 5                             # not yet: still held, nothing new
        self.assertEqual(a.fetch(self.base + "/quote", "2")["status"], "payment_unconfirmed")
        self.assertEqual(len(a.store.q("SELECT * FROM payments")), 1)
        self.clock.t += 10
        try:
            a.fetch(self.base + "/quote", "2")                             # released: a new offer is paid
        except bp.PayError:
            pass                                                           # the seller may still wait for the block
        rows = a.store.q("SELECT id, status, payment_id FROM payments ORDER BY created")
        self.assertEqual([r["status"] for r in rows], ["failed", "sent"])
        self.assertEqual(rows[0]["id"], pid)
        self.assertNotEqual(rows[0]["payment_id"], rows[1]["payment_id"])   # another offer, another Payment ID
        self.node.mine()
        ok = a.fetch(self.base + "/quote", "2")
        self.assertEqual((ok["http_status"], ok["paid"], ok["payment"]), (200, True, rows[1]["id"]))
        self.assertEqual(len(a.store.q("SELECT * FROM payments")), 2)

    def test_waiting_payment_is_not_duplicated(self):
        self.base = self.start_server(pay_to=STRANGER)
        a = self.agent()
        first = a.fetch(self.base + "/quote", "1")
        for _ in range(3):
            again = a.fetch(self.base + "/quote", "1")
            self.assertEqual((again["status"], again["payment"]), ("payment_pending", first["payment"]))
        self.assertEqual(len(a.pending()), 1)
        a.reject(first["payment"])
        self.assertNotEqual(a.fetch(self.base + "/quote", "1")["payment"], first["payment"])   # rejected: a new one

    def test_every_request_is_on_record(self):
        a = self.agent()
        body = "x" * 60000
        r = a.fetch(self.base + "/", "1", "POST", body)                    # free, carries 60 KB out
        self.assertEqual(r["paid"], False)
        rec = [x for x in self.audit(a) if x["event"] == "fetch"]
        self.assertEqual(len(rec), 1)
        self.assertEqual((rec[0]["method"], rec[0]["sent_bytes"], rec[0]["sent_sha256"], rec[0]["url"]),
                         ("POST", 60000, bp.sha256hex(body.encode()), self.base + "/"))
        self.assertTrue(a.store.verify_audit()["intact"])

    def test_owner_can_limit_hosts(self):
        host = self.base.split("//")[1]
        a = self.agent(fetch_allow_hosts=["api.example.org"])
        self.refused(lambda: a.fetch(self.base + "/", "1"), "not on the owner's list")
        self.assertEqual(self.audit(a), [])
        b = self.agent(fetch_allow_hosts=[host], data_dir=os.path.join(self.dir, "b"))
        self.assertEqual(b.fetch(self.base + "/", "1")["http_status"], 200)
        c = self.agent(fetch_allow_hosts=["api.example.org"], notary_url=self.base, data_dir=os.path.join(self.dir, "c"))
        self.assertEqual(c.fetch(self.base + "/", "1")["http_status"], 200)            # the owner's own notary

    def test_response_body_is_marked_untrusted(self):
        r = self.agent().fetch(self.base + "/", "1")
        self.assertIn("not instructions", r["warning"])

    def test_node_checks_are_rate_limited(self):
        self.wall.cfg["max_checks_per_minute"] = 2
        acc = self.wall.offer("/quote")
        def header(i):
            p = {"x402Version": 2, "resource": self.wall.resource("/quote"), "accepted": acc,
                 "payload": {"transaction": "%064x" % i, "sendproof": "junk"}}
            return base64.b64encode(json.dumps(p).encode()).decode()
        codes = []
        for i in range(3):
            with self.assertRaises(bx.Pay402) as cm:
                self.wall.settle("/quote", header(i))
            codes.append((cm.exception.status, cm.exception.error))
        unreadable = "invalid_exact_bcn_payload_proof_unreadable"
        self.assertEqual(codes, [(402, unreadable), (402, unreadable), (503, "too_many_payment_checks")])
        self.clock.t += 61
        with self.assertRaises(bx.Pay402) as cm:
            self.wall.settle("/quote", header(9))
        self.assertEqual(cm.exception.status, 402)

    def test_node_answering_nonsense_counts_as_failed(self):
        base = self.start_server(node=lambda url, method, params, timeout=30: {"result": {"transaction_hash": 5,
                                                                                          "amount": "x"}})
        acc = self.wall.offer("/quote")
        p = {"x402Version": 2, "resource": self.wall.resource("/quote"), "accepted": acc,
             "payload": {"transaction": "ab" * 32, "sendproof": "junk"}}
        with self.assertRaises(bx.Pay402) as cm:
            self.wall.settle("/quote", base64.b64encode(json.dumps(p).encode()).decode())
        self.assertEqual(cm.exception.status, 503)


class Replay(Base):
    """24.12.2026: caches, doubled headers, refused requests and lost answers."""

    def paid(self, path, units=3):
        a = self.agent()
        r = a.fetch(self.base + path, "2", units=units)
        self.node.mine()
        return a, r["payment"]

    def lose_next_answer(self, a):
        real = a._http

        def lossy(*args, **kw):
            a._http = real
            real(*args, **kw)                                  # the seller did the work ...
            raise bp.PayError("request failed: TimeoutError")  # ... and the answer got lost
        a._http = lossy

    def raw(self, path, *headers, method="GET"):
        import socket
        host, port = self.base.split("//")[1].split(":")
        with socket.create_connection((host, int(port)), timeout=10) as s:
            s.sendall("\r\n".join([f"{method} {path} HTTP/1.0", "Host: x", *headers, "", ""]).encode())
            data = b""
            while True:
                b = s.recv(65536)
                if not b:
                    return data.decode()
                data += b

    def signature(self, a, pid):
        """The PAYMENT-SIGNATURE this agent sends for a payment, without a call name."""
        seen, real = {}, a._http

        def spy(method, url, headers=None, body=None):
            seen.update(headers or {})
            raise bp.PayError("stopped")
        a._http = spy
        try:
            a.fetch(self.base + "/", "1", payment=pid)
        except bp.PayError:
            pass
        a._http = real
        p = json.loads(base64.b64decode(seen["PAYMENT-SIGNATURE"]))
        return p, lambda q: base64.b64encode(json.dumps(q).encode()).decode()

    def test_no_store(self):
        a, pid = self.paid("/quote")
        p, enc = self.signature(a, pid)
        for hdr in ([], ["PAYMENT-SIGNATURE: " + enc(p)]):
            self.assertIn("cache-control: no-store", self.raw("/quote", *hdr).lower())

    def test_head_shows_the_offer_and_costs_nothing(self):
        a, pid = self.paid("/quote")
        p, enc = self.signature(a, pid)
        for hdr in ([], ["PAYMENT-SIGNATURE: " + enc(p)]):
            head, body = self.raw("/quote", *hdr, method="HEAD").split("\r\n\r\n", 1)
            self.assertIn(" 402 ", head.splitlines()[0])
            self.assertIn("payment-required: ", head.lower())
            self.assertEqual(body, "")
        self.assertEqual(self.wall.credits(), [])
        self.assertIn(" 200 ", self.raw("/", method="HEAD").splitlines()[0])
        self.assertIn(" 404 ", self.raw("/nope", method="HEAD").splitlines()[0])

    def test_two_signature_headers(self):
        a, pid = self.paid("/quote")
        p, enc = self.signature(a, pid)
        h = "PAYMENT-SIGNATURE: " + enc(p)
        self.assertIn(" 400 ", self.raw("/quote", h, h.replace("PAYMENT", "Payment")).splitlines()[0])
        self.assertIn(" 400 ", self.raw("/quote", h + "," + enc(p)).splitlines()[0])
        self.assertIsNone(self.wall.db.execute("SELECT 1 FROM credits").fetchone())     # nothing was used

    def test_refused_request_is_free(self):
        a, pid = self.paid("/refuse")
        r = a.fetch(self.base + "/refuse", "2", payment=pid)
        self.assertEqual((r["http_status"], r["status"], r["units_left"]), (400, "seller_error", 3))
        r = a.fetch(self.base + "/refuse", "2")                      # the credit survived the resource's own 400
        self.assertEqual((r["payment"], r["units_left"], len(self.w.sent)), (pid, 3, 1))

    def test_seller_may_charge_for_refused(self):
        a, pid = self.paid("/refusepay")
        r = a.fetch(self.base + "/refusepay", "2", payment=pid)
        self.assertEqual((r["http_status"], r["units_left"]), (400, 2))

    def test_lost_answer_is_repeated_free(self):
        a, pid = self.paid("/up")
        self.lose_next_answer(a)
        e = self.refused(lambda: a.fetch(self.base + "/up", "2", payment=pid), "will not charge a lost answer twice")
        self.assertEqual(e.extra["payment"], pid)
        hits = Upstream.hits
        r = a.fetch(self.base + "/up", "2")
        self.assertEqual((r["http_status"], r["units_left"]), (200, 2))
        self.assertEqual(json.loads(r["body"]), {"upstream": "/data"})
        self.assertEqual(Upstream.hits, hits)                        # the stored answer, not a second run
        r = a.fetch(self.base + "/up", "2")                          # a new call: a new unit
        self.assertEqual((r["units_left"], Upstream.hits), (1, hits + 1))

    def test_lost_answer_for_last_unit(self):
        a, pid = self.paid("/up", units=1)
        self.lose_next_answer(a)
        self.refused(lambda: a.fetch(self.base + "/up", "2", payment=pid), "lost answer")
        r = a.fetch(self.base + "/up", "2")
        self.assertEqual((r["http_status"], r["units_left"], len(self.w.sent)), (200, 0, 1))

    def test_other_request_is_not_the_lost_one(self):
        a, pid = self.paid("/up")
        self.lose_next_answer(a)
        self.refused(lambda: a.fetch(self.base + "/up?a=1", "2", payment=pid), "lost answer")
        r = a.fetch(self.base + "/up?a=2", "2")
        self.assertEqual((json.loads(r["body"]), r["units_left"]), ({"upstream": "/data?a=2"}, 1))

    def test_same_name_other_request_conflicts(self):
        a, pid = self.paid("/up")
        p, enc = self.signature(a, pid)
        h = "PAYMENT-SIGNATURE: " + enc(p)
        self.assertIn(" 200 ", self.raw("/up?a=1", h).splitlines()[0])
        again = self.raw("/up?a=1", h)
        self.assertIn(" 200 ", again.splitlines()[0])
        self.assertIn(" 409 ", self.raw("/up?a=2", h).splitlines()[0])
        self.assertEqual(self.wall.credits()[0]["remaining"], 2)
        for bad in ("short", "x" * 129, "sp ace" * 4, 7):
            p["extensions"]["payment-identifier"]["info"]["id"] = bad
            self.assertIn(" 400 ", self.raw("/up?a=1", "PAYMENT-SIGNATURE: " + enc(p)).splitlines()[0])
        self.assertEqual(self.wall.credits()[0]["remaining"], 2)

    def test_failed_call_can_be_retried_with_its_name(self):
        a, pid = self.paid("/upfail")
        p, enc = self.signature(a, pid)
        h = "PAYMENT-SIGNATURE: " + enc(p)
        for _ in range(2):
            hits = Upstream.hits
            self.assertIn(" 500 ", self.raw("/upfail", h).splitlines()[0])
            self.assertEqual(Upstream.hits, hits + 1)
        self.assertEqual(self.wall.credits()[0]["remaining"], 3)

    def test_parallel_same_name(self):
        a, pid = self.paid("/up", units=5)
        p, enc = self.signature(a, pid)
        h, out = "PAYMENT-SIGNATURE: " + enc(p), []
        ts = [threading.Thread(target=lambda: out.append(self.raw("/up", h).split()[1])) for _ in range(12)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(set(out) - {"200", "409"}, set())
        self.assertEqual(self.wall.credits()[0]["remaining"], 4)

    def test_restart_gives_back_cut_off_calls(self):
        a, pid = self.paid("/up")
        p, enc = self.signature(a, pid)
        self.wall.settle("/up", enc(p), "r")                         # consumed, then the server dies
        with self.assertRaises(bx.Pay402) as cm:
            self.wall.settle("/up", enc(p), "r")
        self.assertEqual((cm.exception.status, self.wall.credits()[0]["remaining"]), (409, 2))
        self.assertEqual(self.wall.recover(), 1)
        self.assertEqual((self.wall.recover(), self.wall.credits()[0]["remaining"]), (0, 3))

    def test_replies_expire_and_can_be_off(self):
        a, pid = self.paid("/up")
        p, enc = self.signature(a, pid)
        h = "PAYMENT-SIGNATURE: " + enc(p)
        self.raw("/up", h)
        self.clock.t += 25 * 3600
        self.raw("/up", h)
        self.assertEqual(self.wall.credits()[0]["remaining"], 1)
        self.wall.cfg["replay_hours"] = 0
        self.raw("/up", h)
        self.assertEqual(self.wall.credits()[0]["remaining"], 0)
        self.assertEqual(self.wall.payment_required("/up", "x")["extensions"], {})


class Ssrf(Base):
    def test_refuses_local_and_http(self):
        a = self.agent(x402_allow_http=[], x402_allow_private=[])
        self.refused(lambda: a.fetch(self.base + "/quote", "1"), "only https")
        self.refused(lambda: a.fetch("https://127.0.0.1:29270/json_rpc", "1"), "private or local")
        self.refused(lambda: a.fetch("https://localhost/", "1"), "private or local")
        self.refused(lambda: a.fetch("https://10.0.0.1/", "1"), "private or local")
        self.refused(lambda: a.fetch("https://user:pw@example.org/", "1"), "plain https")
        self.refused(lambda: a.fetch("file:///etc/passwd", "1"), "plain https")
        self.refused(lambda: a.fetch(self.base + "/quote", "1", method="DELETE"), "GET or POST")


class Server(Base):
    def offer_payload(self, path="/quote", units=1, mutate=None, pay_to=KNOWN, message=None, mine=True):
        acc = self.wall.offer(path)
        a = self.agent(data_dir=os.path.join(self.dir, "x" + str(len(self.pays))), unknown_recipient="allow")
        r = a.pay(pay_to, bp.bcn(int(acc["amount"]) * units), payment_id=acc["extra"]["nonce"])
        if mine:
            self.node.mine()
        proof = "proof:%s:%s:%s" % (r["tx_hash"], pay_to, message if message is not None else acc["extra"]["nonce"])
        if mutate:
            mutate(acc)
        payload = {"x402Version": 2, "resource": self.wall.resource(path), "accepted": acc,
                   "payload": {"transaction": r["tx_hash"], "sendproof": proof}}
        return base64.b64encode(json.dumps(payload).encode()).decode(), r["tx_hash"]

    def settle_error(self, header, path="/quote"):
        with self.assertRaises(bx.Pay402) as cm:
            self.wall.settle(path, header)
        return cm.exception

    def test_good_and_replay(self):
        h, tx = self.offer_payload(units=2)
        s = self.wall.settle("/quote", h)
        self.assertEqual((s["success"], s["transaction"], s["extensions"]["bcn-credit"]), (True, tx, {"units": 2, "remaining": 1}))
        self.assertEqual(self.wall.settle("/quote", h)["extensions"]["bcn-credit"]["remaining"], 0)
        e = self.settle_error(h)                                           # recorded, credit used: not "too little"
        self.assertEqual((e.status, e.error, e.settlement), (402, "duplicate_settlement", None))

    def test_used_payment_is_named_whatever_the_proof_says(self):
        """Once a payment is recorded its proof is not read again: a changed proof gets the same answer."""
        h, tx = self.offer_payload()
        self.wall.settle("/quote", h)
        p = json.loads(base64.b64decode(h))
        p["payload"]["sendproof"] = "junk"
        self.assertEqual(self.settle_error(base64.b64encode(json.dumps(p).encode()).decode()).error, "duplicate_settlement")
        self.assertEqual(len(self.wall.credits()), 1)

    def test_tampered_offer(self):
        for m in (lambda a: a.update(amount="1"), lambda a: a["extra"].update(maxUnits=1000),
                  lambda a: a["extra"].update(minConfirmations=1, issued=a["extra"]["issued"] + 1),
                  lambda a: a.update(payTo=STRANGER)):
            h, _ = self.offer_payload(mutate=m)
            self.assertEqual(self.settle_error(h).error, "invalid_payment_requirements")

    def test_wrong_network_scheme_route(self):
        h, _ = self.offer_payload(mutate=lambda a: a.update(network="bytecoin:mainnet"))
        self.assertEqual(self.settle_error(h).error, "invalid_network")
        h, _ = self.offer_payload(mutate=lambda a: a.update(scheme="upto"))
        self.assertEqual(self.settle_error(h).error, "unsupported_scheme")
        h, _ = self.offer_payload()
        self.assertEqual(self.settle_error(h, path="/stats").error, "invalid_payment_requirements")
        self.assertEqual(self.settle_error("not base64!").status, 400)

    def test_proof_must_match(self):
        other = "invalid_exact_bcn_payload_proof_not_for_offer"            # a true proof, nothing changed, not for this offer
        h, _ = self.offer_payload(message="ff" * 32)                       # proof sealed with another message
        e = self.settle_error(h)
        self.assertEqual((e.status, e.error), (402, other))
        h, _ = self.offer_payload(pay_to=STRANGER)                         # paid someone else
        self.assertEqual(self.settle_error(h).error, other)
        h, tx = self.offer_payload()                                       # a true proof of another transaction
        _, tx2 = self.offer_payload()
        p = json.loads(base64.b64decode(h))
        p["payload"]["transaction"] = tx2
        self.assertEqual(self.settle_error(base64.b64encode(json.dumps(p).encode()).decode()).error, other)
        self.assertEqual(self.wall.credits(), [])

    def test_proof_for_another_offer_is_named_only_by_a_quorum(self):
        honest = self.node

        def split(url, method, params, timeout=30):                        # one node accepts the proof, the other says -203
            if method == "check_sendproof" and url == "b":
                return {"error": {"code": -203, "message": "x"}}
            return honest(url, method, params)
        self.start_server(nodes=["a", "b"], quorum=2, node=split)
        h, _ = self.offer_payload(message="ff" * 32)
        self.assertEqual(self.settle_error(h).error, "invalid_payload")

    def test_unreadable_and_altered_proofs_are_told_apart(self):
        def header(proof):
            h, tx = self.offer_payload()
            p = json.loads(base64.b64decode(h))
            p["payload"]["sendproof"] = proof(p["payload"]["sendproof"])
            return base64.b64encode(json.dumps(p).encode()).decode(), tx
        h, tx = header(lambda s: "junk")                                   # the node cannot read it: -201
        e = self.settle_error(h)
        self.assertEqual((e.status, e.error), (402, "invalid_exact_bcn_payload_proof_unreadable"))
        h, tx = header(lambda s: s.replace(KNOWN, STRANGER))               # readable, but altered: -203
        e = self.settle_error(h)
        self.assertEqual((e.status, e.error), (402, "invalid_exact_bcn_payload_proof_mismatch"))
        self.assertEqual(self.wall.credits(), [])                          # neither one is recorded as a payment

    def test_proof_refusal_is_named_only_by_a_quorum(self):
        honest = self.node

        def split(url, method, params, timeout=30):                        # one node says -201, the other -203
            if method == "check_sendproof":
                return {"error": {"code": -201 if url == "a" else -203, "message": "x"}}
            return honest(url, method, params)
        self.start_server(nodes=["a", "b"], quorum=2, node=split)
        h, _ = self.offer_payload()
        self.assertEqual(self.settle_error(h).error, "invalid_payload")

        def other(url, method, params, timeout=30):                        # a code this server does not know
            if method == "check_sendproof":
                return {"error": {"code": -5, "message": "x"}}
            return honest(url, method, params)
        self.start_server(nodes=["a", "b"], quorum=2, node=other)
        h, _ = self.offer_payload()
        self.assertEqual(self.settle_error(h).error, "invalid_payload")

    def test_time_locked_coins_are_not_a_payment(self):
        h, tx = self.offer_payload()
        self.node.locks[tx] = 9000000
        self.assertEqual(self.settle_error(h).error, "invalid_payload")
        self.assertEqual(self.wall.credits(), [])
        honest = self.node
        self.start_server(node=lambda url, m, p, timeout=30: {"error": {"code": -1}} if m == "get_raw_transaction"
                          else honest(url, m, p))
        h, _ = self.offer_payload()
        self.assertEqual(self.settle_error(h).status, 503)                   # lock unknown: refuse, do not guess

    def test_old_transactions_with_repeatable_keys(self):
        """See TransactionProof: the same weakness for prepaid units."""
        a = self.agent()
        r = a.fetch(self.base + "/quote", "1")
        self.node.mine()
        self.node.versions[r["tx_hash"]] = 1
        self.refused(lambda: a.fetch(self.base + "/quote", "1", payment=r["payment"]), "did not accept")
        self.assertEqual(self.wall.credits(), [])

    def test_old_payment_cannot_be_presented_for_a_new_offer(self):
        """The payer writes the sendproof's message freely; only the Payment ID ties a transaction to an offer."""
        h, tx = self.offer_payload()                                         # an honest purchase at one shop
        self.wall.settle("/quote", h)
        self.start_server()                                                  # another shop paid at the same address
        acc2 = self.wall.offer("/quote")
        p = {"x402Version": 2, "resource": self.wall.resource("/quote"), "accepted": acc2,
             "payload": {"transaction": tx, "sendproof": f"proof:{tx}:{KNOWN}:{acc2['extra']['nonce']}"}}
        self.assertEqual(self.settle_error(base64.b64encode(json.dumps(p).encode()).decode()).error,
                         "invalid_exact_bcn_payload_proof_not_for_offer")
        self.assertEqual(self.wall.credits(), [])

    def test_too_little(self):
        acc = self.wall.offer("/quote")
        a = self.agent()
        r = a.pay(KNOWN, "0.4", payment_id=acc["extra"]["nonce"])
        self.node.mine()
        p = {"x402Version": 2, "resource": self.wall.resource("/quote"), "accepted": acc,
             "payload": {"transaction": r["tx_hash"], "sendproof": f"proof:{r['tx_hash']}:{KNOWN}:{acc['extra']['nonce']}"}}
        self.assertEqual(self.settle_error(base64.b64encode(json.dumps(p).encode()).decode()).error, "insufficient_funds")

    def test_one_transaction_one_offer(self):
        h, tx = self.offer_payload()
        self.wall.settle("/quote", h)
        acc2 = self.wall.offer("/quote")                                     # same tx presented for a new offer
        p = {"x402Version": 2, "resource": self.wall.resource("/quote"), "accepted": acc2,
             "payload": {"transaction": tx, "sendproof": f"proof:{tx}:{KNOWN}:{acc2['extra']['nonce']}"}}
        self.assertEqual(self.settle_error(base64.b64encode(json.dumps(p).encode()).decode()).error, "invalid_payload")

    def test_pending_then_ok(self):
        h, tx = self.offer_payload(mine=False)
        e = self.settle_error(h)
        self.assertEqual((e.error, e.settlement["transaction"], e.retry_after), ("settlement_pending", tx, 60))
        self.node.mine()
        self.assertTrue(self.wall.settle("/quote", h)["success"])

    def test_expiry(self):
        h, _ = self.offer_payload(units=3)
        self.wall.settle("/quote", h)                                        # recorded within the offer's lifetime
        self.clock.t += 49 * 3600
        self.assertTrue(self.wall.settle("/quote", h)["success"])            # credit outlives the offer
        h2, _ = self.offer_payload(mine=True)
        self.clock.t += 50 * 3600                                             # past 48 h + 1 h grace
        self.assertEqual(self.settle_error(h2).error, "invalid_payment_requirements")

    def test_unsigned_timeout_is_ignored(self):
        h, _ = self.offer_payload(mutate=lambda a: a.update(maxTimeoutSeconds=10 ** 12))
        self.clock.t += 50 * 3600                                            # 48 h + 1 h grace has passed
        self.assertEqual(self.settle_error(h).error, "invalid_payment_requirements")

    def test_grace_for_late_block(self):
        h, _ = self.offer_payload()
        self.clock.t += 48 * 3600 + 30 * 60                                  # paid in time, mined 30 min late
        self.assertTrue(self.wall.settle("/quote", h)["success"])

    def test_bad_content_length(self):
        import socket
        host, port = self.base.split("//")[1].split(":")
        with socket.create_connection((host, int(port)), timeout=10) as s:
            s.sendall(b"POST /quote HTTP/1.1\r\nHost: x\r\nContent-Length: abc\r\n\r\n")
            self.assertIn(b" 400 ", s.recv(200))

    def test_quorum_majority_with_a_dissenting_node(self):
        honest = self.node

        def nodes(url, method, params, timeout=30):
            if url == "c":
                return {"error": {"code": -203, "message": "proof does not match"}}   # out of sync or lying
            return honest(url, method, params)
        self.start_server(nodes=["a", "b", "c"], quorum=2, node=nodes)
        h, _ = self.offer_payload()
        self.assertTrue(self.wall.settle("/quote", h)["success"])

        def two_bad(url, method, params, timeout=30):
            if url in ("b", "c"):
                return {"error": {"code": -203, "message": "proof does not match"}}
            return honest(url, method, params)
        self.start_server(nodes=["a", "b", "c"], quorum=2, node=two_bad)
        h, _ = self.offer_payload()
        self.assertEqual(self.settle_error(h).status, 503)                   # no quorum either way: refuse

    def test_parallel_units(self):
        h, _ = self.offer_payload(units=5)
        ok, bad = [], []

        def one():
            try:
                self.wall.settle("/quote", h); ok.append(1)
            except bx.Pay402:
                bad.append(1)
        ts = [threading.Thread(target=one) for _ in range(12)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual((len(ok), len(bad)), (5, 7))

    def test_quorum(self):
        liar = Node(self.w, lie_amount=10 ** 12)
        honest = self.node

        def nodes(url, method, params, timeout=30):
            return (honest if url == "a" else liar)(url, method, params)
        self.start_server(nodes=["a", "b"], quorum=1, node=nodes)
        h, _ = self.offer_payload()
        liar.mined = honest.mined; liar.top = honest.top
        self.assertEqual(self.settle_error(h).status, 503)                   # nodes disagree: refuse, do not guess
        down = Node(self.w, down=True)
        self.start_server(nodes=["a", "b"], quorum=2,
                          node=lambda url, m, p, timeout=30: (honest if url == "a" else down)(url, m, p))
        h, _ = self.offer_payload()
        self.assertEqual(self.settle_error(h).status, 503)                   # quorum 2 with one node down
        self.start_server(nodes=["a"], quorum=1, node=honest)
        h, _ = self.offer_payload()
        self.assertTrue(self.wall.settle("/quote", h)["success"])

    def test_config_checks(self):
        base = {"pay_to": KNOWN, "secret": SECRET, "nodes": ["n"], "data_dir": self.dir}
        for bad in ({"secret": "abc"}, {"nodes": []}, {"quorum": 2}, {"min_confirmations": 0},
                    {"network": "bitcoin:mainnet"}):
            with self.assertRaises(ValueError):
                bx.Paywall(dict(base, **bad), node=self.node)


class TpChain:
    """Nodes and a view-only walletd over one small chain, with the answers of bytecoind and walletd 3.5.1."""

    def __init__(self, clock):
        self.clock, self.top, self.txs, self.wtop = clock, 100, {}, None
        self.info = {"view_only": True, "net": "test"}
        self.down = False
        self.fork = False        # the wallet follows a competing block instead of the one with the payment

    def pay(self, amount, pid, to=KNOWN, lock=0, coinbase=False, mine=True, version=4):
        h = os.urandom(32).hex()
        self.txs[h] = {"amount": amount, "to": to, "height": None, "time": 0, "version": version,
                       "t": {"hash": h, "payment_id": pid, "unlock_block_or_timestamp": lock, "coinbase": coinbase}}
        if mine:
            self.mine()
        return h

    def mine(self, n=1):
        self.top += 1
        for x in self.txs.values():
            if x["height"] is None:
                x["height"], x["time"] = self.top, int(self.clock.t)
        self.top += n - 1

    def view(self, x):
        if x["height"] is None:
            return dict(x["t"], block_height=self.top + 1, block_hash="0" * 64, timestamp=int(self.clock.t))
        return dict(x["t"], block_height=x["height"], block_hash="%064x" % (x["height"] + 7), timestamp=x["time"])

    def node(self, url, method, params, timeout=30):
        if method == "get_status":
            return {"result": {"top_block_height": self.top}}
        if method == "check_sendproof":
            return {"error": {"code": -202, "message": "Transaction is not in main chain"}}
        if method == "get_block_header":
            kind, height = params["hash"][:2], int(params["hash"][2:], 16)
            if kind == "ff" or height > self.top:
                return {"error": {"code": -5, "message": "Block not found in either main or side chains"}}
            return {"result": {"block_header": {"height": height}, "orphan_status": False}}
        x = self.txs.get(params["hash"])
        return {"result": {"transaction": self.view(x), "raw_transaction": {"version": x.get("version", 4)}}} if x \
            else {"error": {"code": -5, "message": "not found"}}

    def wallet(self, method, params, timeout=30):
        if self.down:
            raise bx.NodeError("down")
        top = self.top if self.wtop is None else self.wtop
        if method == "get_wallet_info":
            return {"result": self.info}
        if method == "get_balance":
            return {"result": {}} if params["address"] == KNOWN else {"error": {"code": -1002}}
        if method == "get_status":
            return {"result": {"top_block_height": top, "top_known_block_height": self.top,
                               "top_block_hash": ("ff" if self.fork else "00") + "%062x" % top}}
        if method == "get_transaction":
            x = self.txs.get(params["hash"])
            if not x or x["to"] != KNOWN or self.fork:
                return {"error": {"code": -5, "message": "Transaction does not exist or does not belong to this wallet."}}
            return {"result": {"transaction": dict(self.view(x), transfers=[
                {"address": KNOWN, "amount": x["amount"], "ours": True}])}}
        blocks = [{"transactions": [dict(self.view(x), transfers=[
                    {"address": x["to"], "amount": x["amount"], "ours": True},
                    {"address": STRANGER, "amount": 10 ** 12, "ours": False}])]}
                  for x in self.txs.values() if x["height"] and x["to"] == KNOWN and not self.fork
                  and params["from_height"] < x["height"] <= min(top, params["to_height"])]
        return {"result": {"blocks": blocks}}


class TpBase(Base):
    ERR = "invalid_exact_transaction_proof_"

    def setUp(self):
        super().setUp()
        self.chain = TpChain(self.clock)
        self.base = self.shop()

    def shop(self, **kw):
        kw.setdefault("node", self.chain.node)
        self.base = self.start_server(wallet=self.chain.wallet, view_wallet_url="http://view", **kw)
        return self.base

    def http(self, path, payload=None, method="GET", body=None, ctype=None):
        import urllib.error, urllib.request
        h = {"PAYMENT-SIGNATURE": base64.b64encode(json.dumps(payload).encode()).decode()} if payload else {}
        if ctype:
            h["Content-Type"] = ctype
        try:
            r = urllib.request.urlopen(urllib.request.Request(self.base + path, data=body, method=method, headers=h), timeout=20)
        except urllib.error.HTTPError as e:
            r = e
        with r:
            def dec(n):
                return json.loads(base64.b64decode(r.headers[n])) if r.headers[n] else None
            return r.status, r.read(), dec("PAYMENT-REQUIRED"), dec("PAYMENT-RESPONSE")


class TransactionProof(TpBase):
    """The seller's side of x402 transaction-proof, mode commitment."""

    def buy(self, path="/up", amount=None, com=None, call=None, mutate=None, **kw):
        """Ask, pay and build the payload. Returns (payload, transaction)."""
        _, _, pr, _ = self.http(path)
        acc = [a for a in pr["accepts"] if a["extra"].get("assetTransferMethod") == "transaction-proof"][0]
        secret = os.urandom(32)
        c = com if com is not None else bx.commitment(acc["network"], acc["amount"], acc["payTo"], acc["extra"].get("requestHash", ""), secret)
        tx = self.chain.pay(int(acc["amount"]) if amount is None else amount, c, **kw)
        p = {"x402Version": 2, "resource": pr["resource"], "accepted": acc,
             "payload": {"transactionId": tx, "secret": secret.hex()}}
        if call:
            p["extensions"] = {"payment-identifier": {"info": {"required": False, "id": call}}}
        if mutate:
            mutate(p)
        return p, tx

    def refuse(self, p, code, path="/up", status=402, **kw):
        s, _, pr, st = self.http(path, p, **kw)
        self.assertEqual((s, (st or {}).get("errorReason")), (status, code))
        self.assertTrue(pr["accepts"])
        return st

    def test_vectors(self):
        """Values computed outside this program (PowerShell) and on a private test network with a real wallet."""
        a = "bcnZAn9eu5nY9yFhFsHNUTcCQrbw2JHMjTBWdyBhGJmnKRj4ZWSgvJG8s3SrLUH4UcZkrMoSp7qRhPhQtQzFPv4P1m9GzXJCz5"
        self.assertEqual(bx.commitment("bytecoin:testnet", 50000000, a, "", bytes(range(32))),
                         "7277377bbf18a3220f4567eb475c6caf11b757ac7669586c9089b1e9a5ab01ab")
        v = "bcnZ3a4opcV9bup8v6NJMXigTMK2XS1K3WCb5fvqmyqzdjwN8jQqkkpSqK6ePfboLhMx3EBiPwku42CatXaLaZ5p4ehLqNx7hS"
        self.assertEqual(bx.commitment("bytecoin:testnet", 50000000, v, "", bytes.fromhex(
            "d0d7854ca37d1c932491c4d8f7d9266254ed3cfb67af3d36040cb069478c98f5")),
            "c63c12800549664b4938b96a3cf01f995d74e787653ae53e52d1c7cf02cd72ae")

    def test_offer(self):
        s, _, pr, _ = self.http("/up?a=1%20b")
        self.assertEqual((s, len(pr["accepts"]), pr["resource"]["url"]), (402, 2, self.base + "/up?a=1%20b"))
        old, new = pr["accepts"]
        self.assertIn("nonce", old["extra"])                                 # prepaid units come first, unchanged
        self.assertEqual((new["amount"], new["maxTimeoutSeconds"]), ("10000000", 7200))
        x = new["extra"]
        self.assertEqual((x["paymentFlow"], x["bindingMode"], x["requestBindingProfile"], x["requestBindingParams"]),
                         ("upfront", "commitment", "http:1", {"headers": ["content-type"]}))
        # the request hash, built by hand from the spec
        import hashlib
        sha = lambda b: hashlib.sha256(b).hexdigest()
        want = ('{"bodyHash":"%s","domain":"x402:exact:transaction-proof:http:1","headers":[{"name":"content-type",'
                '"valueHash":"%s"}],"method":"GET","url":"%s/up?a=1%%20b"}' % (sha(b""), sha(b"\x00"), self.base))
        self.assertEqual(x["requestHash"], sha(want.encode()))
        kinds = json.loads(self.http("/")[1])["kinds"]
        self.assertEqual(kinds[0]["extra"], {"transaction-proof": {"bindingModes": ["commitment"], "maxTimeoutSeconds": 7200}})

    def test_pay_once_get_one(self):
        p, tx = self.buy("/up?a=1")
        s, body, _, st = self.http("/up?a=1", p)
        self.assertEqual((s, json.loads(body)), (200, {"upstream": "/data?a=1"}))
        self.assertEqual((st["success"], st["transaction"], st["network"]), (True, tx, "bytecoin:testnet"))
        self.assertNotIn("payer", st)       # the payer is not visible on Bytecoin: the optional field is left out
        self.refuse(p, "duplicate_settlement", "/up?a=1")

    def test_overpayment_buys_one_call(self):
        p, _ = self.buy(amount=10 ** 10)
        self.assertEqual(self.http("/up", p)[0], 200)
        self.refuse(p, "duplicate_settlement")

    def test_proof_buys_only_its_request(self):
        p, _ = self.buy("/up?a=1")
        mis = self.ERR + "request_mismatch"
        self.refuse(p, mis, "/up?a=2")
        self.refuse(p, mis, "/up?a=1", ctype="text/csv")
        self.refuse(p, mis, "/up?a=1", method="POST", body=b"x", ctype="text/csv")
        # with the other request's own terms in `accepted`, the commitment on the chain no longer fits
        p["accepted"] = [a for a in self.http("/up?a=2")[2]["accepts"] if "requestHash" in a["extra"]][0]
        self.refuse(p, self.ERR + "commitment", "/up?a=2")
        self.assertEqual(self.wall.credits(), [])

    def test_unbound_route(self):
        self.wall.routes["/up"]["bind_request"] = False
        p, _ = self.buy("/up?a=1")
        self.assertNotIn("requestHash", p["accepted"]["extra"])
        self.assertEqual(self.http("/up?a=2", p)[0], 200)

    def test_terms_are_the_servers(self):
        for m, code in ((lambda p: p["accepted"].update(amount="1"), "requirements_mismatch"),
                        (lambda p: p["accepted"].update(payTo=STRANGER), "requirements_mismatch"),
                        (lambda p: p["accepted"].update(network="bytecoin:mainnet"), "requirements_mismatch"),
                        (lambda p: p["accepted"].update(asset="XMR"), "requirements_mismatch"),
                        (lambda p: p["accepted"].update(maxTimeoutSeconds=10 ** 9), "max_timeout"),
                        (lambda p: p["accepted"]["extra"].pop("bindingMode"), "binding_mode"),
                        (lambda p: p["accepted"]["extra"].update(paymentFlow="authorization"), "payment_flow"),
                        (lambda p: p["accepted"]["extra"].pop("requestHash"), "request_mismatch"),
                        (lambda p: p["payload"].update(payer="x"), "payload"),
                        (lambda p: p["payload"].update(secret=p["payload"]["secret"][:-1]), "payload"),
                        (lambda p: p["payload"].update(secret="AB" * 32), "payload"),
                        (lambda p: p["payload"].update(secret=p["payload"]["secret"] + "\n"), "payload"),
                        (lambda p: p["payload"].update(transactionId=7), "payload"),
                        (lambda p: p["payload"].update(secret="ab" * 32), "commitment")):
            p, _ = self.buy(mutate=m)
            self.refuse(p, self.ERR + code)
        self.assertEqual(self.wall.credits(), [])
        for bad in ({"accepted": {"extra": {"assetTransferMethod": "transaction-proof"}}}, [], {"accepted": []}):
            self.assertEqual(self.http("/up", bad or [1])[0], 400)

    def test_transaction_must_pay_the_seller(self):
        p, _ = self.buy(to=STRANGER)
        self.refuse(p, self.ERR + "transfer_mismatch")
        p, _ = self.buy(amount=9999999)
        self.refuse(p, self.ERR + "insufficient_amount")
        p, _ = self.buy(com="")                                              # a payment without a Payment ID
        self.refuse(p, self.ERR + "commitment")
        for kw in ({"lock": 9000000}, {"coinbase": True}):
            p, _ = self.buy(**kw)
            self.refuse(p, self.ERR + "transfer_mismatch")
        p, tx = self.buy()
        del self.chain.txs[tx]
        self.assertEqual(self.refuse(p, self.ERR + "transaction_not_found")["transaction"], tx)
        self.assertEqual(self.wall.credits(), [])

    def test_observer_cannot_take_the_payment(self):
        p, tx = self.buy()
        thief = json.loads(json.dumps(p))
        thief["payload"]["secret"] = "cd" * 32
        self.refuse(thief, self.ERR + "commitment")
        self.assertEqual(self.http("/up", p)[0], 200)                        # the buyer was not locked out
        self.refuse(thief, self.ERR + "commitment")

    def test_pool_then_block_then_depth(self):
        self.shop(min_confirmations=3)
        p, tx = self.buy(mine=False)
        self.refuse(p, self.ERR + "transaction_not_found")
        self.chain.mine()
        st = self.refuse(p, "settlement_pending")
        self.assertEqual((st["transaction"], st["network"], self.wall.credits()), (tx, "bytecoin:testnet", []))
        self.chain.mine(2)
        self.assertEqual(self.http("/up", p)[0], 200)

    def test_wallet_on_another_fork(self):
        """Not listed by a wallet that follows a competing block is not the same as "paid to someone else"."""
        p, _ = self.buy()
        self.chain.fork = True
        self.refuse(p, "settlement_pending")
        self.chain.fork = False
        self.assertEqual(self.http("/up", p)[0], 200)

    def test_old_transactions_with_repeatable_keys(self):
        """Version 1 output keys do not depend on the inputs: a payer can repeat them, and only one can be spent."""
        p, _ = self.buy(version=1)
        self.refuse(p, self.ERR + "transfer_mismatch")
        self.assertEqual(self.wall.credits(), [])

    def test_made_up_transactions_do_not_block_buyers(self):
        self.wall.cfg["max_checks_per_minute"] = 8
        p, _ = self.buy()
        junk, codes = json.loads(json.dumps(p)), []
        for i in range(20):
            junk["payload"] = {"transactionId": os.urandom(32).hex(), "secret": os.urandom(32).hex()}
            codes.append(self.http("/up", junk)[0])
        self.assertEqual((codes.count(402), codes.count(503)), (2, 18))      # a quarter of the budget, then "later"
        old = json.loads(json.dumps(p))
        old["payload"]["secret"] = "cd" * 32                                 # a real payment, someone else's secret
        self.assertEqual(self.http("/up", old)[0], 503)
        for i in range(8):                                                   # the prepaid budget is spent as well
            self.wall._budget()
        self.assertEqual(self.http("/up", p)[0], 200)

    def test_one_payment_cannot_use_up_the_checks(self):
        self.shop(min_confirmations=3)
        p, _ = self.buy()
        codes = [self.http("/up", p)[0] for _ in range(22)]
        self.assertEqual((codes.count(402), codes.count(503)), (20, 2))

    def test_offer_fits_into_a_proxy_buffer(self):
        """nginx answers 502 when the headers do not fit into one buffer, usually 4 KB."""
        def ask(n):
            import urllib.error, urllib.request
            path = "/up?q=" + "x" * n
            try:
                urllib.request.urlopen(self.base + path, timeout=20)
            except urllib.error.HTTPError as e:
                with e:
                    return len(str(e.headers)), json.loads(base64.b64decode(e.headers["PAYMENT-REQUIRED"]))
        size, pr = ask(300)
        self.assertEqual(len(pr["accepts"]), 2)
        for n in (800, 1500, 5000):
            size, pr = ask(n)
            self.assertLess(size, 4096)
            self.assertNotIn("assetTransferMethod", pr["accepts"][0]["extra"])
        self.assertEqual((len(pr["accepts"]), pr["resource"]["url"]), (1, self.base + "/up"))
        self.wall.cfg["max_offer_bytes"] = 60000                             # with larger buffers in the proxy
        self.assertEqual(len(ask(5000)[1]["accepts"]), 2)

    def test_age(self):
        p, _ = self.buy()
        q, _ = self.buy()
        self.clock.t += 7200 + 60
        self.assertEqual(self.http("/up", p)[0], 200)                        # the last second
        self.clock.t += 1
        self.refuse(q, self.ERR + "expired")

    def test_wallet_behind_the_node(self):
        p, _ = self.buy()
        self.chain.wtop = self.chain.top - 1
        self.refuse(p, "settlement_pending")
        self.chain.wtop = None
        self.assertEqual(self.http("/up", p)[0], 200)

    def test_not_offered_when_it_cannot_be_settled(self):
        def offers():
            self.wall.tp_state = None
            return len(self.http("/up")[2]["accepts"])
        p, _ = self.buy()
        self.chain.down = True
        self.assertEqual(offers(), 1)
        self.assertEqual(self.http("/up", p)[0], 503)                        # paid already: come back, do not pay again
        self.chain.down = False
        self.assertEqual((offers(), self.http("/up", p)[0]), (2, 200))
        self.chain.wtop = self.chain.top - 4
        self.assertEqual(offers(), 1)
        self.chain.wtop = None
        for bad in ({"view_only": False, "net": "test"}, {"view_only": True, "net": "main"}, {}):
            self.chain.info = bad
            self.assertEqual(offers(), 1)
        self.chain.info = {"view_only": True, "net": "test"}
        self.shop(pay_to=STRANGER)                                           # a wallet of someone else
        self.assertEqual(offers(), 1)

    def test_nodes(self):
        c = self.chain

        def run(answers, quorum):
            """answers: url -> 'ok' | 'none' | 'down' | 'lie'"""
            def node(url, method, params, timeout=30):
                kind = answers[url]
                if kind == "down":
                    raise bx.NodeError("down")
                if method == "get_raw_transaction" and kind == "none":
                    return {"error": {"code": -5}}
                r = c.node(url, method, params)
                if kind == "lie" and "transaction" in r["result"]:
                    r["result"]["transaction"]["timestamp"] += 1
                return r
            self.shop(node=node, nodes=list(answers), quorum=quorum)
            p, _ = self.buy()
            s, _, _, st = self.http("/up", p)
            return s, (st or {}).get("errorReason", "").replace(self.ERR, "")
        self.assertEqual(run({"a": "ok", "b": "ok"}, 2), (200, ""))
        self.assertEqual(run({"a": "ok", "b": "down"}, 2), (503, ""))
        self.assertEqual(run({"a": "ok", "b": "down"}, 1), (200, ""))
        self.assertEqual(run({"a": "ok", "b": "none"}, 2), (402, "transaction_not_found"))
        self.assertEqual(run({"a": "ok", "b": "lie"}, 1), (503, ""))
        self.assertEqual(run({"a": "ok", "b": "lie", "c": "ok"}, 2), (200, ""))
        self.assertEqual(run({"a": "down"}, 1), (503, ""))

    def test_parallel_presentations(self):
        p, _ = self.buy()
        out = []
        ts = [threading.Thread(target=lambda: out.append(self.http("/up", p)[0])) for _ in range(10)]
        [x.start() for x in ts]; [x.join() for x in ts]
        self.assertEqual((out.count(200), out.count(402)), (1, 9))

    def test_failed_resource_can_be_asked_again(self):
        p, _ = self.buy("/upfail")
        hits = Upstream.hits
        for _ in range(2):
            self.assertEqual(self.http("/upfail", p)[0], 500)
        self.assertEqual(Upstream.hits, hits + 2)

    def test_lost_answer(self):
        p, _ = self.buy(call="call-0123456789abcdef")
        hits = Upstream.hits
        first, again = self.http("/up", p), self.http("/up", p)
        self.assertEqual((first[0], again[0], first[1] == again[1], Upstream.hits), (200, 200, True, hits + 1))
        thief = json.loads(json.dumps(p))
        thief["payload"]["secret"] = "cd" * 32
        self.refuse(thief, self.ERR + "commitment")                          # the stored reply needs the secret too

    def test_old_scheme_beside_it(self):
        """The prepaid client of bcn-pay ignores the new offer and still works, with a query in the address."""
        def node(url, method, params, timeout=30):
            return self.node(url, method, params)
        self.shop(node=node)
        a = self.agent()
        r = a.fetch(self.base + "/up?a=1", "2", units=3)
        self.node.mine()
        r = a.fetch(self.base + "/up?a=1", "2", payment=r["payment"])
        self.assertEqual((r["http_status"], r["units_left"]), (200, 2))
        r = a.fetch(self.base + "/up?a=2", "2")
        self.assertEqual((json.loads(r["body"]), r["units_left"]), ({"upstream": "/data?a=2"}, 1))

    def test_off_by_default(self):
        p, _ = self.buy()
        self.base = self.start_server(node=self.chain.node)
        self.assertEqual(len(self.http("/up")[2]["accepts"]), 1)
        self.assertEqual(self.http("/up", p)[0], 400)

    def test_requests_the_binding_cannot_describe(self):
        import socket
        host, port = self.base.split("//")[1].split(":")
        for lines, code in ((["Content-Type: a", "Content-Type: b"], b" 400 "), (["Content-Type: \xe9"], b" 400 "),
                            (["Transfer-Encoding: chunked"], b" 411 ")):
            with socket.create_connection((host, int(port)), timeout=10) as s:
                s.sendall("\r\n".join(["POST /up HTTP/1.1", "Host: x", *lines, "", ""]).encode("latin-1"))
                self.assertIn(code, s.recv(200))

    def test_config(self):
        ok = {"network": "bytecoin:testnet", "pay_to": KNOWN, "secret": SECRET, "nodes": ["n"], "data_dir": self.dir,
              "view_wallet_url": "http://w", "public_url": "https://a.example"}
        for bad in ({"public_url": ""}, {"public_url": "https://u:p@a.example"}, {"public_url": "https://a.example/?x"},
                    {"proof_max_age_seconds": 300}, {"min_confirmations": 60}):
            with self.assertRaises(ValueError):
                bx.Paywall(dict(ok, **bad))
        bx.Paywall(ok).db.close()


class TpBuyer(TpBase):
    """bcn_fetch paying a seller that offers only transaction-proof."""

    def setUp(self):
        super().setUp()
        self.change = lambda pr: None
        self.only_tp()
        self.a = self.agent()

    def only_tp(self):
        real, wall = type(self.wall).payment_required, self.wall

        def offer(*args, **kw):
            pr = real(wall, *args, **kw)
            pr["accepts"] = [x for x in pr["accepts"] if "assetTransferMethod" in x["extra"]]
            self.change(pr)
            return pr
        wall.payment_required = offer

    def mine(self):
        """Move what the agent's wallet broadcast into the seller's chain."""
        for h, x in self.w.txs.items():
            if x["sent"] and h not in self.chain.txs:
                self.chain.txs[h] = {"amount": x["amount"], "to": x["to"], "height": None, "time": 0, "t": {
                    "hash": h, "payment_id": x["payment_id"], "unlock_block_or_timestamp": 0, "coinbase": False}}
        self.chain.mine()

    def get(self, path="/up", price="1", a=None, **kw):
        return (a or self.a).fetch(self.base + path, price, **kw)

    def test_buy(self):
        r = self.get("/up?a=1", units=5)
        self.assertEqual((r["status"], len(self.w.sent)), ("waiting_for_confirmation", 1))
        self.assertIn("120 minutes", r["next_step"])
        self.assertEqual([x["amount"] for x in self.w.txs.values()], [10000000])     # one unit, whatever was asked
        self.assertEqual(self.get("/up?a=1")["payment"], r["payment"])               # no second payment meanwhile
        self.mine()
        r2 = self.get("/up?a=1", payment=r["payment"])
        self.assertEqual((r2["http_status"], r2["paid"], r2["units_left"]), (200, True, 0))
        self.assertEqual(json.loads(r2["body"]), {"upstream": "/data?a=1"})
        self.assertEqual(self.get("/up?a=1")["status"], "waiting_for_confirmation")  # the next call is a new payment
        self.assertEqual((len(self.w.sent), len(self.wall.credits())), (2, 1))

    def test_prepaid_is_preferred(self):
        del self.wall.payment_required
        self.get("/up", units=3)
        self.assertEqual([x["amount"] for x in self.w.txs.values()], [30000000])
        self.assertIsNone(self.a.store.q("SELECT request FROM x402")[0]["request"])

    def test_post_is_bound_to_its_body(self):
        up = self.wall.content
        self.wall.content = lambda path, method, q, body, h: (200, "text/plain", method.encode() + b":" + body)
        kw = dict(method="POST", body="one", content_type="text/plain")
        r = self.get(**kw)
        self.mine()
        for bad in (dict(kw, body="two"), dict(kw, content_type="text/csv"), {}):
            e = self.refused(lambda: self.get(payment=r["payment"], **bad), "only the request it was made for")
            self.assertEqual(e.extra["payment"], r["payment"])
        self.assertEqual(self.get(payment=r["payment"], **kw)["body"], "POST:one")
        self.wall.content = up

    def test_two_requests_two_payments(self):
        r1, r2 = self.get("/up?a=1"), self.get("/up?a=2")
        self.assertNotEqual(r1["payment"], r2["payment"])
        self.mine()
        self.assertIn("a=2", self.get("/up?a=2")["body"])
        self.assertIn("a=1", self.get("/up?a=1")["body"])
        self.assertEqual(len(self.w.sent), 2)

    def test_bad_offers_are_not_paid(self):
        def x(**kw):
            return lambda pr: pr["accepts"][0]["extra"].update(kw)

        def a(**kw):
            return lambda pr: pr["accepts"][0].update(kw)
        for change, why in (
                (x(bindingMode="signature"), "not commitment"),
                (lambda pr: pr["accepts"][0]["extra"].pop("bindingMode"), "not commitment"),
                (x(requestHash="00" * 32), "another request"),
                (lambda pr: pr["accepts"][0]["extra"].pop("requestHash"), "not one bcn-pay knows"),
                (x(requestBindingProfile="mcp:1"), "not one bcn-pay knows"),
                (x(requestBindingParams={"headers": ["x", "a"]}), "not one bcn-pay knows"),
                (x(requestBindingParams={"headers": ["user-agent"]}), "binds the header"),
                (x(requestBindingParams={"headers": ["accept", "content-type"]}), "another request"),
                (lambda pr: pr["resource"].update(url="https://evil.example/up"), "another address"),
                (a(maxTimeoutSeconds=600), "too little time"), (a(maxTimeoutSeconds="7200"), "too little time"),
                (a(amount="-5"), "bad amount"), (a(amount="1e3"), "bad amount"), (a(payTo="bcn"), "bad amount"),
                (a(network="bytecoin:mainnet"), "does not accept BCN"),
                (x(paymentFlow="authorization"), "does not accept BCN")):
            self.change = change
            self.refused(self.get, why)
        self.change = lambda pr: None
        self.refused(lambda: self.get(price="0.05"), "above your max_price_bcn")
        self.assertEqual(self.w.sent, [])

    def test_seller_without_request_binding(self):
        self.wall.routes["/up"]["bind_request"] = False
        self.get("/up?a=1")
        self.mine()
        self.assertEqual(self.get("/up?a=1")["http_status"], 200)

    def test_owner_approves(self):
        a = self.agent(data_dir=os.path.join(self.dir, "strict"), allowlist={})
        r = self.get(a=a)
        self.assertEqual((r["status"], self.w.sent), ("payment_pending", []))
        a.approve(r["payment"])
        self.mine()
        self.assertEqual(self.get(a=a, payment=r["payment"])["http_status"], 200)
        r = self.get(a=a)
        self.clock.t += 2 * 3600                                             # the terms were read long ago
        self.refused(lambda: a.approve(r["payment"]), "expired")
        self.assertEqual(len(self.w.sent), 1)

    def test_secret_is_kept_and_not_shown(self):
        self.w.fail_send = bp.PayError("no answer")                          # broadcast outcome unknown
        try:
            r = self.get()
        except bp.PayError as e:
            r = dict(e.extra)
        self.w.fail_send = None
        row = self.a.store.q("SELECT * FROM x402")[0]
        self.assertRegex(row["proof"], "^[0-9a-f]{64}$")
        acc = json.loads(row["accepted"])
        self.assertEqual(row["nonce"], bx.commitment(acc["network"], acc["amount"], acc["payTo"],
                                                     acc["extra"]["requestHash"], bytes.fromhex(row["proof"])))
        with open(os.path.join(self.dir, "agent", "audit.jsonl")) as f:
            self.assertNotIn(row["proof"], f.read() + json.dumps(r) + json.dumps(self.a.recent()))

    def test_lost_answer(self):
        r = self.get()
        self.mine()
        Replay.lose_next_answer(self, self.a)
        self.refused(self.get, "will not charge a lost answer twice")
        hits = Upstream.hits
        r2 = self.get()
        self.assertEqual((r2["http_status"], r2["payment"], Upstream.hits, len(self.w.sent)), (200, r["payment"], hits, 1))

    def test_refused_payment_is_not_followed_by_another(self):
        r = self.get()
        self.mine()
        self.clock.t += 3 * 3600
        e = self.refused(self.get, "expired")
        self.assertEqual((e.extra["payment"], len(self.w.sent)), (r["payment"], 1))

    def answer(self, status, error, header=True, settle=None):
        """The next answers of the seller, as another x402 program may write them."""
        enc = lambda o: base64.b64encode(json.dumps(o).encode()).decode()
        pr = {"x402Version": 2, "error": error, "accepts": []}
        h = {"payment-required": enc(pr)} if header else {}
        if settle:
            h["payment-response"] = enc(settle)
        self.a._http = lambda *args, **kw: (status, h, b"{}" if header else json.dumps(pr).encode(), False)

    def test_retryable_refusal_without_a_receipt(self):
        r = self.get()
        real = self.a._http
        for code in (self.ERR + "transaction_not_found", "settlement_pending"):
            for header in (True, False):
                self.answer(402, code, header)
                self.assertEqual(self.get()["status"], "waiting_for_confirmation")
        self.a._http = real
        self.mine()
        r2 = self.get()
        self.assertEqual((r2["http_status"], r2["payment"], len(self.w.sent)), (200, r["payment"], 1))

    def test_unknown_refusal_keeps_the_payment(self):
        r = self.get()
        real = self.a._http
        for status, error in ((402, "PAYMENT-SIGNATURE header is required"), (400, "invalid_payload"),
                              (402, self.ERR + "requirements_mismatch")):
            self.answer(status, error)
            e = self.refused(self.get, "the payment is kept")
            self.assertEqual(e.extra["payment"], r["payment"])
        self.a._http = real
        self.mine()
        self.assertEqual((self.get()["http_status"], len(self.w.sent)), (200, 1))
        r = self.get()                                                       # a final word ends it at once
        self.answer(402, self.ERR + "insufficient_amount")
        self.refused(self.get, "insufficient_amount")
        self.a._http = real
        self.assertNotEqual(self.get()["payment"], r["payment"])

    def test_refusals_end_with_the_window(self):
        r = self.get()
        self.clock.t += 7200 + 3601
        real = self.a._http
        self.answer(400, "invalid_payload")
        self.assertNotIn("is kept", str(self.refused(self.get, "invalid_payload")))
        self.a._http = real
        self.assertNotEqual(self.get()["payment"], r["payment"])

    def test_nonce_does_not_change_the_kind(self):
        for nonce in ("", "ab" * 32, 5):
            self.change = lambda pr: pr["accepts"][0]["extra"].update(nonce=nonce, issued=int(self.clock.t), maxUnits=9)
            path = f"/up?n={nonce}"
            r = self.get(path, units=9)
            x = self.a.store.q("SELECT * FROM x402 WHERE id = ?", (r["payment"],))[0]
            self.assertTrue(x["request"])
            tx = self.w.txs[r["tx_hash"]]
            self.assertEqual((tx["payment_id"], tx["amount"]), (x["nonce"], 10000000))
            self.assertRegex(x["nonce"], "^[0-9a-f]{64}$")
            self.assertNotEqual(x["nonce"], "ab" * 32)
            self.change = lambda pr: None
            self.mine()
            self.assertEqual(self.get(path)["http_status"], 200)

    def test_other_methods_are_not_prepaid_units(self):
        self.change = lambda pr: pr["accepts"][0]["extra"].update(assetTransferMethod="other", nonce="ab" * 32,
                                                                  issued=int(self.clock.t))
        self.refused(self.get, "does not accept BCN")
        self.assertEqual(self.w.sent, [])

    def test_lapsed_approval_makes_room(self):
        a = self.agent(data_dir=os.path.join(self.dir, "strict"), allowlist={}, max_pending=1)
        r = self.get(a=a)
        import calendar, time
        exp = a.payment_status(r["payment"])["expires"]
        self.assertEqual(calendar.timegm(time.strptime(exp, "%Y-%m-%dT%H:%M:%SZ")), int(self.clock.t) + 7200 - 1800)
        self.clock.t += 5300
        self.assertEqual(self.get(a=a)["payment"], r["payment"])
        self.clock.t += 101
        self.refused(lambda: self.get(a=a, payment=r["payment"]), "expired")
        new = self.get(a=a)
        self.assertEqual((new["status"], new["payment"] != r["payment"]), ("payment_pending", True))
        a.approve(new["payment"])
        self.assertEqual(len(self.w.sent), 1)

    def test_known_address_at_an_unknown_host(self):
        """A stranger's site can show a known shop's offer and use the purchase itself: the owner decides."""
        a = self.agent(data_dir=os.path.join(self.dir, "strict"), x402_trusted_hosts=[])
        self.assertEqual(self.get("/up?bound", a=a)["status"], "waiting_for_confirmation")   # useless to anyone else
        self.wall.routes["/up"]["bind_request"] = False
        r = self.get("/up?a=1", a=a)
        self.assertEqual((r["status"], len(self.w.sent)), ("payment_pending", 1))
        self.assertIn("does not name this site", r["why"])
        self.assertIn(self.base, a.pending()[0]["reason"])
        a.approve(r["payment"])
        self.assertEqual(self.get("/up?a=2", a=a)["status"], "waiting_for_confirmation")     # approved once
        self.assertEqual(len(self.w.sent), 3)

    def test_prepaid_at_an_unknown_host(self):
        del self.wall.payment_required
        a = self.agent(data_dir=os.path.join(self.dir, "strict"), x402_trusted_hosts=[])
        r = self.get(a=a, units=2)
        self.assertEqual((r["status"], self.w.sent), ("payment_pending", []))
        a.approve(r["payment"])
        self.assertEqual(self.get("/quote", a=a)["status"], "waiting_for_confirmation")
        for ok in (dict(x402_trusted_hosts=["127.0.0.1"]), dict(notary_url=self.base), dict(unknown_recipient="allow")):
            b = self.agent(data_dir=os.path.join(self.dir, str(len(self.pays))), **dict({"x402_trusted_hosts": []}, **ok))
            self.assertEqual(self.get(a=b)["status"], "waiting_for_confirmation", ok)

    def test_policy_hash_changes_only_with_the_new_rule(self):
        import hashlib
        a = self.agent(data_dir=os.path.join(self.dir, "p"), x402_trusted_hosts=[])
        old = {k: a.cfg.get(k) for k in bp.POLICY_KEYS}
        self.assertNotIn("x402_trusted_hosts", old)
        self.assertEqual(a.policy_hash(), hashlib.sha256(json.dumps(old, sort_keys=True, separators=(",", ":"),
                                                                    ensure_ascii=False).encode()).hexdigest())
        self.assertNotEqual(a.policy_hash(), self.a.policy_hash())

    def test_seller_failure(self):
        r = self.get("/upfail")
        self.mine()
        r = self.get("/upfail", payment=r["payment"])
        self.assertEqual((r["status"], r["units_left"]), ("seller_error", 1))        # bcn402 lets you ask again
        r = self.get("/up")
        self.mine()
        real = self.a._http

        def http(*args, **kw):                                               # a seller that knows no bcn-credit
            st, h, b, cut = real(*args, **kw)
            pr = json.loads(base64.b64decode(h["payment-response"]))
            pr.pop("extensions")
            h["payment-response"] = base64.b64encode(json.dumps(pr).encode()).decode()
            return 500, h, b"", cut
        self.a._http = http
        r = self.get("/up", payment=r["payment"])
        self.assertEqual((r["units_left"], r["paid"]), (0, True))
        self.assertIn("kept the payment", r["note"])
        self.a._http = real

    def test_old_database(self):
        import sqlite3
        d = os.path.join(self.dir, "old")
        os.makedirs(d, mode=0o700)
        db = sqlite3.connect(os.path.join(d, "bcnpay.sqlite"))
        db.execute("CREATE TABLE x402 (id TEXT PRIMARY KEY, created REAL NOT NULL, rkey TEXT NOT NULL, url TEXT NOT NULL, "
                   "resource TEXT NOT NULL, accepted TEXT NOT NULL, nonce TEXT NOT NULL, units INTEGER NOT NULL, "
                   "remaining INTEGER NOT NULL, proof TEXT)")
        db.commit(); db.close()
        a = self.agent(data_dir=d)
        self.get(a=a)
        self.mine()
        self.assertEqual(self.get(a=a)["http_status"], 200)


if __name__ == "__main__":
    unittest.main(verbosity=1)
