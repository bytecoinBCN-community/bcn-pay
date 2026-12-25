// The official seller, @x402/express, takes BCN.
//   node shop.mjs PORT VIEW_WALLET_PORT NODE_PORT PAY_TO
import express from "express";
import { paymentMiddleware, x402ResourceServer } from "@x402/express";
import { x402Facilitator } from "@x402/core/facilitator";
import { BcnFacilitator, BcnServer, NET } from "./bcn.mjs";

const [port, view, node, payTo] = process.argv.slice(2);
const facilitator = new x402Facilitator().register(NET, new BcnFacilitator(Number(view), Number(node), 2));
const local = { verify: (p, r) => facilitator.verify(p, r), settle: (p, r) => facilitator.settle(p, r),
                getSupported: async () => facilitator.getSupported() };
const server = new x402ResourceServer(local).register(NET, new BcnServer());
const accepts = { scheme: "exact", network: NET, payTo, price: { amount: "30000000", asset: "BCN" }, maxTimeoutSeconds: 7200 };
const app = express();
app.use(express.raw({ type: () => true }));                 // the body as bytes: the payment is bound to its hash
app.use((q, r, next) => { r.on("finish", () => console.log(q.method, q.originalUrl, r.statusCode,
  q.headers["payment-signature"] ? "with payment" : "")); next(); });
app.use(paymentMiddleware({ "GET /weather": { accepts, description: "Weather" }, "POST /echo": { accepts, description: "Echo" } }, server));
app.get("/weather", (q, r) => r.json({ weather: "snow", city: q.query.city ?? "" }));
app.post("/echo", (q, r) => r.json({ echo: q.body.toString() }));
app.listen(Number(port), "127.0.0.1", () => console.log("ready"));
