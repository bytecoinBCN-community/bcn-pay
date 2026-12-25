#!/usr/bin/env python3
"""Offline tests of bcn-pay escrow (bcnescrow.py) against a fake hidden layer and a fake hlwallet.
Run: python3 -I test_escrow.py"""
import hashlib, json, os, secrets, shutil, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bcnpay as bp
import bcnescrow as be
from test_bcnpay import KNOWN, Clock, FakeWalletd

COIN = 10 ** 8
FEE = 50 * COIN
BUYER_HL = "hl1" + "a" * 136
SELLER_HL = "hl1" + "b" * 136
STRANGER_HL = "hl1" + "c" * 136


class FakeLayer:
    """The hidden-layer node: params, height, locks; records sent by wallets apply when a block is mined."""

    def __init__(self):
        self.height, self.n, self.queue = 1000, 0, []
        self.params = {"v5_height": 900, "locks_open": 1, "min_lock_blocks": 120, "max_lock_blocks": 64800,
                       "carrier_fee_base": FEE, "carrier_fee_per_kb": 50 * COIN, "ring_min_age": 1}
        self.locks, self.down = {}, False

    def get(self, path):
        if self.down:
            raise bp.PayError("the hidden-layer node is not reachable: URLError")
        if path == "/params":
            return dict(self.params)
        if path == "/status":
            return {"height": self.height}
        if path == "/locks":
            return {"height": self.height, "locks": [
                {k: v for k, v in dict(l, claim_waiting=any(q[0] == "claim" and q[1] == l["id"] for q in self.queue)).items()
                 if k not in ("sender", "receiver", "amount")} for l in self.locks.values()]}
        raise KeyError(path)

    def mine(self, n=1):
        for _ in range(n):
            self.height += 1
            for kind, lid, x in self.queue:
                lk = self.locks[lid]
                if lk["state"] != "open":
                    continue
                if kind == "claim" and self.height < lk["T"]:
                    lk.update(state="claimed", end_height=self.height, x=x or None)
                elif kind == "refund" and self.height >= lk["T"]:
                    lk.update(state="refunded", end_height=self.height)
            self.queue = []


