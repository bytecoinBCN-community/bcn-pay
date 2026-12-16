#!/usr/bin/env python3
"""End-to-end test of bcn-pay escrow (bcnescrow.py) on a private BCN testnet with the hidden layer's timed payment
(HTX v5): unmodified bytecoind, walletd with patch 0005, hlnode, a relay, and the real hlwallet.py run by bcn-pay.

  HL_DIR=/path/to/hidden-v5 python3 escrowtest.py      (needs docker and the image with walletd patch 0005)

Uses the stack helpers of hltest.py, on its own ports and container names (bcnesc-*), so it does not collide with
the hidden-layer tests."""
import json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
HL_DIR = os.environ.get("HL_DIR") or sys.exit("set HL_DIR to the folder of the hidden layer's code (hidden-v5)")
sys.path.insert(0, HL_DIR)
sys.path.insert(0, HERE)
import hltest as t          # noqa: E402
import hlproto as hp        # noqa: E402
from hlwallet import Wallet, http_get   # noqa: E402
import bcnpay as bp         # noqa: E402

t.RUN = HERE + "/run"
t.NODE, P2P = 29341, 29340
t.WD = {"a": 29330, "b": 29331, "f": 29335}
t.HL = "127.0.0.1:29350"
RELAY = "127.0.0.1:29355"
_dk = t.dk
t.dk = lambda name, args, **kw: _dk(name.replace("bcnhl-", "bcnesc-") if name else name, args, **kw)
COIN, check = t.COIN, t.check
NAMES = ["bcnesc-node"] + ["bcnesc-w" + n for n in t.WD]


def make_pay(who, port, bcn_addr, hl_wallet, **extra):
    cfg = {"walletd_url": f"http://127.0.0.1:{port}/json_rpc", "data_dir": f"{t.RUN}/{who}-pay", "allow_send": True,
           "max_per_payment_bcn": "20", "max_per_day_bcn": "100", "approve_above_bcn": "10",
           "unknown_recipient": "approve", "escrow_enabled": True, "escrow_hlwallet": f"{HL_DIR}/hlwallet.py",
           "escrow_wallet": f"{t.RUN}/{hl_wallet}.json", "escrow_node": t.HL, "escrow_walletd": f"127.0.0.1:{port}",
           "escrow_bcn_address": bcn_addr, "escrow_min_hours": 0.5, "escrow_max_hours": 10,
           "escrow_python": sys.executable, "escrow_timeout_s": 600}
    cfg.update(extra)
    path = f"{t.RUN}/{who}-config.json"
    with open(path, "w") as f:
        json.dump(cfg, f, indent=1)
    os.chmod(path, 0o600)
    return bp.BcnPay(bp.load_config(path)), path


def cli(cfg_path, *args):
    r = subprocess.run([sys.executable, "-I", f"{HERE}/bcnpay.py", "-c", cfg_path, *args], capture_output=True,
                       text=True, timeout=900)
    if r.returncode:
        raise SystemExit(f"bcnpay {args}: {r.stdout[-500:]} {r.stderr[-1500:]}")
    return json.loads(r.stdout)


def state(lid):
    return {x["id"]: x for x in http_get(t.HL, "/locks")["locks"]}[lid]


def settle(A, n=3):
    t.mine(A, n)
    t.sync_all()


