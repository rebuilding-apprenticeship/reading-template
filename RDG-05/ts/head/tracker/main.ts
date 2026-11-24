// Production entry point: node --experimental-strip-types tracker/main.ts serve --port 8080 [--seed]
import { parseArgs } from "node:util";
import { App } from "./app.ts";
import { fromEnv } from "./config.ts";
import { seed } from "./db/seed.ts";
import { serve } from "./web/server.ts";

const { positionals, values } = parseArgs({
  allowPositionals: true,
  options: { host: { type: "string", default: "127.0.0.1" }, port: { type: "string", default: "8080" }, db: { type: "string" }, seed: { type: "boolean" } },
});
if (positionals[0] !== "serve") {
  console.error("usage: main.ts serve [--host H] [--port N] [--db PATH] [--seed]");
  process.exit(2);
}
const settings = fromEnv();
if (values.db) settings.dbPath = values.db;
const app = new App(settings);
app.migrate();
if (values.seed) seed(app.db);
app.start();
const server = serve(app);
server.listen(Number(values.port), values.host, () => app.log.info("listening", { host: values.host, port: values.port, db: settings.dbPath }));
process.on("SIGTERM", () => server.close(() => app.stop()));
