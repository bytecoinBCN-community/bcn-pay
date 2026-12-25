// The official buyer, @x402/fetch, buys from a seller it was not written for. One JSON line per result.
//   node buyer.mjs WALLET_PORT NODE_PORT BUYER_ADDRESS METHOD URL [BODY]
import { wrapFetchWithPayment, x402Client, decodePaymentResponseHeader } from "@x402/fetch";
import { BcnBuyer, NET } from "./bcn.mjs";

const [wallet, node, from, method, url, body] = process.argv.slice(2);
const bcn = new BcnBuyer(Number(wallet), Number(node), from);
const client = x402Client.fromConfig({ schemes: [{ network: NET, client: bcn }],
  // the seller's first offer is prepaid units, which only bcn-pay knows
  policies: [(_v, offers) => offers.filter(o => o.extra?.assetTransferMethod === "transaction-proof")],
  spendControls: { maxAmountPerPayment: false, allowedAssets: [{ network: NET, asset: "BCN", maxAmountPerPayment: "100000000" }] } });
const headers = [];
const watched = async (input, init) => {
  const r = new Request(input, init);
  if (r.headers.has("PAYMENT-SIGNATURE")) headers.push(r.headers.get("PAYMENT-SIGNATURE"));
  return fetch(r);
};
const init = { method, ...(body === undefined ? {} : { body, headers: { "Content-Type": "application/json" } }) };
const show = async (step, r) => {
  const h = r.headers.get("PAYMENT-RESPONSE");
  console.log(JSON.stringify({ step, status: r.status, body: (await r.text()).slice(0, 200), sent: bcn.sent,
                               receipt: h ? decodePaymentResponseHeader(h) : null }));
};
try {
  await show("buy", await wrapFetchWithPayment(watched, client)(url, init));
  const again = (u, i) => fetch(u, { ...i, headers: { ...i.headers, "PAYMENT-SIGNATURE": headers[0] } });
  if (headers.length) {
    await show("another request", await again(url + (url.includes("?") ? "&" : "?") + "other=1", init));
    await show("same payment again", await again(url, init));
  }
} catch (e) {
  console.log(JSON.stringify({ step: "error", error: String(e), cause: String(e.cause ?? ""), sent: bcn.sent }));
  process.exitCode = 1;
}