def run(A, B, alice, bob, shop, params):
    print("\n== 0. peg-in for the buyer; v5 on")
    t.post(f"127.0.0.1:{t.WD['a']}", A, alice.build([(alice.address(), 10 * COIN)] * 3, 0, pegin=30 * COIN),
           params["federation_address"], 30 * COIN, min_fee=params["carrier_fee_base"])
    settle(A)
    while t.node_h() < params["v5_height"] + 2:
        t.mine(A, 1)
    t.sync_all()
    check("buyer has 30 BCN in the layer", t.hl_balance(alice) == 30 * COIN, t.hl_balance(alice))
    buyer, bcfg = make_pay("buyer", t.WD["a"], A, "alice", max_per_day_bcn="30",
                           escrow_allowlist={bob.address(): "bob (seller)", shop.address(): "shop (seller)"})
    seller, scfg = make_pay("seller", t.WD["b"], B, "bob")
    shopp, _ = make_pay("shop", t.WD["b"], B, "shop", escrow_relay=RELAY)

    print("\n== 1. mode release: buyer locks 3 BCN for bob, accepts, bob claims with his own BCN wallet")
    r = buyer.escrow.lock(bob.address(), "3", 4, terms="summarise 10 papers", reason="summary job",
                          request_key="job-1")
    print("lock:", r)
    check("locked at once (known receiver, below the approval threshold)", r["status"] == "locked", r)
    lid = r["lock_id"]
    check("counted: 3 BCN + carrier fee", buyer.store.spent_last_day(time.time()) >= 3 * COIN)
    again = buyer.escrow.lock(bob.address(), "3", 4, reason="summary job", request_key="job-1")
    check("same request_key: nothing new", again["id"] == r["id"] and "nothing new" in again.get("note", ""))
    settle(A)
    check("the lock is open on the layer", state(lid)["state"] == "open")
    inc = seller.escrow.status()["incoming_locks"]
    check("seller sees the lock and its amount", [(i["lock_id"], i["amount_bcn"]) for i in inc] == [(lid, "3")], inc)
    for bad, text in ((lambda: seller.escrow.claim(lid), "needs the buyer's secret"),
                      (lambda: seller.escrow.claim(lid, "00" * 32), "does not open")):
        try:
            bad()
            check(text, False, "no error")
        except bp.PayError as e:
            check("seller refused: " + text, text in str(e), e)
    try:
        buyer.escrow.refund(r["id"])
        check("refund before T refused", False)
    except bp.PayError as e:
        check("refund before T refused by hlwallet", "refund possible from" in str(e), e)
    rel = buyer.escrow.release(r["id"])
    check("release gives the secret", len(rel["secret"]) == 64)
    c = seller.escrow.claim(lid, rel["secret"])
    print("claim:", c)
    check("claim sent", c["status"] == "claiming" and c.get("carrier"), c)
    settle(A)
    check("buyer sees claimed", buyer.escrow.status(r["id"])["status"] == "claimed")
    check("seller sees claimed", seller.escrow.status(lid)["status"] == "claimed")
    check("bob has 3 BCN in the layer", t.hl_balance(bob) == 3 * COIN, t.hl_balance(bob))

    print("\n== 2. mode key: the shop encrypts its result, buyer locks under the hash, shop claims via the relay")
    o = shopp.escrow.offer("RESULT: 42 is the answer", "2", terms="one answer")
    dust = buyer.escrow.lock(shop.address(), "0.5", 4, mode="key", hash_hex=o["hash"], reason="underpaid")
    settle(A)
    try:
        shopp.escrow.claim(dust["lock_id"])
        check("a lock below the price is not claimed", False)
    except bp.PayError as e:
        check("a lock below the price is not claimed (key stays secret)", "less than the offer's price" in str(e)
              and state(dust["lock_id"])["x"] is None, e)
    check("offer: shop's address", o["address"] == shop.address())
    r2 = buyer.escrow.lock(shop.address(), "2", 4, mode="key", hash_hex=o["hash"], reason="an answer")
    check("locked under the shop's hash", r2["status"] == "locked" and r2["hash"] == o["hash"], r2)
    settle(A)
    inc = shopp.escrow.status()["incoming_locks"]
    check("the shop sees it matches its offer",
          any(i["lock_id"] == r2["lock_id"] and i.get("matches_offer") == o["id"] for i in inc), inc)
    try:
        buyer.escrow.open(r2["id"], o["ciphertext"])
        check("open before claim refused", False)
    except bp.PayError as e:
        check("open before the claim refused", "has not claimed" in str(e), e)
    c2 = shopp.escrow.claim(r2["lock_id"])
    print("claim via relay:", c2)
    check("claim through the relay sent", c2.get("carrier"), c2)
    c3 = shopp.escrow.claim(r2["lock_id"])
    check("a second claim sends nothing", "already sent" in c3.get("note", "") and not c3.get("carrier"), c3)
    check("shop paid no BCN (relay paid from the lock)", shopp.store.spent_last_day(time.time()) == 0)
    settle(A)
    st = buyer.escrow.status(r2["id"])
    check("buyer sees claimed", st["status"] == "claimed", st)
    got = buyer.escrow.open(r2["id"], o["ciphertext"])
    check("the claim's public key opens the result", got.get("untrusted_content") == "RESULT: 42 is the answer", got)
    check("key revealed on the layer = what opened it", state(r2["lock_id"])["x"] is not None)
    shop_bal = t.hl_balance(shop)
    check("shop has 2 BCN minus the relay's price", 0 < shop_bal < 2 * COIN, shop_bal)

    print("\n== 3. nobody claims: escrow-watch (command line) takes the money back after T")
    before = t.hl_balance(alice)
    r3 = buyer.escrow.lock(bob.address(), "1", 1, reason="never delivered")
    check("locked", r3["status"] == "locked", r3)
    T = r3["T"]
    settle(A)
    w = cli(bcfg, "escrow-watch")
    check("watch before T: nothing to refund", w["refunds"] == [], w)
    while t.node_h() < T + 1:
        t.mine(A, 5)
    t.sync_all()
    w = cli(bcfg, "escrow-watch")
    print("watch:", w)
    check("watch sent the refund", len(w["refunds"]) == 1 and w["refunds"][0].get("carrier"), w)
    settle(A)
    check("refunded on the layer", state(r3["lock_id"])["state"] == "refunded")
    check("buyer status refunded", cli(bcfg, "escrow", r3["id"])["status"] == "refunded")
    fee = params["min_fee"] + 2 * params["fee_per_output"]
    check("buyer got the 1 BCN back (minus the lock's layer fee)", t.hl_balance(alice) == before - fee,
          (before, t.hl_balance(alice)))

    print("\n== 4. the owner's rules")
    r4 = buyer.escrow.lock(bob.address(), "12", 4, reason="big job")
    check("above 10 BCN waits for the owner", r4["status"] == "pending", r4)
    p = cli(bcfg, "pending")
    check("the owner sees it in pending", any(x["id"] == r4["id"] for x in p), p)
    a = cli(bcfg, "approve", r4["id"])
    check("approved on the command line and locked", a["status"] == "locked", a)
    settle(A)
    check("the approved lock is open on the layer", state(a["lock_id"])["state"] == "open")
    spent = buyer.store.spent_last_day(time.time())
    print("spent in 24 h:", bp.bcn(spent))
    try:
        buyer.escrow.lock(bob.address(), "20", 4, reason="too much")
        check("daily limit", False)
    except bp.PayError as e:
        check("the daily limit counts locks and fees", "daily limit" in str(e), e)
    check("audit chain intact", buyer.store.verify_audit()["intact"] and seller.store.verify_audit()["intact"])
    st = http_get(t.HL, "/status")
    relay = Wallet(f"{t.RUN}/relay.json")
    locked = 12 * COIN + COIN // 2         # r4 and the underpaid lock are still open: in nobody's balance
    tot = sum(t.hl_balance(w) for w in (alice, bob, shop, relay)) + st["carry"] + locked
    check("hidden balances + open locks + carry == pegged in", tot == st["hidden_supply"] == 30 * COIN, (tot, st))
    check("node without errors", st["error"] is None, st["error"])


