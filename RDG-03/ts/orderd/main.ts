/**
 * Production entry point: node --experimental-strip-types orderd/main.ts
 *
 * Wires the real adapters (Postgres, the payment gateway, the catalog service,
 * statsd) and an HTTP server in front of Api.handle. Those adapters live in the
 * platform repository and are not part of this excerpt; devkit/ wires fakes instead.
 */
import { hostname } from "node:os";
import { App } from "./app.ts";
import { RealClock } from "./clock.ts";

// @ts-expect-error: not part of this excerpt
const { catalogService, gateway, httpServer, postgres, statsd } = await import("platform-adapters");

const app = new App(process.env, {
  host: hostname(),
  version: process.env.ORDERD_VERSION ?? "dev",
  clock: new RealClock(),
  sink: (line) => console.log(line),
  db: postgres.connect(),
  gateway: gateway.client(),
  catalogUpstream: catalogService.client(),
  metrics: statsd,
});

try {
  await app.start();
} catch {
  process.exit(1);
}
const server = await httpServer.serve(app.api.handle.bind(app.api));
process.on("SIGTERM", async () => {
  await server.close();
  await app.shutdown();
  process.exit(0);
});
