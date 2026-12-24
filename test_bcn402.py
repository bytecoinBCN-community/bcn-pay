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
        self.locks = {}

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
                                               self.locks.get(params["hash"], 0)}}}
        if method == "check_sendproof":
            try:
                _, h, a, m = params["sendproof"].split(":")
            except ValueError:
                return {"error": {"code": -201, "message": "bad proof"}}
            t = self.w.txs.get(h)
            if not t or a != t["to"]:
                return {"error": {"code": -201, "message": "proof does not match"}}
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

    def start_server(self, nodes=None, quorum=1, pay_to=KNOWN, node=None, **extra):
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
        wall = bx.Paywall(cfg, clock=self.clock, node=node or self.node)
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
             "x402_allow_http": [host], "x402_allow_private": [host]}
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
        self.assertEqual(codes, [(402, "invalid_payload"), (402, "invalid_payload"), (503, "too_many_payment_checks")])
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
        self.assertEqual(self.settle_error(h).error, "insufficient_funds")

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
        h, _ = self.offer_payload(message="ff" * 32)                       # proof sealed with another message
        self.assertEqual(self.settle_error(h).error, "invalid_payload")
        h, _ = self.offer_payload(pay_to=STRANGER)                         # paid someone else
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
                return {"error": {"code": -201, "message": "proof does not match"}}   # out of sync or lying
            return honest(url, method, params)
        self.start_server(nodes=["a", "b", "c"], quorum=2, node=nodes)
        h, _ = self.offer_payload()
        self.assertTrue(self.wall.settle("/quote", h)["success"])

        def two_bad(url, method, params, timeout=30):
            if url in ("b", "c"):
                return {"error": {"code": -201, "message": "proof does not match"}}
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


if __name__ == "__main__":
    unittest.main(verbosity=1)
