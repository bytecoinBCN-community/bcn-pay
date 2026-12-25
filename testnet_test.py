#!/usr/bin/env python3
"""bcn-pay end to end on a private BCN testnet (Linux host with docker and `sudo -n docker`; binaries from a docker
image, everything on 127.0.0.1). Working folder: $BCNPAY_TEST_DIR, default ./run next to this file.

Agent A pays service B through the real MCP stdio server; B issues and checks invoices through its own server;
the owner approves and rejects through the CLI. Usage: python3 -I testnet_test.py [IMAGE]"""
import json, os, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = sys.argv[1] if len(sys.argv) > 1 else "bytecoin:p3-run"   # 3.5.1-p3: Copper messages + 100 BCN message fee
RUN = os.path.abspath(os.environ.get("BCNPAY_TEST_DIR") or os.path.join(HERE, "run"))
# every port is base + offset; BCNPAY_TEST_PORT_BASE moves them all (another testnet on the same host must not be hit)
BASE = int(os.environ.get("BCNPAY_TEST_PORT_BASE") or 39100)
NODE, P2P, PA, PB, PC = BASE + 81, BASE + 80, BASE + 70, BASE + 71, BASE + 72
X402, NOTARY = BASE + 310, BASE + 330
UID = f"{os.getuid()}:{os.getgid()}"
FAILS = []


def check(cond, what):
    print(("  ok   " if cond else "  FAIL ") + what)
    if not cond:
        FAILS.append(what)


def sh(cmd, inp=None):
    r = subprocess.run(cmd, input=inp, capture_output=True, text=True)
    if r.returncode != 0:
        print("CMD FAILED", cmd, r.stdout[-2000:], r.stderr[-2000:]); sys.exit(1)
    return r.stdout


def dk(name, args, detach=True, inp=None):
    base = ["sudo", "-n", "docker", "run", "--rm", "--network", "host", "--user", UID, "-v", f"{RUN}:/run/t",
            "--entrypoint", args[0]]
    base += ["-d", "--name", name] if detach else ["-i"]
    return sh(base + [IMG] + args[1:], inp)


def rpc(port, method, params=None):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{port}/json_rpc", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def wait(port):
    for _ in range(120):
        try:
            rpc(port, "get_status"); return
        except Exception:
            time.sleep(1)
    print("timeout", port); sys.exit(1)


def make_wallet(n):
    mn = dk(None, ["walletd", "--create-mnemonic"], detach=False).strip().splitlines()[-1]
    dk(None, ["walletd", "--net=test", "--create-wallet", f"--wallet-file=/run/t/{n}.wallet"], detach=False,
       inp=f"{mn}\n\npw\npw\n")


def start_walletd(n, port):
    dk(f"bcnpay-w{n}", ["sh", "-c", f"printf 'pw\\n\\n\\n' | exec walletd --net=test --wallet-file=/run/t/{n}.wallet "
                        f"--walletd-bind-address=127.0.0.1:{port} --data-folder=/run/t/wd{n} "
                        f"--bytecoind-remote-address=127.0.0.1:{NODE}"])
    wait(port)
    return rpc(port, "get_addresses")["result"]["addresses"][0]


def node_h():
    return rpc(NODE, "get_status")["result"]["top_block_height"]


def mine(addr, n):
    """The last 6 blocks one at a time. Blocks of a private chain carry times older than the wallets, so when a wallet
    misses one it starts its list of blocks again from the next, and a payment that looks 6 blocks back
    is refused with 'You cannot send to amethyst address before amethyst upgrade'."""
    if n > 6:
        mine_at_once(addr, n - 6)
    for _ in range(min(n, 6)):
        mine_at_once(addr, 1)


def mine_at_once(addr, n):
    dk(None,["minerd", f"--wallet-address={addr}", f"--bytecoind-address=127.0.0.1:{NODE}", f"--limit={n}",
              "--miner-secret=" + "11" * 32], detach=False)
    h = node_h()
    for p in (PA, PB, PC):
        for _ in range(300):
            s = rpc(p, "get_status")["result"]
            if s.get("top_block_height") == h:
                break
            time.sleep(1)


