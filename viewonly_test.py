#!/usr/bin/env python3
"""x402 `transaction-proof` (mode `commitment`) on real software: what a view-only BCN wallet sees, and bcn402
selling over HTTP with such a wallet.

Private BCN testnet, like testnet_test.py (Linux, docker, `sudo -n docker`). The seller's full wallet is never opened
online: only its view-only export runs in walletd. The payer puts the 32-byte commitment into the Payment ID.
Usage: BCNPAY_TEST_PORT_BASE=39600 BCNPAY_TEST_DIR=/some/new/dir python3 -I viewonly_test.py [IMAGE]"""
import base64, hashlib, json, os, secrets, shutil, sys, tempfile, threading, urllib.error, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("BCNPAY_TEST_PORT_BASE", "39600")
os.environ.setdefault("BCNPAY_TEST_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "run-viewonly"))
import bcn402 as bx
import bcnpay as bp
import testnet_test as T

NAMES = ("bcnvo-node", "bcnvo-wa", "bcnvo-wv")
_dk = T.dk
T.dk = lambda name, *a, **k: _dk(name.replace("bcnpay-", "bcnvo-") if name else name, *a, **k)
PRICE = 50000000


def commitment(network, amount, pay_to, secret, request_hash=""):
    """scheme_exact_transaction_proof.md, mode commitment: SHA-256(JCS(binding) || secret)."""
    binding = {"domain": "x402:exact:transaction-proof:commit:1", "network": network, "asset": "BCN",
               "amount": str(amount), "payTo": pay_to, "requestHash": request_hash}
    # all keys and values are ASCII strings, so sorted keys without spaces is exactly RFC 8785
    jcs = json.dumps(binding, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return hashlib.sha256(jcs + secret).hexdigest(), jcs.decode()


def incoming(port, address, tx, top):
    """(payment id, amount to address, raw transaction) as the wallet on `port` sees tx."""
    r = T.rpc(port, "get_transfers", {"address": address, "from_height": max(0, top - 5), "to_height": top, "forward": True})
    for b in r["result"]["blocks"]:
        for t in b["transactions"]:
            if t["hash"] == tx:
                return t.get("payment_id", ""), sum(x["amount"] for x in t.get("transfers", [])
                                                    if x.get("ours") and x.get("address") == address and x["amount"] > 0), t
    return None


def shop(A, V, pay):
    """bcn402 over HTTP, with the real node and the seller's view-only wallet."""
    tmp = tempfile.mkdtemp(prefix="bcnvo-shop-")
    port = T.BASE + 90
    shift = [0]
    # blocks of a private chain carry old times, so the shop's clock follows the chain
    clock = lambda: T.rpc(T.NODE, "get_status")["result"]["top_block_timestamp"] + shift[0]
    wall = bx.Paywall({"public_url": f"http://127.0.0.1:{port}", "network": "bytecoin:testnet", "pay_to": V,
                       "secret": secrets.token_hex(32), "nodes": [f"http://127.0.0.1:{T.NODE}/json_rpc"], "data_dir": tmp,
                       "view_wallet_url": f"http://127.0.0.1:{T.PB}/json_rpc", "min_confirmations": 2,
                       "routes": {"/quote": {"price_bcn": "0.5", "demo": "quote"}}}, clock=clock)
    srv = bx.ThreadingHTTPServer(("127.0.0.1", port), bx.make_handler(wall))
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def http(path, payload=None):
        h = {"PAYMENT-SIGNATURE": base64.b64encode(json.dumps(payload).encode()).decode()} if payload else {}
        try:
            r = urllib.request.urlopen(urllib.request.Request(wall.cfg["public_url"] + path, headers=h), timeout=60)
        except urllib.error.HTTPError as x:
            r = x
        with r:
            dec = lambda n: json.loads(base64.b64decode(r.headers[n])) if r.headers[n] else {}
            return r.status, r.read(), dec("PAYMENT-REQUIRED"), dec("PAYMENT-RESPONSE")

    def buy(path, to=V, amount=PRICE, **kw):
        pr = http(path)[2]
        acc = [a for a in pr["accepts"] if a["extra"].get("assetTransferMethod") == "transaction-proof"][0]
        s = secrets.token_bytes(32)
        com = commitment(acc["network"], acc["amount"], acc["payTo"], s, acc["extra"]["requestHash"])[0]
        return {"x402Version": 2, "resource": pr["resource"], "accepted": acc,
                "payload": {"transactionId": pay(to, amount, com, **kw), "secret": s.hex()}}

    def answer(path, p):
        s, _, _, st = http(path, p)
        return s, st.get("errorReason", "").replace("invalid_exact_transaction_proof_", "")

    try:
        T.check(len(http("/quote")[2].get("accepts", [])) == 2, "bcn402 offers transaction-proof beside prepaid units")
        good, short, away, late = buy("/quote?n=1"), buy("/quote", amount=PRICE - 1), buy("/quote", to=A), buy("/quote")
        locked = buy("/quote", lock=T.node_h() + 100000)
        got = answer("/quote?n=1", good)
        T.check(got == (402, "transaction_not_found"), f"in the pool: not accepted yet {got}")
        T.mine(A, 1)
        got = answer("/quote?n=1", good)
        T.check(got == (402, "settlement_pending"), f"1 of 2 confirmations: pending {got}")
        T.mine(A, 1)
        for name, path, p, want in (("another request", "/quote?n=2", good, "request_mismatch"),
                                    ("too little", "/quote", short, "insufficient_amount"),
                                    ("paid to someone else", "/quote", away, "transfer_mismatch"),
                                    ("time-locked coins", "/quote", locked, "transfer_mismatch")):
            got = answer(path, p)
            T.check(got == (402, want), f"{name}: refused {got}")
        thief = json.loads(json.dumps(good))
        thief["payload"]["secret"] = secrets.token_hex(32)
        got = answer("/quote?n=1", thief)
        T.check(got == (402, "commitment"), f"an observer without the secret: refused {got}")
        s, body, _, st = http("/quote?n=1", good)
        print("  answer:", s, body.decode()[:120], json.dumps(st))
        T.check(s == 200 and b"quote" in body and st.get("success") is True, "the buyer gets the resource")
        T.check(st.get("transaction") == good["payload"]["transactionId"] and st.get("payer") == "", "receipt")
        got = answer("/quote?n=1", good)
        T.check(got == (402, "duplicate_settlement"), f"the same payment again: refused {got}")

        print("bcn_fetch buys from it")
        full = wall.payment_required

        def only_tp(*args, **kw):                       # a seller that offers nothing but transaction-proof
            pr = full(*args, **kw)
            pr["accepts"] = [a for a in pr["accepts"] if "assetTransferMethod" in a["extra"]]
            return pr
        wall.payment_required = only_tp
        host = f"127.0.0.1:{port}"
        agent = bp.BcnPay({"walletd_url": f"http://127.0.0.1:{T.PA}/json_rpc", "data_dir": os.path.join(tmp, "agent"),
                           "allow_send": True, "allowlist": {V: "shop"}, "x402_allow_http": [host],
                           "x402_allow_private": [host]})
        url = wall.cfg["public_url"] + "/quote?agent=1"
        r = agent.fetch(url, "0.5")
        T.check(r.get("status") == "waiting_for_confirmation", f"paid once, waits ({r.get('status')})")
        T.mine(A, 1)
        T.check(agent.fetch(url, "0.5").get("status") == "waiting_for_confirmation", "1 of 2 confirmations: still waits")
        T.mine(A, 1)
        r2 = agent.fetch(url, "0.5", payment=r["payment"])
        print("  answer:", json.dumps(r2)[:400])
        T.check(r2.get("http_status") == 200 and r2.get("paid") is True and "quote" in r2.get("body", ""),
                "bcn_fetch got the resource")
        T.check(len(agent.recent()["payments"]) == 1 and len(wall.credits()) == 2, "one payment for it")
        agent.store.close()
        wall.payment_required = full
        shift[0] = 7200 + 3600
        got = answer("/quote", late)
        T.check(got == (402, "expired"), f"a proof older than the limit: refused {got}")
        T.check(len(wall.credits()) == 2, "two sales recorded, nothing else")
    finally:
        srv.shutdown(); srv.server_close(); wall.db.close()
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    busy = [p for p in (T.NODE, T.P2P, T.PA, T.PB, T.BASE + 90) if T.port_busy(p)]
    if busy:
        print("ports already in use:", busy); sys.exit(2)
    if os.path.lexists(T.RUN):
        print(T.RUN, "exists; remove it or choose another BCNPAY_TEST_DIR"); sys.exit(2)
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
        info = T.rpc(T.PB, "get_wallet_info")["result"]
        print("seller wallet:", {k: info.get(k) for k in ("view_only", "wallet_type", "net")})
        T.check(info.get("view_only") is True, "the seller's running wallet is view-only")
        T.mine(A, 60)

        def pay(to, amount, pid, lock=0):
            r = T.rpc(T.PA, "create_transaction", {"transaction": {"transfers": [{"address": to, "amount": amount}],
                      "payment_id": pid, "anonymity": 3, "unlock_block_or_timestamp": lock}, "spend_addresses": [], "any_spend_address": True,
                      "change_address": A, "confirmed_height_or_depth": -1, "fee_per_byte": 0})
            if "error" in r:
                print("create_transaction", r); sys.exit(1)
            r = r["result"]
            s = T.rpc(T.PA, "send_transaction", {"binary_transaction": r["binary_transaction"]})
            assert s.get("result", {}).get("send_result") == "broadcast", s
            return r["transaction"]["hash"]

        secret = secrets.token_bytes(32)
        com, jcs = commitment("bytecoin:testnet", PRICE, V, secret)
        good = pay(V, PRICE, com)
        T.mine(A, 1)
        other = pay(A, PRICE, com)                      # same Payment ID, copied from the chain, but not to the seller
        T.mine(A, 1)
        top = T.node_h()
        got = incoming(T.PB, V, good, top)
        T.check(got is not None, "the view-only wallet sees the payment")
        pid, amount, raw = got
        print("  transaction as the seller sees it:", json.dumps(raw)[:1500])
        T.check(pid.lower() == com, "Payment ID carries the 32-byte commitment")
        T.check(amount == PRICE, f"the exact amount is visible ({amount})")
        T.check(commitment("bytecoin:testnet", PRICE, V, secret)[0] == pid.lower(), "the secret opens the commitment")
        for what, args in (("amount", ("bytecoin:testnet", 1, V)), ("payTo", ("bytecoin:testnet", PRICE, A)),
                           ("network", ("bytecoin:mainnet", PRICE, V))):
            T.check(commitment(*args, secret)[0] != com, f"another {what} does not open it")
        seen = incoming(T.PB, V, other, top)
        T.check(seen is None or seen[1] == 0, "a copy of the Payment ID paid to someone else gives the seller nothing")
        senders = [x for x in raw.get("transfers", []) if x["amount"] < 0 or x.get("address") == A]
        T.check(not senders, "the payer's address is NOT visible to the seller")
        conf = top - raw["block_height"] + 1
        T.check(conf == 2 and raw.get("block_hash"), f"block and depth are known ({conf} confirmations)")
        node = T.rpc(T.NODE, "get_raw_transaction", {"hash": good})["result"]["transaction"]
        T.check(node["payment_id"].lower() == com, "any node shows the same Payment ID")
        T.check("timestamp" in raw or "timestamp" in node, "block time is known (proof age)")
        print("bcn402 with the view-only wallet")
        shop(A, V, pay)
        T.mine_at_once(A, 12)
        r = T.rpc(T.PB, "create_transaction", {"transaction": {"transfers": [{"address": A, "amount": 1000000}],
                  "anonymity": 0}, "any_spend_address": True, "change_address": V, "confirmed_height_or_depth": 0})
        print("  spending from the view-only wallet:", json.dumps(r.get("error", r))[:200])
        T.check("error" in r, "the seller's server cannot spend")
        print("\nTEST VECTOR", json.dumps({"payTo": V, "binding": jcs, "secret": secret.hex(), "commitment": com, "tx": good}))
    finally:
        for n in NAMES:
            T.subprocess.run(["sudo", "-n", "docker", "stop", "-t", "5", n], capture_output=True)
    print("\nALL OK" if not T.FAILS else f"\n{len(T.FAILS)} FAILED: {T.FAILS}")
    return 1 if T.FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