class FakeHl:
    """hlwallet.py as bcnescrow sees it: positional args, JSON back, PayError(code='refused') on a refusal."""

    def __init__(self, layer, addr):
        self.layer, self.addr, self.calls, self.crash = layer, addr, [], None
        self.items = []          # hlwallet's .locktx journal: records it sent and still watches

    def journal(self):
        return list(self.items)

    def advice(self, l, role):
        nxt = self.layer.height + 1
        if l["state"] != "open":
            return [None, l["state"]]
        if nxt >= l["T"]:
            return ["refund", "time is over"] if role == "sender" else [None, "too late to claim"]
        if role != "receiver":
            return [None, f"refund possible from block {l['T']}"]
        if l["T"] - nxt < be.CLAIM_MARGIN:
            return [None, "too close to the end: a claim may miss its block"]
        return ["claim", "secret needed" if l["hx"] else "ready"]

    def __call__(self, *args, relay=False, secret=""):
        args = [str(a) for a in args] + ([secret] if secret else [])
        self.calls.append(args)
        if self.crash and "lock" in args:
            c, self.crash = self.crash, None
            if c == "unknown-after-send":
                self._lock(args)
            if c == "journal-only":           # written to the journal, then the wallet died before posting
                self.items.append({"kind": "lock", "lock": "ee" * 32})
            raise bp.PayError("the hidden-layer wallet failed: RuntimeError", code=None, unknown=True)
        cmd, skip = [], False
        for a in args:
            if skip:
                skip = False
            elif a in ("--blocks", "--hash"):
                skip = True
            elif not a.startswith("--"):
                cmd.append(a)
        if cmd[0] == "address":
            return self.addr
        if cmd[0] == "resend":
            return []
        if cmd[0] == "locks":
            out = []
            for l in self.layer.locks.values():
                role = "receiver" if l["receiver"] == self.addr else "sender" if l["sender"] == self.addr else None
                if role:
                    out.append({"lock": l["id"], "role": role, "amount": l["amount"], "T": l["T"],
                                "left": max(0, l["T"] - self.layer.height - 1), "state": l["state"],
                                "needs_secret": bool(l["hx"]), "advice": self.advice(l, role)})
            return out
        if cmd[0] == "lock":
            return self._lock(args)
        lid = args[args.index(cmd[0]) + 1]
        l = self.layer.locks.get(lid)
        role = "receiver" if l and l["receiver"] == self.addr else "sender" if l and l["sender"] == self.addr else None
        if not role:
            raise bp.PayError("no such lock of ours", code="refused")
        act, why = self.advice(l, role)
        if act != cmd[0]:
            raise bp.PayError(f"not now: {why}", code="refused")
        x = args[args.index(lid) + 1] if cmd[0] == "claim" and len(args) > args.index(lid) + 1 else ""
        if cmd[0] == "claim" and (hashlib.sha256(bytes.fromhex(x)).hexdigest() if x else "") != l["hx"]:
            raise bp.PayError("wrong secret" if x else "this lock needs its secret", code="refused")
        self.layer.queue.append((cmd[0], lid, x))
        self.items.append({"kind": cmd[0], "lock": lid})
        self.layer.n += 1
        return {"carrier": "%064x" % self.layer.n, "send_result": "broadcast", "bcn_fee": FEE}

    def _lock(self, args):
        blocks = int(args[args.index("--blocks") + 1])
        x, hx = b"", ""
        if "--secret" in args:
            x = secrets.token_bytes(32)
            hx = hashlib.sha256(x).hexdigest()
        if "--hash" in args:
            hx = args[args.index("--hash") + 1]
        to, amount = args[-2], int(args[-1])
        self.layer.n += 1
        lid = hashlib.sha256(b"lock%d" % self.layer.n).hexdigest()
        T = self.layer.height + 1 + blocks
        self.layer.locks[lid] = {"id": lid, "state": "open", "T": T, "hx": hx, "height": self.layer.height + 1,
                                 "end_height": None, "x": None, "sender": self.addr, "receiver": to, "amount": amount}
        self.items.append({"kind": "lock", "lock": lid})
        return {"lock": lid, "T": T, "secret": x.hex() or None, "carrier": "%064x" % self.layer.n,
                "send_result": "broadcast", "bcn_fee": FEE}


class Base(unittest.TestCase):
    def setUp(self):
        self.layer, self.clock, self.dirs, self.made = FakeLayer(), Clock(), [], []

    def tearDown(self):
        for p in self.made:
            p.store.close()
        for d in self.dirs:
            shutil.rmtree(d, ignore_errors=True)

    def make(self, addr, **cfg):
        d = tempfile.mkdtemp()
        self.dirs.append(d)
        c = {"data_dir": d, "allow_send": True, "allowlist": {KNOWN: "shop"}, "max_per_payment_bcn": "100",
             "max_per_day_bcn": "1000", "approve_above_bcn": "20", "escrow_enabled": True,
             "escrow_allowlist": {SELLER_HL: "seller agent"}}
        c.update(cfg)
        p = bp.BcnPay(c, wallet=FakeWalletd(), clock=self.clock)
        hl = FakeHl(self.layer, addr)
        p._escrow = be.Escrow(p, hl=hl, get=self.layer.get)
        p.hl = hl
        self.made.append(p)
        return p

    def refused(self, fn, text):
        with self.assertRaises(bp.PayError) as cm:
            fn()
        self.assertIn(text, str(cm.exception))
        return cm.exception


