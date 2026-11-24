// The HTTP adapter: turns node:http requests into Request objects, and Responses back.
import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import type { App } from "../app.ts";
import { inTask } from "../logs.ts";
import { Request } from "./http.ts";

async function readBody(incoming: IncomingMessage): Promise<Buffer> {
  const chunks: Buffer[] = [];
  for await (const chunk of incoming) chunks.push(chunk as Buffer);
  return Buffer.concat(chunks);
}

async function handle(app: App, incoming: IncomingMessage, out: ServerResponse): Promise<void> {
  const url = new URL(incoming.url ?? "/", "http://localhost");
  const headers: Record<string, string> = {};
  for (const [name, value] of Object.entries(incoming.headers)) {
    if (value !== undefined) headers[name.toLowerCase()] = Array.isArray(value) ? value.join(", ") : value;
  }
  const req = new Request(incoming.method ?? "GET", url.pathname, Object.fromEntries(url.searchParams), headers, await readBody(incoming));
  const resp = await app.handle(req);
  const payload = resp.body === null || resp.body === undefined ? "" : JSON.stringify(resp.body);
  // The client has its response once 'finish' fires. Anything registered with req.afterResponse
  // runs then, still inside this request's task.
  out.on("finish", () => {
    app.log.trace("http", `"${req.method} ${incoming.url}" ${resp.status}`);
    for (const fn of req.afterHooks) {
      try {
        fn();
      } catch (err) {
        app.log.error("after-response hook failed", err, { req: req.id });
      }
    }
  });
  out.writeHead(resp.status, {
    "Content-Type": "application/json",
    "Content-Length": Buffer.byteLength(payload),
    ...resp.headers,
  });
  out.end(payload);
}

export function serve(app: App): Server {
  return createServer((incoming, out) => {
    inTask("request", () =>
      handle(app, incoming, out).catch((err) => {
        app.log.error("unhandled error in the HTTP adapter", err);
        if (!out.headersSent) out.writeHead(500).end();
      }),
    );
  });
}
