import { ServiceBusClient } from "@azure/service-bus";
import { createServer } from "./http.mjs";

const connectionString = process.env.SERVICEBUS_CONNECTION_STRING;
const queueName = process.env.SERVICEBUS_QUEUE;
const apiKey = process.env.DEMO_API_KEY;
if (!connectionString || !queueName || !apiKey) {
  throw new Error("SERVICEBUS_CONNECTION_STRING, SERVICEBUS_QUEUE and DEMO_API_KEY are required");
}

const client = new ServiceBusClient(connectionString);
const sender = client.createSender(queueName);
const server = createServer({
  apiKey,
  sendOrder: async (order) => {
    await sender.sendMessages({
      body: order,
      contentType: "application/json",
      messageId: order.orderId,
    });
  },
});

server.listen(Number(process.env.PORT || 8080), "0.0.0.0");
async function shutdown() {
  server.close();
  await sender.close();
  await client.close();
}
process.on("SIGTERM", shutdown);
process.on("SIGINT", shutdown);