class Seal(unittest.TestCase):
    def test_roundtrip_and_tamper(self):
        x = secrets.token_bytes(32)
        ct = be.seal(x, "результат ✓".encode())
        self.assertEqual(be.unseal(x, ct).decode(), "результат ✓")
        raw = bytearray(__import__("base64").b64decode(ct[len(be.CT_PREFIX):]))
        raw[20] ^= 1
        bad = be.CT_PREFIX + __import__("base64").b64encode(bytes(raw)).decode()
        self.assertRaises(bp.PayError, be.unseal, x, bad)
        self.assertRaises(bp.PayError, be.unseal, secrets.token_bytes(32), ct)
        self.assertRaises(bp.PayError, be.unseal, x, "garbage")


class Release(Base):
    def test_full_flow(self):
        buyer, seller = self.make(BUYER_HL), self.make(SELLER_HL)
        r = buyer.escrow.lock(SELLER_HL, "10", 8, terms="translate 3 pages", reason="translation")
        self.assertEqual(r["status"], "locked")
        self.assertEqual(r["receiver"], "seller agent")
        lid = r["lock_id"]
        self.assertEqual(buyer.store.spent_last_day(self.clock()), 10 * COIN + FEE)
        x = buyer.escrow.row(r["id"])["secret"]
        self.assertEqual(len(x), 64)
        self.assertNotIn(x, json.dumps(r))                          # the secret stays with the buyer's bcn-pay
        self.layer.mine(2)
        st = seller.escrow.status()
        self.assertEqual([i["lock_id"] for i in st["incoming_locks"]], [lid])
        self.assertEqual(st["incoming_locks"][0]["amount_bcn"], "10")
        self.refused(lambda: seller.escrow.claim(lid), "needs the buyer's secret")
        self.refused(lambda: seller.escrow.claim(lid, "00" * 32), "does not open the lock")
        self.refused(lambda: buyer.escrow.refund(r["id"]), "refund possible from block")
        self.assertEqual(buyer.escrow.row(r["id"])["status"], "locked")      # a refused refund changes nothing
        rel = buyer.escrow.release(r["id"])
        self.assertEqual(len(rel["secret"]), 64)
        c = seller.escrow.claim(lid, rel["secret"])
        self.assertEqual(c["status"], "claiming")
        self.assertEqual(seller.store.spent_last_day(self.clock()), FEE)    # the seller paid only the carrier
        self.layer.mine(3)
        self.assertEqual(buyer.escrow.status(r["id"])["status"], "claimed")
        self.assertEqual(seller.escrow.status(lid)["status"], "claimed")
        self.assertEqual(seller.escrow.status()["incoming_locks"], [])
        self.refused(lambda: buyer.escrow.release(r["id"]), "nothing to release")
        log = open(os.path.join(buyer.store.folder, "audit.jsonl"), encoding="utf-8").read()
        self.assertIn("escrow_locked", log)
        self.assertIn("escrow_released", log)
        self.assertNotIn(rel["secret"], log)                       # never in the audit log
        self.assertTrue(buyer.store.verify_audit()["intact"])

    def test_auto_refund(self):
        buyer = self.make(BUYER_HL)
        r = buyer.escrow.lock(SELLER_HL, "5", 6, reason="x")
        T = r["T"]
        self.layer.mine(10)
        self.assertEqual(buyer.escrow.watch()["refunds"], [])
        self.layer.height = T - 1
        w = buyer.escrow.watch()
        self.assertEqual(len(w["refunds"]), 1, w)
        self.assertEqual(buyer.escrow.row(r["id"])["status"], "refunding")
        self.layer.mine(2)
        self.assertEqual(buyer.escrow.status(r["id"])["status"], "refunded")
        self.assertEqual(buyer.store.spent_last_day(self.clock()), 5 * COIN + 2 * FEE)

    def test_late_claim_and_close_release(self):
        buyer, seller = self.make(BUYER_HL), self.make(SELLER_HL)
        r = buyer.escrow.lock(SELLER_HL, "5", 6, reason="x")
        self.layer.height = r["T"] - 30
        rel = buyer.escrow.release(r["id"])
        self.assertIn("warning", rel)
        e = self.refused(lambda: seller.escrow.claim(r["lock_id"], rel["secret"]), "too close to the end")
        self.assertIn("try again later", str(e))
        self.assertEqual(seller.store.spent_last_day(self.clock()), 0)     # a refused claim costs nothing


