#!/usr/bin/env python3
"""Can a seller settle x402 `transaction-proof` payments (mode `commitment`) with a view-only BCN wallet?

Private BCN testnet, like testnet_test.py (Linux, docker, `sudo -n docker`). The seller's full wallet is never opened
online: only its view-only export runs in walletd. The payer puts the 32-byte commitment into the Payment ID.
Usage: BCNPAY_TEST_PORT_BASE=39600 BCNPAY_TEST_DIR=/some/new/dir python3 -I viewonly_test.py [IMAGE]"""
import hashlib, json, os, secrets, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("BCNPAY_TEST_PORT_BASE", "39600")
os.environ.setdefault("BCNPAY_TEST_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "run-viewonly"))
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


def main():
    busy = [p for p in (T.NODE, T.P2P, T.PA, T.PB) if T.port_busy(p)]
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

        def pay(to, amount, pid):
            r = T.rpc(T.PA, "create_transaction", {"transaction": {"transfers": [{"address": to, "amount": amount}],
                      "payment_id": pid, "anonymity": 3}, "spend_addresses": [], "any_spend_address": True,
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
        T.mine(A, 12)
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
