#!/usr/bin/env python3
"""bcn-pay against the official x402 libraries (npm: @x402/core, fetch, express) on a private BCN testnet:

  1. the official buyer @x402/fetch buys from bcn402.py;
  2. bcn_fetch buys from the official seller @x402/express.

The libraries know nothing of BCN: bcn.mjs adds it. It is ours too, so this proves the HTTP side and that two separate
programs agree on the binding, not that an outsider read the document the same way.

  npm install --ignore-scripts @x402/core@2.35.0 @x402/fetch@2.35.0 @x402/express@2.35.0 express
  python3 -I interop_test.py [image]          (Linux, docker, node 20+; testnet_test.py in the parent folder)"""
import json, os, secrets, subprocess, sys, tempfile, threading, time, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ.setdefault("BCNPAY_TEST_PORT_BASE", "39800")
os.environ.setdefault("BCNPAY_TEST_DIR", os.path.join(HERE, "run"))
import testnet_test as T            # noqa: E402
import bcn402 as bx                 # noqa: E402
import bcnpay as bp                 # noqa: E402

NAMES = ("bcniop-node", "bcniop-wa", "bcniop-wv")
_dk = T.dk
T.dk = lambda name, *a, **k: _dk(name.replace("bcnpay-", "bcniop-") if name else name, *a, **k)
SHOP, JS = T.BASE + 90, T.BASE + 91


def buyer(A, method, url, body=None):
    """Run the official buyer and find blocks meanwhile, so its payment gets confirmed."""
    p = subprocess.Popen(["node", HERE + "/buyer.mjs", str(T.PA), str(T.NODE), A, method, url] + ([body] if body else []),
                         stdout=subprocess.PIPE, text=True, cwd=HERE)
    out = []
    reader = threading.Thread(target=lambda: out.extend(p.stdout), daemon=True)
    reader.start()
    end = time.time() + 120
    while p.poll() is None and time.time() < end:
        if T.rpc(T.NODE, "get_status")["result"]["transaction_pool_version"] and p.poll() is None:
            T.mine(A, 1)
    p.kill(); reader.join(5)
    got = {}
    for line in out:
        print("   ", line.strip()[:420])
        r = json.loads(line)
        got[r["step"]] = r
    return got


def official_buyer(A, V):
    print("1. @x402/fetch buys from bcn402")
    tmp = tempfile.mkdtemp(prefix="bcniop-shop-")
    clock = lambda: T.rpc(T.NODE, "get_status")["result"]["top_block_timestamp"]
    wall = bx.Paywall({"public_url": f"http://127.0.0.1:{SHOP}", "network": "bytecoin:testnet", "pay_to": V,
                       "secret": secrets.token_hex(32), "nodes": [f"http://127.0.0.1:{T.NODE}/json_rpc"], "data_dir": tmp,
                       "view_wallet_url": f"http://127.0.0.1:{T.PB}/json_rpc", "min_confirmations": 2,
                       "routes": {"/quote": {"price_bcn": "0.5", "demo": "quote"}}}, clock=clock)
    srv = bx.ThreadingHTTPServer(("127.0.0.1", SHOP), bx.make_handler(wall))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        for name, args in (("GET", ("GET", f"http://127.0.0.1:{SHOP}/quote?n=1")),
                           ("POST with a body", ("POST", f"http://127.0.0.1:{SHOP}/quote", '{"q":"снiг"}'))):
            got = buyer(A, *args)
            r = got.get("buy", {})
            T.check(r.get("status") == 200 and "quote" in r.get("body", ""), f"{name}: the buyer got the resource")
            T.check(len(r.get("sent", [])) == 1 and (r.get("receipt") or {}).get("success") is True
                    and r["receipt"]["transaction"] == r["sent"][0], f"{name}: one payment, and the receipt names it")
            o, d = got.get("another request", {}), got.get("same payment again", {})
            T.check(o.get("status") == 402, f"{name}: another request is refused ({(o.get('receipt') or {}).get('errorReason')})")
            T.check(d.get("status") == 402 and (d.get("receipt") or {}).get("errorReason") == "duplicate_settlement",
                    f"{name}: the same payment again is refused")
        T.check(len(wall.credits()) == 2, "bcn402 recorded two sales")
    finally:
        srv.shutdown(); srv.server_close(); wall.db.close()
        shutil.rmtree(tmp, ignore_errors=True)