class KeyMode(Base):
    def test_offer_lock_claim_open(self):
        buyer, seller = self.make(BUYER_HL), self.make(SELLER_HL)
        o = seller.escrow.offer("the answer is 42", "3", terms="one answer")
        self.assertEqual((o["address"], o["price_bcn"]), (SELLER_HL, "3"))
        self.refused(lambda: buyer.escrow.lock(SELLER_HL, "3", 8, mode="key", reason="x"), "needs the seller's hash")
        r = buyer.escrow.lock(SELLER_HL, "3", 8, mode="key", hash_hex=o["hash"], reason="answer")
        self.refused(lambda: buyer.escrow.open(r["id"], o["ciphertext"]), "has not claimed yet")
        self.refused(lambda: buyer.escrow.release(r["id"]), "only a buyer's escrow in mode release")
        self.layer.mine(2)
        inc = seller.escrow.status()["incoming_locks"]
        self.assertEqual(inc[0]["matches_offer"], o["id"])
        seller.escrow.claim(r["lock_id"])                                    # the offer's key is used
        self.layer.mine(2)
        st = buyer.escrow.status(r["id"])
        self.assertEqual(st["status"], "claimed")
        got = buyer.escrow.open(r["id"], o["ciphertext"])
        self.assertEqual(got["untrusted_content"], "the answer is 42")
        self.assertEqual(got["content_sha256"], o["content_sha256"])
        other = seller.escrow.offer("something else", "1")
        self.refused(lambda: buyer.escrow.open(r["id"], other["ciphertext"]), "does not open with the lock's key")

    def test_lock_below_price_is_not_claimed(self):
        buyer, seller = self.make(BUYER_HL), self.make(SELLER_HL)
        o = seller.escrow.offer("secret result", "5")
        self.refused(lambda: seller.escrow.offer("x", "0"), "price")
        r = buyer.escrow.lock(SELLER_HL, "0.00000001", 8, mode="key", hash_hex=o["hash"], reason="dust")
        self.layer.mine(2)
        self.refused(lambda: seller.escrow.claim(r["lock_id"]), "less than the offer's price")
        self.assertFalse([c for c in seller.hl.calls if "claim" in c])          # hlwallet never ran: key secret
        self.assertEqual(seller.store.spent_last_day(self.clock()), 0)
        self.assertEqual(self.layer.locks[r["lock_id"]]["state"], "open")
        r2 = buyer.escrow.lock(SELLER_HL, "5", 8, mode="key", hash_hex=o["hash"], reason="full price")
        self.layer.mine(2)
        self.assertEqual(seller.escrow.claim(r2["lock_id"])["status"], "claiming")