class Mcp:
    """A minimal MCP client: the real bcnpay.py over stdio."""

    def __init__(self, cfg):
        self.p = subprocess.Popen([sys.executable, "-I", os.path.join(HERE, "bcnpay.py"), "-c", cfg, "mcp"],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=sys.stderr)
        self.n = 0
        init = self.req("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                       "clientInfo": {"name": "testnet_test", "version": "1"}})
        assert init["result"]["serverInfo"]["name"] == "bcn-pay"
        self.p.stdin.write(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n'); self.p.stdin.flush()

    def req(self, method, params):
        self.n += 1
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params}).encode() + b"\n")
        self.p.stdin.flush()
        r = json.loads(self.p.stdout.readline())
        assert r["id"] == self.n, r
        return r

    def tool(self, name, **args):
        r = self.req("tools/call", {"name": name, "arguments": args})["result"]
        return r["structuredContent"], r["isError"]

    def close(self):
        self.p.stdin.close(); self.p.wait(10)


def cli(cfg, *args):
    r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "bcnpay.py"), "-c", cfg, *args],
                       capture_output=True, text=True, timeout=180)
    return r.returncode, r.stdout, r.stderr


def config(name, port, **extra):
    path = f"{RUN}/{name}.json"
    c = {"walletd_url": f"http://127.0.0.1:{port}/json_rpc", "data_dir": f"{RUN}/{name}-data"}
    c.update(extra)
    with open(path, "w") as f:
        json.dump(c, f, indent=1)
    os.chmod(path, 0o600)
    return path


def requests_402(url, payload=None):
    """The 402 offer of a resource; with a payment payload, (HTTP status, body) of the paid request."""
    import base64, urllib.error
    h = {"PAYMENT-SIGNATURE": base64.b64encode(json.dumps(payload).encode()).decode()} if payload else {}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=60) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        with e:
            return (e.code, e.read()) if payload else json.loads(e.read())


def port_busy(port):
    import socket
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) == 0