def official_seller(A, V):
    print("2. bcn_fetch buys from @x402/express")
    tmp = tempfile.mkdtemp(prefix="bcniop-agent-")
    log = open(T.RUN + "/shop.log", "w+")
    shop = subprocess.Popen(["node", HERE + "/shop.mjs", str(JS), str(T.PB), str(T.NODE), V], stdout=log, stderr=log, cwd=HERE)
    host = f"127.0.0.1:{JS}"
    agent = bp.BcnPay({"walletd_url": f"http://127.0.0.1:{T.PA}/json_rpc", "data_dir": tmp, "allow_send": True,
                       "allowlist": {V: "official shop"}, "x402_allow_http": [host], "x402_allow_private": [host]})
    try:
        for _ in range(100):
            if T.port_busy(JS):
                break
            time.sleep(0.1)
        for n, (name, url, kw, want) in enumerate((
                ("GET", f"http://{host}/weather?city=Kyiv", {}, "snow"),
                ("POST with a body", f"http://{host}/echo", {"method": "POST", "body": '{"q":"снiг"}'}, "снiг"))):
            r = agent.fetch(url, "0.5", **kw)
            T.check(r.get("status") == "waiting_for_confirmation", f"{name}: paid, not in a block yet ({r.get('status')})")
            T.mine(A, 1)
            r = agent.fetch(url, "0.5", **kw)
            T.check(r.get("status") == "waiting_for_confirmation", f"{name}: 1 of 2 confirmations: waits ({r.get('status')})")
            T.mine(A, 1)
            r = agent.fetch(url, "0.5", **kw)
            print("   ", json.dumps(r, ensure_ascii=False)[:420])
            T.check(r.get("http_status") == 200 and r.get("paid") is True and want in r.get("body", ""),
                    f"{name}: bcn_fetch got the resource")
            T.check(len(agent.recent()["payments"]) == n + 1, f"{name}: one payment for it")
        spent = [p["id"] for p in agent.recent()["payments"]]
        for pid in spent:
            row = agent.store.q("SELECT * FROM x402 WHERE id = ?", (pid,))[0]
            T.check(row["remaining"] == 0, "the payment is marked as used")
    finally:
        agent.store.close()
        shop.terminate(); shop.wait(10)
        log.seek(0); print("    shop log:", " | ".join(x.strip() for x in log)[:900]); log.close()
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    busy = [p for p in (T.NODE, T.P2P, T.PA, T.PB, SHOP, JS) if T.port_busy(p)]
    if busy or os.path.lexists(T.RUN):
        print("ports in use:", busy, "or", T.RUN, "exists"); return 2
    for d in ("node", "wda", "wdv"):
        os.makedirs(f"{T.RUN}/{d}")
    try:
        T.dk("bcnpay-node", ["bytecoind", "--net=test", "--data-folder=/run/t/node",
                             f"--bytecoind-bind-address=127.0.0.1:{T.NODE}", f"--p2p-bind-address=127.0.0.1:{T.P2P}"])
        T.wait(T.NODE)
        T.make_wallet("a"); T.make_wallet("b")
        T.dk(None, ["walletd", "--net=test", "--wallet-file=/run/t/b.wallet", "--data-folder=/run/t/wdv",
                    "--export-view-only=/run/t/v.wallet"], detach=False, inp="pw\n")
        A, V = T.start_walletd("a", T.PA), T.start_walletd("v", T.PB)
        T.PC = T.PB
        T.mine(A, 60)
        official_buyer(A, V)
        official_seller(A, V)
    finally:
        for n in NAMES:
            subprocess.run(["sudo", "-n", "docker", "stop", "-t", "5", n], capture_output=True)
    print("\nALL OK" if not T.FAILS else f"\n{len(T.FAILS)} FAILED: {T.FAILS}")
    return 1 if T.FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