class Repeats(Base):
    def test_second_claim_and_refund_send_nothing(self):
        buyer, seller = self.make(BUYER_HL), self.make(SELLER_HL)
        r = buyer.escrow.lock(SELLER_HL, "4", 8, reason="x")
        self.layer.mine(2)
        x = buyer.escrow.release(r["id"])["secret"]
        seller.escrow.claim(r["lock_id"], x)
        again = seller.escrow.claim(r["lock_id"], x)
        self.assertIn("already sent", again["note"])
        self.assertEqual(len([c for c in seller.hl.calls if c[0] == "claim"]), 1)
        self.assertEqual(seller.store.spent_last_day(self.clock()), FEE)        # one carrier fee only
        self.assertNotIn(x, " ".join(" ".join(c) for c in seller.hl.calls if c[0] != "claim"))
        r2 = buyer.escrow.lock(SELLER_HL, "2", 6, reason="y")
        self.layer.height = r2["T"]
        buyer.escrow.refund(r2["id"])
        self.assertIn("already sent", buyer.escrow.refund(r2["id"])["note"])
        self.assertEqual(buyer.escrow.watch()["refunds"], [])                  # nor does escrow-watch
        self.assertEqual(len([c for c in buyer.hl.calls if c[0] == "refund"]), 1)

    def test_refund_lost_before_the_journal_is_sent_again(self):
        buyer = self.make(BUYER_HL)
        r = buyer.escrow.lock(SELLER_HL, "2", 6, reason="y")
        self.layer.height = r["T"]
        with buyer.store.tx():          # as if the wallet died before writing its journal
            buyer.store.q("UPDATE escrows SET status = 'refunding' WHERE id = ?", (r["id"],))
        w = buyer.escrow.watch()
        self.assertEqual(len(w["refunds"]), 1, w)
        self.assertTrue(w["refunds"][0].get("carrier"))


class Failures(Base):
    def test_node_down_at_approval_fails_cleanly(self):
        p = self.make(BUYER_HL)
        r = p.escrow.lock(SELLER_HL, "30", 8, reason="big", request_key="k1")
        self.layer.down = True
        e = self.refused(lambda: p.approve(r["id"]), "not reachable")
        self.assertEqual(e.extra["status"], "failed")
        self.assertEqual(p.escrow.row(r["id"])["status"], "failed")
        self.assertEqual(p.store.spent_last_day(self.clock()), 0)
        w = p.escrow.watch()                                                   # the node is still down
        self.assertTrue(w["errors"], w)
        self.layer.down = False
        again = p.escrow.lock(SELLER_HL, "3", 8, reason="retry", request_key="k1")  # the key is free again
        self.assertEqual(again["status"], "locked")

    def test_approval_checks_the_fee_cap_again(self):
        p = self.make(BUYER_HL)
        r = p.escrow.lock(SELLER_HL, "30", 8, reason="big")
        self.layer.params["carrier_fee_base"] = 80 * COIN
        self.refused(lambda: p.approve(r["id"]), "above the owner's limit")
        self.assertEqual(p.escrow.row(r["id"])["status"], "failed")
        self.assertFalse([c for c in p.hl.calls if "lock" in c])

    def test_scheduled_fee_rise_counts(self):
        p = self.make(BUYER_HL)
        self.layer.params["schedule"] = [{"from_height": self.layer.height + 10, "carrier_fee_base": 70 * COIN}]
        self.refused(lambda: p.escrow.lock(SELLER_HL, "1", 8), "above the owner's limit")
        self.layer.params["schedule"] = [{"from_height": self.layer.height + 100, "carrier_fee_base": 70 * COIN}]
        self.assertEqual(p.escrow.lock(SELLER_HL, "1", 8, reason="later rise")["status"], "locked")

    def test_journal_keeps_an_unknown_lock_alive(self):
        p = self.make(BUYER_HL)
        p.hl.crash = "journal-only"
        e = self.refused(lambda: p.escrow.lock(SELLER_HL, "4", 8, reason="u"), "failed")
        self.clock.t += 5 * 3600
        self.assertEqual(p.escrow.watch()["settled"], [])                       # the wallet may still send it
        self.assertEqual(p.escrow.row(e.extra["id"])["status"], "locking")

    def test_unknown_lock_matched_by_T_not_only_amount(self):
        p = self.make(BUYER_HL)
        old = FakeHl(self.layer, BUYER_HL)._lock(["--blocks", "500", "--secret", "lock", SELLER_HL, str(4 * COIN)])
        p.hl.items = []
        p.hl.crash = "unknown-after-send"
        e = self.refused(lambda: p.escrow.lock(SELLER_HL, "4", 8, reason="u"), "failed")
        self.clock.t += 1200
        s = p.escrow.watch()["settled"]
        self.assertEqual(len(s), 1)
        self.assertNotEqual(s[0]["lock_id"], old["lock"])                         # same amount, other T: not it

    def test_pending_escrows_count_for_bcn_pay(self):
        p = self.make(BUYER_HL, max_pending=2)
        p.escrow.lock(SELLER_HL, "30", 8, reason="a")
        p.escrow.lock(STRANGER_HL, "1", 8, reason="b")
        self.assertEqual(p.status()["waiting_for_approval"], 2)
        self.refused(lambda: p.pay("bcnZ" + "C" * 94, "1", reason="c"), "wait for the owner's approval")
        self.clock.t += 25 * 3600
        self.assertEqual(p.status()["waiting_for_approval"], 0)                  # expired like payments