def main():
    busy = subprocess.run(["sudo", "-n", "docker", "ps", "--format", "{{.Names}}"], capture_output=True,
                          text=True).stdout.split()
    if set(busy) & set(NAMES):
        raise SystemExit("bcnesc-* containers are running: another escrowtest?")
    t.sh(["sudo", "-n", "rm", "-rf", t.RUN]); os.makedirs(t.RUN)
    for d in ("node", "wda", "wdb", "wdf"):
        os.makedirs(f"{t.RUN}/{d}")
    t.dk("bcnhl-node", ["bytecoind", "--net=test", "--data-folder=/run/t/node",
                        f"--bytecoind-bind-address=127.0.0.1:{t.NODE}", f"--p2p-bind-address=127.0.0.1:{P2P}"])
    t.wait(t.NODE)
    for n in t.WD:
        t.make_wallet(n)
    A, B, F = (t.start_walletd(n) for n in ("a", "b", "f"))
    t.mine(A, 60); t.mine(B, 60); t.mine(A, 15)
    ws = [Wallet.create(f"{t.RUN}/{n}.json") for n in ("alice", "bob", "shop", "relay")]
    h = t.node_h()
    params = dict(hp.DEFAULT_PARAMS, start_height=h + 1, federation_address=F,
                  **dict(t.FAST, carrier_fee_base=COIN // 10), v5_height=h + 8, min_lock_blocks=10,
                  max_lock_blocks=400)
    json.dump(params, open(f"{t.RUN}/params.json", "w"), indent=1)
    ps = [subprocess.Popen([sys.executable, f"{HL_DIR}/hlnode.py", "--params", f"{t.RUN}/params.json", "--bytecoind",
                            f"127.0.0.1:{t.NODE}", "--fed-walletd", f"127.0.0.1:{t.WD['f']}", "--bind", t.HL,
                            "--poll", "1"], stdout=open(f"{t.RUN}/hlnode.log", "w"), stderr=subprocess.STDOUT)]
    try:
        time.sleep(2); t.sync_all()
        ps.append(subprocess.Popen([sys.executable, f"{HL_DIR}/hlrelay.py", "--wallet", f"{t.RUN}/relay.json",
                                    "--node", t.HL, "--walletd", f"127.0.0.1:{t.WD['b']}", "--bcn-address", B,
                                    "--bind", RELAY], stdout=open(f"{t.RUN}/relay.log", "w"),
                                   stderr=subprocess.STDOUT))
        run(A, B, ws[0], ws[1], ws[2], params)
    finally:
        for p in ps:
            p.terminate()
    print("\nRESULT:", "ALL OK" if not t.FAILS else "FAILED: " + ", ".join(t.FAILS))


if __name__ == "__main__":
    try:
        main()
    finally:
        for n in NAMES:
            subprocess.run(["sudo", "-n", "docker", "kill", n], capture_output=True)
