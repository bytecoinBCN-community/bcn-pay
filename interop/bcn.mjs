// BCN for the official x402 libraries (@x402/core 2.35): scheme "exact", method transaction-proof, mode commitment.
// Written from the x402 document and SCHEME_BCN_TRANSACTION_PROOF.md, sharing no code with bcn402.py or bcnpay.py.
// A test module for private test networks: it keeps used payments in memory only.
import { createHash, randomBytes } from "node:crypto";

export const NET = "bytecoin:testnet";
const ERR = "invalid_exact_transaction_proof_";
const sha = (...parts) => { const h = createHash("sha256"); parts.forEach(p => h.update(p)); return h.digest(); };

// RFC 8785 for objects, arrays and ASCII strings, which is all that these bindings hold
export function jcs(v) {
  if (Array.isArray(v)) return "[" + v.map(jcs).join(",") + "]";
  if (v && typeof v === "object")
    return "{" + Object.keys(v).sort().map(k => JSON.stringify(k) + ":" + jcs(v[k])).join(",") + "}";
  return JSON.stringify(v);
}

export function commitment(acc, secretHex) {
  const binding = { domain: "x402:exact:transaction-proof:commit:1", network: acc.network, asset: acc.asset,
                    amount: acc.amount, payTo: acc.payTo, requestHash: acc.extra.requestHash ?? "" };
  return sha(Buffer.from(jcs(binding)), Buffer.from(secretHex, "hex")).toString("hex");
}

export function requestHash(method, url, body, headers, header) {
  const list = headers.map(name => {
    const v = header(name);
    return { name, valueHash: sha(v === undefined ? Buffer.from([0]) : Buffer.concat([Buffer.from([1]), Buffer.from(v.trim())])).toString("hex") };
  });
  return sha(Buffer.from(jcs({ domain: "x402:exact:transaction-proof:http:1", method, url,
                               bodyHash: sha(body).toString("hex"), headers: list }))).toString("hex");
}

export async function rpc(port, method, params = {}) {
  const r = await fetch(`http://127.0.0.1:${port}/json_rpc`, { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }) });
  const j = await r.json();
  if (j.error) throw new Error(`${method}: ${j.error.message}`);
  return j.result;
}
const sleep = ms => new Promise(r => setTimeout(r, ms));

export class BcnBuyer {
  scheme = "exact";
  sent = [];
  constructor(wallet, node, from) { Object.assign(this, { wallet, node, from }); }

  // the official fetch wrapper presents a payment once, so wait here until the seller will accept it
  async createPaymentPayload(x402Version, acc) {
    const ex = acc.extra;
    if (ex.assetTransferMethod !== "transaction-proof" || ex.bindingMode !== "commitment" || ex.paymentFlow !== "upfront")
      throw new Error("not a BCN transaction-proof offer");
    const secret = randomBytes(32).toString("hex");
    const c = await rpc(this.wallet, "create_transaction", { transaction: { transfers: [{ address: acc.payTo,
      amount: Number(acc.amount) }], payment_id: commitment(acc, secret), anonymity: 3 }, any_spend_address: true,
      change_address: this.from, confirmed_height_or_depth: -1 });
    const s = await rpc(this.wallet, "send_transaction", { binary_transaction: c.binary_transaction });
    if (s.send_result !== "broadcast") throw new Error("not broadcast: " + s.send_result);
    const transactionId = c.transaction.hash, need = ex.minConfirmations ?? 1;
    this.sent.push(transactionId);
    for (let i = 0; i < 240; i++) {
      const t = (await rpc(this.node, "get_raw_transaction", { hash: transactionId }).catch(() => null))?.transaction;
      const top = (await rpc(this.node, "get_status")).top_block_height;
      if (t && /[1-9a-f]/.test(t.block_hash ?? "") && top - t.block_height + 1 >= need) break;
      await sleep(500);
    }
    return { x402Version, payload: { transactionId, secret } };
  }
}

export class BcnServer {
  scheme = "exact";
  defaultAssetTransferMethod = "transaction-proof";
  paymentFlows = { "transaction-proof": { supported: ["upfront"], default: "upfront" } };
  async parsePrice(price) {
    if (typeof price !== "object") throw new Error("give the price as {amount, asset}");
    return { amount: price.amount, asset: price.asset, extra: price.extra };
  }
  async enhancePaymentRequirements(req, kind) {
    return { ...req, extra: { ...req.extra, ...kind.extra, assetTransferMethod: "transaction-proof", bindingMode: "commitment",
      requestBindingProfile: "http:1", requestBindingParams: { headers: ["content-type"] } } };
  }
  async enrichPaymentRequiredResponse(ctx) {
    const a = ctx.transportContext.request.adapter;
    const body = Buffer.isBuffer(a.getBody()) ? a.getBody() : Buffer.alloc(0);
    return ctx.requirements.map(r => ({ ...r, extra: { ...r.extra,
      requestHash: requestHash(a.getMethod(), a.getUrl(), body, ["content-type"], n => a.getHeader(n)) } }));
  }
}

export class BcnFacilitator {
  scheme = "exact";
  caipFamily = "bytecoin:*";
  used = new Set();
  constructor(viewWallet, node, minConfirmations) { Object.assign(this, { viewWallet, node, minConfirmations }); }
  getExtra() { return { minConfirmations: this.minConfirmations }; }
  getSigners() { return []; }
  async verify() { return { isValid: true, payer: "" }; }

  async settle(p, req) {
    const { transactionId, secret } = p.payload ?? {};
    const fail = r => ({ success: false, errorReason: r, transaction: transactionId ?? "", network: req.network, payer: "" });
    if (!/^[0-9a-f]{64}$/.test(transactionId ?? "") || !/^[0-9a-f]{64}$/.test(secret ?? "")) return fail(ERR + "payload");
    let raw;
    try { raw = await rpc(this.node, "get_raw_transaction", { hash: transactionId }); } catch { return fail(ERR + "transaction_not_found"); }
    const t = raw.transaction;
    if (!/[1-9a-f]/.test(t.block_hash ?? "")) return fail(ERR + "transaction_not_found");
    const st = await rpc(this.node, "get_status");
    if (st.top_block_timestamp > t.timestamp + req.maxTimeoutSeconds + 60) return fail(ERR + "expired");
    if (t.payment_id?.toLowerCase() !== commitment(req, secret)) return fail(ERR + "commitment");
    if ((t.unlock_block_or_timestamp ?? 0) !== 0 || t.coinbase || raw.raw_transaction.version < 4) return fail(ERR + "transfer_mismatch");
    if (st.top_block_height - t.block_height + 1 < this.minConfirmations) return fail("settlement_pending");
    let mine = 0;
    const seen = await rpc(this.viewWallet, "get_transfers", { address: req.payTo, from_height: t.block_height - 1,
      to_height: t.block_height, forward: true });
    for (const b of seen.blocks ?? []) for (const x of b.transactions) if (x.hash === transactionId)
      for (const y of x.transfers) if (y.ours && y.address === req.payTo && y.amount > 0) mine += y.amount;
    if (!mine) return fail(ERR + "transfer_mismatch");
    if (mine < Number(req.amount)) return fail(ERR + "insufficient_amount");
    if (this.used.has(transactionId)) return fail("duplicate_settlement");
    this.used.add(transactionId);
    return { success: true, transaction: transactionId, network: req.network, payer: "" };
  }
}