class Argv(unittest.TestCase):
    def test_secret_goes_by_stdin(self):
        d = tempfile.mkdtemp()
        try:
            fake = os.path.join(d, "hlwallet.py")
            with open(fake, "w") as f:
                f.write("import json, sys\nprint(json.dumps(sys.argv[1:]))\n")
            cfg = dict(be.DEFAULTS, escrow_hlwallet=fake, escrow_wallet=os.path.join(d, "w.json"),
                       escrow_bcn_address="bcnZ" + "A" * 94, escrow_walletd="127.0.0.1:1")
            hl = be.HlWallet(cfg, lambda: "")
            x = "ab" * 32
            self.assertNotIn(x, " ".join(hl.base()))
            out = hl("claim", "cd" * 32, secret=x)
            self.assertEqual(out[-3:], ["claim", "cd" * 32, x])                    # hlwallet still gets it
            self.assertEqual(hl("locks")[-1], "locks")
        finally:
            shutil.rmtree(d, ignore_errors=True)


class Rules(Base):
    def test_policy(self):
        p = self.make(BUYER_HL)
        self.refused(lambda: p.escrow.lock(SELLER_HL, "101", 8), "above the limit of 100 BCN per payment")
        self.refused(lambda: p.escrow.lock("hl1zz", "1", 8), "hidden-layer address")
        self.refused(lambda: p.escrow.lock(BUYER_HL, "1", 8), "own address")
        self.refused(lambda: p.escrow.lock(SELLER_HL, "1", 1), "hours must be")
        self.refused(lambda: p.escrow.lock(SELLER_HL, "1", 100), "hours must be")
        self.refused(lambda: p.escrow.lock(SELLER_HL, "1", 8, mode="x"), "mode must be")
        self.refused(lambda: p.escrow.lock(SELLER_HL, "1", 8, hash_hex="ab" * 32), "only for mode key")
        r = p.escrow.lock(SELLER_HL, "30", 8, reason="big")
        self.assertEqual(r["status"], "pending")
        self.assertIn("amount above 20 BCN", r["why"])
        r2 = p.escrow.lock(STRANGER_HL, "1", 8, reason="new")
        self.assertEqual((r2["status"], r2["why"]), ("pending", "new receiver"))
        self.assertEqual({x["id"] for x in p.pending()} >= {r["id"], r2["id"]}, True)
        self.assertEqual(p.store.spent_last_day(self.clock()), 0)           # waiting costs nothing
        a = p.approve(r["id"])
        self.assertEqual(a["status"], "locked")
        self.assertEqual(p.reject(r2["id"], "no")["status"], "rejected")
        self.refused(lambda: p.approve(r2["id"]), "no pending escrow")

    def test_daily_limit_shared_with_payments(self):
        p = self.make(BUYER_HL, max_per_day_bcn="100")
        p.escrow.lock(SELLER_HL, "15", 8, reason="a")                        # 15 + 50 carrier
        self.refused(lambda: p.escrow.lock(SELLER_HL, "1", 8), "daily limit")
        self.refused(lambda: p.pay(KNOWN, "40", reason="b"), "daily limit")
        p.pay(KNOWN, "10", reason="c")

    def test_off_and_idempotent_and_fee_cap(self):
        p = self.make(BUYER_HL, allow_send=False)
        self.refused(lambda: p.escrow.lock(SELLER_HL, "1", 8), "sending is turned off")
        q = self.make(BUYER_HL, escrow_enabled=False)
        self.refused(lambda: q.escrow.lock(SELLER_HL, "1", 8), "escrow is turned off")
        names = [t["name"] for t in bp.handle(q, {"id": 1, "method": "tools/list"})["result"]["tools"]]
        self.assertNotIn("bcn_escrow_lock", names)
        res = bp.handle(q, {"id": 2, "method": "tools/call", "params": {"name": "bcn_escrow_status", "arguments": {}}})
        self.assertTrue(res["result"]["isError"])
        r = self.make(BUYER_HL)
        a = r.escrow.lock(SELLER_HL, "2", 8, reason="k", request_key="order-7")
        b = r.escrow.lock(SELLER_HL, "2", 8, reason="k", request_key="order-7")
        self.assertEqual(a["id"], b["id"])
        self.assertIn("nothing new", b["note"])
        self.assertEqual(len([c for c in r.hl.calls if "lock" in c]), 1)
        self.layer.params["carrier_fee_base"] = 70 * COIN
        self.refused(lambda: r.escrow.lock(SELLER_HL, "2", 8), "above the owner's limit")
        self.layer.params["v5_height"] = 0
        self.refused(lambda: r.escrow.lock(SELLER_HL, "2", 8), "does not take timed payments")

    def test_policy_hash(self):
        a = self.make(BUYER_HL, escrow_enabled=False)
        plain = bp.BcnPay({"data_dir": a.store.folder, "allow_send": True, "allowlist": {KNOWN: "shop"},
                           "max_per_payment_bcn": "100", "max_per_day_bcn": "1000", "approve_above_bcn": "20"},
                          wallet=FakeWalletd(), clock=self.clock)
        self.made.append(plain)
        self.assertEqual(a.policy_hash(), plain.policy_hash())               # escrow off: the hash did not change
        b = self.make(BUYER_HL)
        c = self.make(BUYER_HL, escrow_max_hours=24)
        self.assertNotEqual(b.policy_hash(), c.policy_hash())

    def test_unknown_outcome(self):
        p = self.make(BUYER_HL)
        p.hl.crash = "unknown-after-send"
        e = self.refused(lambda: p.escrow.lock(SELLER_HL, "4", 8, reason="u"), "failed")
        eid = e.extra["id"]
        self.assertEqual(p.escrow.row(eid)["status"], "locking")
        self.assertEqual(p.store.spent_last_day(self.clock()), 4 * COIN + FEE)   # stays counted
        self.assertEqual(p.escrow.watch()["settled"], [])                         # too early to decide
        self.clock.t += 1200
        s = p.escrow.watch()["settled"]
        self.assertEqual(s[0]["status"], "locked")
        p.hl.crash = "unknown"                                                    # crashed before sending
        e = self.refused(lambda: p.escrow.lock(SELLER_HL, "6", 8, reason="v"), "failed")
        self.clock.t += 4 * 3600
        s = p.escrow.watch()["settled"]
        self.assertEqual(s, [{"id": e.extra["id"], "status": "failed"}])
        self.assertEqual(p.store.spent_last_day(self.clock()), 4 * COIN + FEE)    # only the lock that exists
        self.assertEqual(p.store.q("SELECT COUNT(*) AS n FROM escrow_spend WHERE escrow = ?", (e.extra["id"],))[0]["n"], 0)

    def test_mcp(self):
        buyer, seller = self.make(BUYER_HL), self.make(SELLER_HL)
        names = [t["name"] for t in bp.handle(buyer, {"id": 1, "method": "tools/list"})["result"]["tools"]]
        self.assertIn("bcn_escrow_lock", names)
        call = lambda p, n, a: bp.handle(p, {"id": 3, "method": "tools/call", "params": {"name": n, "arguments": a}})["result"]
        r = call(buyer, "bcn_escrow_lock", {"to": SELLER_HL, "amount": "2", "hours": 8, "reason": "t"})
        self.assertFalse(r["isError"], r)
        eid = r["structuredContent"]["id"]
        self.layer.mine(2)
        rel = call(buyer, "bcn_escrow_release", {"id": eid})["structuredContent"]
        c = call(seller, "bcn_escrow_claim", {"lock_id": rel["lock_id"], "secret": rel["secret"]})
        self.assertFalse(c["isError"], c)
        self.layer.mine(1)
        self.assertEqual(call(buyer, "bcn_escrow_status", {"id": eid})["structuredContent"]["status"], "claimed")
        self.assertTrue(buyer.status()["escrow_enabled"])


