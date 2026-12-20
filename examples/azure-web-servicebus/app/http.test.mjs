import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { createServer } from "./http.mjs";

const sent = [];
const server = createServer({ apiKey: "demo-test-key", sendOrder: async (order) => sent.push(order) });
let base;
before(async () => {
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  base = `http://127.0.0.1:${server.address().port}`;
});
after(() => server.close());

test("health endpoint is available", async () => {
  const response = await fetch(`${base}/health`);
  assert.equal(response.status, 200);
});

test("valid order is sent to the queue adapter", async () => {
  const response = await fetch(`${base}/orders`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-demo-key": "demo-test-key" },
    body: JSON.stringify({ orderId: "order-123" }),
  });
  assert.equal(response.status, 202);
  assert.equal(sent.at(-1).orderId, "order-123");
});

test("unauthorized request cannot send", async () => {
  const beforeCount = sent.length;
  const response = await fetch(`${base}/orders`, {
    method: "POST",
    body: JSON.stringify({ orderId: "order-456" }),
  });
  assert.equal(response.status, 401);
  assert.equal(sent.length, beforeCount);
});