def main():
    busy = [p for p in (NODE, P2P, PA, PB, PC, X402, NOTARY) if port_busy(p)]
    if busy:                                          # never talk to someone else's node or wallet by accident
        print(f"ports already in use: {busy}; set BCNPAY_TEST_PORT_BASE to another base (now {BASE})")
        sys.exit(2)
    # the folder is wiped with sudo: only ever wipe one this test made (it leaves a marker file there), an empty
    # one, or the default ./run next to this file. A wrong BCNPAY_TEST_DIR must not cost anybody their files
    mark = os.path.join(RUN, ".bcnpay-testnet-run")
    if os.path.lexists(RUN):
        ours = os.path.isdir(RUN) and not os.path.islink(RUN) and (
            RUN == os.path.join(HERE, "run") or os.path.exists(mark) or not os.listdir(RUN))
        if not ours:
            print(f"{RUN} exists and was not made by this test; remove it yourself or choose another BCNPAY_TEST_DIR")
            sys.exit(2)
        sh(["sudo", "-n", "rm", "-rf", RUN])
    os.makedirs(RUN)
    open(mark, "w").close()
    for d in ("node", "wda", "wdb", "wdc"):
        os.makedirs(f"{RUN}/{d}")
    dk("bcnpay-node", ["bytecoind", "--net=test", "--data-folder=/run/t/node",
                       f"--bytecoind-bind-address=127.0.0.1:{NODE}", f"--p2p-bind-address=127.0.0.1:{P2P}"])
    wait(NODE)
    if sh(["sudo", "-n", "docker", "inspect", "-f", "{{.State.Running}}", "bcnpay-node"]).strip() != "true":
        print("our test node is not running; refusing to continue on another node"); sys.exit(2)
    if rpc(NODE, "get_status")["result"]["top_block_height"] > 1:
        print("the node on our port already has a chain: it is not our fresh test node"); sys.exit(2)
    for n in "abc":
        make_wallet(n)
    A, B, C = start_walletd("a", PA), start_walletd("b", PB), start_walletd("c", PC)
    print("agent A", A[:16], "service B", B[:16], "stranger C", C[:16])
    mine(A, 150)
    print("A balance", rpc(PA, "get_balance")["result"])

    cfg_a = config("agent", PA, allow_send=True, allowlist={B: "service B"}, max_per_payment_bcn="10",
                   max_per_day_bcn="12", approve_above_bcn="5", max_fee_bcn="1", anonymity=3)
    cfg_b = config("service", PB, confirmations=2)
    a, b = Mcp(cfg_a), Mcp(cfg_b)
    try:
        print("\n[1] status and balance through MCP")
        st, err = a.tool("bcn_status")
        print("   ", json.dumps(st)[:300])
        check(not err and st["sending_enabled"] and st["synced"], "agent wallet synced, sending on")
        bal, _ = a.tool("bcn_balance")
        check(float(bal["spendable_bcn"]) > 20, f"agent has coins ({bal['spendable_bcn']} BCN)")

        print("\n[2] B invoices 2 BCN, A pays it")
        inv, err = b.tool("bcn_create_invoice", amount="2", memo="10 GPU-minutes")
        check(not err and inv["status"] == "unpaid", "invoice created")
        pay, err = a.tool("bcn_pay", address=inv["pay_with"]["address"], amount=inv["pay_with"]["amount_bcn"],
                          payment_id=inv["pay_with"]["payment_id"], reason="10 GPU-minutes", request_key="inv1")
        print("   ", pay)
        check(not err and pay["status"] == "sent" and len(pay.get("tx_hash", "")) == 64, "payment sent at once")
        fee = float(pay.get("fee_bcn", "0"))
        top = node_h()
        raw = rpc(PB, "get_transfers", {"address": B, "from_height": top - 2, "to_height": top + 2, "forward": True})
        print("    walletd before mining: keys", sorted(raw.get("result", {}).keys()),
              "blocks", [(blk.get("header", {}).get("height"), len(blk.get("transactions", [])))
                         for blk in raw.get("result", {}).get("blocks", [])])
        before, _ = b.tool("bcn_check_invoice", id=inv["id"])
        print("    invoice before mining:", before["status"], before.get("transactions"))
        again, _ = a.tool("bcn_pay", address=B, amount="2", payment_id=inv["payment_id"], reason="retry",
                          request_key="inv1")
        check(again["id"] == pay["id"] and "nothing new" in again.get("note", ""), "retry with same key pays nothing")
        mine(C, 1)
        r1, _ = b.tool("bcn_check_invoice", id=inv["id"])
        print("    after 1 block:", r1["status"], r1.get("transactions"))
        check(r1["status"] == "seen", "1 confirmation: seen, not paid")
        mine(C, 1)
        r2, _ = b.tool("bcn_check_invoice", id=inv["id"])
        check(r2["status"] == "paid" and r2["received_bcn"] == "2", "2 confirmations: paid 2 BCN")

        print("\n[3] receipt: A proves the payment, B verifies it")
        pr, err = a.tool("bcn_send_proof", tx_hash=pay["tx_hash"], address=B, message="order inv1")
        check(not err and pr.get("sendproof"), "sendproof created")
        ck, err = b.tool("bcn_check_proof", sendproof=pr["sendproof"])
        print("   ", ck)
        check(not err and ck.get("amount_bcn") == "2" and ck.get("ours") and ck.get("transaction_hash") == pay["tx_hash"],
              "B verifies: 2 BCN to B in that transaction")
        bad, err = b.tool("bcn_check_proof", sendproof=pr["sendproof"][:-6] + "AAAAAA")
        check(err, "tampered proof refused")

        print("\n[4] 7 BCN waits for the owner, CLI approves")
        big, err = a.tool("bcn_pay", address=B, amount="7", reason="dataset")
        check(not err and big["status"] == "pending", "above 5 BCN: pending")
        code, out, _ = cli(cfg_a, "pending")
        check(code == 0 and big["id"] in out, "owner sees it in `pending`")
        code, out, errt = cli(cfg_a, "approve", big["id"])
        print("   ", out.strip()[:200], errt.strip()[:200])
        check(code == 0 and json.loads(out)["status"] == "sent", "owner approved: sent")
        st2, _ = a.tool("bcn_payment_status", id=big["id"])
        check(st2["status"] == "sent", "agent sees it sent")

        print("\n[5] limits")
        over, err = a.tool("bcn_pay", address=B, amount="11", reason="too much")
        check(err and "per payment" in over["error"], "11 BCN refused: per-payment limit")
        day, err = a.tool("bcn_pay", address=B, amount="4", reason="day")
        check(err and "daily limit" in day["error"], f"4 BCN refused: daily limit ({day.get('error', '')[:80]})")
        new, err = a.tool("bcn_pay", address=C, amount="1", reason="new recipient")
        check(not err and new["status"] == "pending" and "new recipient" in new["why"], "new recipient: pending")
        code, out, _ = cli(cfg_a, "reject", new["id"], "unknown party")
        check(code == 0 and json.loads(out)["status"] == "rejected", "owner rejected")
        names = [t["name"] for t in a.req("tools/list", {})["result"]["tools"]]
        check(not any("approve" in n or "reject" in n for n in names), "no approve/reject tool exposed to the agent")

        mine(C, 3)
        bb = rpc(PB, "get_balance")["result"]
        print("    B balance", bb)
        check(int(bb.get("spendable", 0)) + int(bb.get("locked_or_unconfirmed", 0)) == 9 * 10 ** 8, "B got 2 + 7 BCN")
        sta, _ = a.tool("bcn_status")
        print("    A spent in 24 h:", sta["spent_last_24h_bcn"], "fee of first payment:", fee)
        check(float(sta["spent_last_24h_bcn"]) >= 9, "A's day total counts both payments and fees")
        code, out, _ = cli(cfg_a, "log")
        print("    audit:", [json.loads(x)["event"] for x in out.splitlines()])

        print("\n[6] x402: B sells quotes with bcn402, agent buys 3 units in one transaction via bcn_fetch")
        sys.path.insert(0, HERE)
        import bcn402, secrets as _s
        from http.server import ThreadingHTTPServer
        import threading
        wall = bcn402.Paywall({"public_url": f"http://127.0.0.1:{X402}", "network": "bytecoin:testnet", "pay_to": B,
                               "secret": _s.token_hex(32), "nodes": [f"http://127.0.0.1:{NODE}/json_rpc"],
                               "data_dir": f"{RUN}/bcn402-data", "routes": {
                                   "/quote": {"price_bcn": "0.5", "demo": "quote", "max_units": 5},
                                   "/stats": {"price_bcn": "0.2", "demo": "stats"}}})
        srv = ThreadingHTTPServer(("127.0.0.1", X402), bcn402.make_handler(wall))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        cfg_x = config("agent-x402", PA, allow_send=True, allowlist={B: "service B"}, max_per_payment_bcn="10",
                       max_per_day_bcn="20", approve_above_bcn="5", max_fee_bcn="1", anonymity=3,
                       x402_allow_http=[f"127.0.0.1:{X402}", f"127.0.0.1:{NOTARY}"],
                       x402_allow_private=[f"127.0.0.1:{X402}", f"127.0.0.1:{NOTARY}"],
                       x402_trusted_hosts=[f"127.0.0.1:{X402}"],
                       notary_url=f"http://127.0.0.1:{NOTARY}", node_url=f"http://127.0.0.1:{NODE}/json_rpc")
        x = Mcp(cfg_x)
        try:
            f1, err = x.tool("bcn_fetch", url=f"http://127.0.0.1:{X402}/quote", max_price_bcn="2", units=3)
            print("   ", f1)
            check(not err and f1.get("status") == "waiting_for_confirmation", "paid; server waits for a block")
            mine(C, 1)
            f2, err = x.tool("bcn_fetch", url=f"http://127.0.0.1:{X402}/quote", max_price_bcn="2", payment=f1["payment"])
            print("   ", {k: f2.get(k) for k in ("http_status", "units_left", "body")})
            check(not err and f2.get("http_status") == 200 and f2.get("units_left") == 2, "real node verified the proof: 200, 2 units left")
            f3, err = x.tool("bcn_fetch", url=f"http://127.0.0.1:{X402}/quote", max_price_bcn="2")
            check(not err and f3.get("units_left") == 1 and f3.get("tx_hash") == f1["tx_hash"], "next call uses the credit, no new payment")
            cr = wall.credits()
            check(len(cr) == 1 and cr[0]["units"] == 3 and cr[0]["amount"] == 150000000, "server recorded 1.5 BCN = 3 units")
            h1 = requests_402(f"http://127.0.0.1:{X402}/quote")
            nonce, lock_to = h1["accepts"][0]["extra"]["nonce"], node_h() + 100000
            lt = rpc(PA, "create_transaction", {"transaction": {"transfers": [{"address": B, "amount": 50000000}],
                     "payment_id": nonce, "anonymity": 3, "unlock_block_or_timestamp": lock_to},
                     "any_spend_address": True, "change_address": A, "confirmed_height_or_depth": -1})
            if "result" not in lt:
                check(False, f"time-locked payment could not be built: {lt}")
            else:
                rpc(PA, "send_transaction", {"binary_transaction": lt["result"]["binary_transaction"]})
                ltx = lt["result"]["transaction"]["hash"]
                mine(C, 1)
                pr = rpc(PA, "create_sendproof", {"transaction_hash": ltx, "address": B, "message": nonce})["result"]
                ok = rpc(NODE, "check_sendproof", {"sendproof": pr["sendproof"]})
                check(ok.get("result", {}).get("amount") == 50000000, "a node calls the proof of a time-locked payment valid")
                st, _ = requests_402(f"http://127.0.0.1:{X402}/quote", {"x402Version": 2, "resource": h1["resource"],
                                     "accepted": h1["accepts"][0], "payload": {"transaction": ltx,
                                                                                "sendproof": pr["sendproof"]}})
                check(st == 402 and len(wall.credits()) == 1, "bcn402 refuses time-locked coins")
                ck, err = b.tool("bcn_check_proof", sendproof=pr["sendproof"])
                print("   ", ck)
                check(not err and ck.get("time_lock") == lock_to and "time-locked" in ck.get("warning", ""),
                      "bcn_check_proof warns about the lock")
            f4, err = x.tool("bcn_fetch", url=f"http://127.0.0.1:{X402}/stats", max_price_bcn="0.1")
            check(err and "above your max_price_bcn" in f4.get("error", ""), "price above the agent's cap: not paid")
            f5, err = x.tool("bcn_fetch", url=f"http://127.0.0.1:{PA}/json_rpc", max_price_bcn="1", method="POST",
                             body='{"jsonrpc":"2.0","id":1,"method":"get_addresses"}')
            check(err and "only https" in f5.get("error", ""), "agent cannot reach its own walletd through bcn_fetch")

            print("\n[7] notary: a Merkle root as the Payment ID of a self-transfer, no fork; agent timestamps a "
                  "salted forecast")
            import bcnnotary
            mine(C, 12)                                   # mature C's mining rewards: C's wallet pays the anchors
            notary = bcnnotary.Notary({"data_dir": f"{RUN}/notary-data", "walletd_url": f"http://127.0.0.1:{PC}/json_rpc",
                                       "node_url": f"http://127.0.0.1:{NODE}/json_rpc", "miner_fee_bcn": "0.5",
                                       "anonymity": 3})
            nsrv = ThreadingHTTPServer(("127.0.0.1", NOTARY), bcnnotary.make_handler(notary))
            threading.Thread(target=nsrv.serve_forever, daemon=True).start()
            try:
                text = "Forecast by agent X: testnet height passes 200 within the hour. p=0.8"
                n1, err = x.tool("bcn_notarize", text=text, label="forecast")
                check(not err and n1.get("status") == "submitted" and n1.get("salt"),
                      "agent submitted a salted hash; the text stayed local")
                for i in range(3):
                    x.tool("bcn_notarize", hash=f"{i:064x}")  # more leaves in the same batch
                bid = notary.anchor_once()
                bt = notary.q("SELECT fee, tx, size, status, why FROM batches WHERE id = ?", (bid,))[0]
                print("    batch:", bt)
                check(bt["status"] == "sent" and 50000000 <= bt["fee"] <= 60000000,
                      f"one anchor for {bt['size']} hashes, miner fee {bt['fee'] / 1e8} BCN (target 0.5, up to +20%)")
                mine(C, 1)
                r, err = x.tool("bcn_receipt", hash=n1["hash"])
                print("    receipt check:", r.get("check"))
                check(not err and r.get("status") == "verified", "receipt verified on the node: root = Payment ID of a mined tx")
                raw = rpc(NODE, "get_raw_transaction", {"hash": bt["tx"]})["result"]["transaction"]
                check(raw["payment_id"] == r["receipt"]["root"], "the chain carries the Merkle root as Payment ID")
                v, err = x.tool("bcn_verify_receipt", receipt=json.dumps(r["receipt"]), text=text, salt=n1["salt"])
                check(v.get("valid") and v.get("text_matches"), "reveal: text + salt prove the forecast and its time")
                v2, err = x.tool("bcn_verify_receipt", receipt=json.dumps(r["receipt"]), text=text.replace("0.8", "0.9"),
                                 salt=n1["salt"])
                check(not v2.get("valid"), "a changed forecast does not match")
                code, out, e1 = cli(cfg_x, "anchor")
                check(code == 0 and json.loads(out)["policy"]["status"] == "submitted", "owner: policy and log head submitted")
                notary.anchor_once(); mine(C, 1)
                code, out, e1 = cli(cfg_x, "anchor")
                code, out, e1 = cli(cfg_x, "status")
                st = json.loads(out)
                print("    policy:", st.get("policy_hash"), st.get("policy_anchored"))
                check(code == 0 and (st.get("policy_anchored") or {}).get("status") == "verified",
                      "policy hash anchored and verified")
                code, out, e1 = cli(cfg_x, "verify-log")
                check(code == 0 and json.loads(out)["intact"], f"audit log chain intact ({json.loads(out)['records']} records)")
            finally:
                nsrv.shutdown(); nsrv.server_close(); notary.db.close()

            print("\n[8] agent mail over Copper (needs walletd 3.5.1-p3): offer from A, accept from B")
            ft = rpc(PA, "create_transaction", {"transaction": {"transfers": [{"address": B, "amount": 600 * 10 ** 8}],
                                                                "anonymity": 3},
                                                "spend_addresses": [A], "change_address": A, "confirmed_height_or_depth": -6})
            rpc(PA, "send_transaction", {"binary_transaction": ft["result"]["binary_transaction"]})
            mine(C, 11)                                       # B needs unlocked coins to pay its message fee
            cfg_m = config("agent-mail", PA, allow_send=True, allowlist={B: "service B"}, max_per_day_bcn="1000",
                           approve_above_bcn="50", anonymity=3)
            cfg_bm = config("service-mail", PB, allow_send=True, allowlist={A: "agent A"}, max_per_day_bcn="1000",
                            approve_above_bcn="50", anonymity=3)
            m, bm = Mcp(cfg_m), Mcp(cfg_bm)
            try:
                s1, err = m.tool("bcn_send_message", address=B, text="Offer: 10 GPU-minutes for 5 BCN, valid 1 h",
                                 kind="offer", reason="ask B for compute")
                print("   ", {k: s1.get(k) for k in ("status", "fee_bcn", "amount_bcn", "message_bytes", "why", "error")})
                fee_rule = float(s1.get("fee_bcn") or 0) >= 1
                check(not err and s1.get("status") == "sent", "message sent")
                if fee_rule:
                    check(100 <= float(s1["fee_bcn"]) <= 100.01,
                          f"the p3 wallet rule took {s1['fee_bcn']} BCN (100 minimum + bytes) for the miner")
                else:
                    print(f"    this walletd has no 100 BCN message rule (fee {s1.get('fee_bcn')}): fee checks skipped")
                s2, err = m.tool("bcn_send_message", address=C, text="hello stranger, my key is 1234", reason="test")
                code, out, _ = cli(cfg_m, "pending")
                check(s2.get("status") == "pending" and "my key is 1234" in out,
                      "message to a new recipient waits; the owner reads its text")
                mine(C, 1)
                inb, err = bm.tool("bcn_inbox")
                got = [i for i in inb.get("messages", []) if i.get("tx_hash") == s1.get("tx_hash")]
                print("    B inbox:", got[:1])
                check(got and got[0].get("kind") == "offer" and "GPU-minutes" in got[0].get("untrusted_text", "")
                      and got[0].get("reply_to_claimed") == A, "B decrypted the offer and sees where to reply")
                s3, err = bm.tool("bcn_send_message", address=got[0]["reply_to_claimed"] if got else A,
                                  text="Accept. Pay invoice inv-17.", kind="accept",
                                  in_reply_to=s1.get("tx_hash", ""), reason="answer A")
                check(not err and s3.get("status") == "sent", "B answered through its own bcn-pay")
                mine(C, 1)
                ina, err = m.tool("bcn_inbox")
                ans = [i for i in ina.get("messages", []) if i.get("in_reply_to") == s1.get("tx_hash")]
                check(ans and ans[0].get("kind") == "accept", "A received the answer linked to its offer")
                st, _ = m.tool("bcn_status")
                check(float(st["spent_last_24h_bcn"]) >= (100 if fee_rule else float(s1.get("fee_bcn") or 0)),
                      f"A's daily total counts the message fee ({st['spent_last_24h_bcn']} BCN)")
            finally:
                m.close(); bm.close()
        finally:
            x.close(); srv.shutdown(); srv.server_close()
    finally:
        a.close(); b.close()
    print("\nALL OK" if not FAILS else f"\n{len(FAILS)} FAILED: {FAILS}")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    rc = 1
    try:
        rc = main()
    finally:
        for n in ("bcnpay-wa", "bcnpay-wb", "bcnpay-wc", "bcnpay-node"):
            subprocess.run(["sudo", "-n", "docker", "kill", n], capture_output=True)
    sys.exit(rc)