class Hardening(Base):
    """Findings of the audit of 25.12.2026."""

    def test_claim_floor_and_costly_claim(self):
        buyer, seller = self.make(BUYER_HL), self.make(SELLER_HL, escrow_min_claim_bcn="60")
        r = buyer.escrow.lock(SELLER_HL, "2", 8, reason="small")            # a claim's carrier costs 50
        self.layer.mine(2)
        self.assertTrue(seller.escrow.status()["incoming_locks"][0]["below_claim_floor"])
        x = buyer.escrow.release(r["id"])["secret"]
        self.refused(lambda: seller.escrow.claim(r["lock_id"], x), "below the owner's floor")
        self.assertFalse([c for c in seller.hl.calls if "claim" in c])       # hlwallet never ran
        self.assertEqual(seller.store.spent_last_day(self.clock()), 0)
        plain = self.make(SELLER_HL)                                         # no floor: claimed, with a warning
        self.assertIn("not less than", plain.escrow.claim(r["lock_id"], x)["warning"])

    def test_node_cannot_set_a_status_or_a_key(self):
        buyer = self.make(BUYER_HL)
        r = buyer.escrow.lock(SELLER_HL, "3", 8, reason="x")
        lk = self.layer.locks[r["lock_id"]]
        lk["state"] = "pending"                                              # a node that says strange things
        self.assertEqual(buyer.escrow.status(r["id"])["status"], "locked")
        lk.update(state="claimed", x="ff" * 32)                              # a key that is not this lock's
        buyer.escrow.sync()
        row = buyer.escrow.row(r["id"])
        self.assertEqual((row["status"], row["revealed"]), ("claimed", None))

    def test_hash_of_a_claimed_lock_is_not_paid_again(self):
        buyer, seller = self.make(BUYER_HL), self.make(SELLER_HL)
        o = seller.escrow.offer("result", "3")
        r = buyer.escrow.lock(SELLER_HL, "3", 8, mode="key", hash_hex=o["hash"], reason="first")
        self.layer.mine(2)
        seller.escrow.claim(r["lock_id"])
        self.layer.mine(2)
        self.refused(lambda: buyer.escrow.lock(SELLER_HL, "3", 8, mode="key", hash_hex=o["hash"], reason="again"),
                     "its key is public")

    def test_odd_wallet_answer_is_a_refusal_not_a_crash(self):
        seller = self.make(SELLER_HL)
        real = seller.escrow.hl
        seller.escrow.hl = lambda *a, **k: "not a list" if "locks" in a else real(*a, **k)
        self.refused(lambda: seller.escrow.status(), "unexpected list of locks")
        self.refused(lambda: seller.escrow.claim("ab" * 32), "unexpected list of locks")
        seller.escrow.hl = lambda *a, **k: [{"lock": "ab" * 32, "role": "receiver"}] if "locks" in a else real(*a, **k)
        self.refused(lambda: seller.escrow.status(), "unexpected list of locks")


if __name__ == "__main__":
    unittest.main(verbosity=1)
