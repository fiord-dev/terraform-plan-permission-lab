import http from "node:http";
import { timingSafeEqual } from "node:crypto";

function sameKey(actual, expected) {
  const a = Buffer.from(actual || "");
  const b = Buffer.from(expected || "");
  return a.length === b.length && timingSafeEqual(a, b);
}

function reply(response, status, body) {
  response.writeHead(status, { "content-type": "application/json; charset=utf-8" });
  response.end(JSON.stringify(body));
}

export function createServer({ apiKey, sendOrder }) {
  if (!apiKey || typeof sendOrder !== "function") {
    throw new Error("apiKey and sendOrder are required");
  }
  return http.createServer(async (request, response) => {
    if (request.method === "GET" && request.url === "/health") {
      reply(response, 200, { status: "ok" });
      return;
    }
    if (request.method !== "POST" || request.url !== "/orders") {
      reply(response, 404, { error: "not found" });
      return;
    }
    if (!sameKey(request.headers["x-demo-key"], apiKey)) {
      reply(response, 401, { error: "unauthorized" });
      return;
    }

    let bytes = 0;
    const chunks = [];
    for await (const chunk of request) {
      bytes += chunk.length;
      if (bytes > 16_384) {
        reply(response, 413, { error: "request too large" });
        return;
      }
      chunks.push(chunk);
    }
    let body;
    try {
      body = JSON.parse(Buffer.concat(chunks).toString("utf8"));
    } catch {
      reply(response, 400, { error: "invalid JSON" });
      return;
    }
    if (typeof body?.orderId !== "string" || !/^[A-Za-z0-9_-]{1,64}$/.test(body.orderId)) {
      reply(response, 400, { error: "orderId must be 1-64 letters, digits, _ or -" });
      return;
    }
    try {
      await sendOrder({ orderId: body.orderId, acceptedAt: new Date().toISOString() });
      reply(response, 202, { accepted: true, orderId: body.orderId });
    } catch (error) {
      console.error("Service Bus send failed:", error?.message || "unknown error");
      reply(response, 503, { error: "queue unavailable" });
    }
  });
}
