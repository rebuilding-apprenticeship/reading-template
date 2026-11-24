// Middleware. Each factory takes the next handler and returns a handler; app.ts chains them in the
// order given by settings.middleware, the first name being the outermost.
import { randomUUID } from "node:crypto";
import type { Context } from "../app.ts";
import type { User } from "../db/repos.ts";
import { ServiceError } from "../services/errors.ts";
import { HttpError, response, type Request, type Response } from "./http.ts";

export type Next = (req: Request) => Promise<Response>;
type Factory = (next: Next, ctx: Context) => Next;

// token -> user. Tokens are long-lived, so one database lookup per token per process is plenty.
const tokenCache = new Map<string, User>();

export const requestId: Factory = (next, ctx) => async (req) => {
  req.id = req.header("x-request-id") || randomUUID().replaceAll("-", "").slice(0, 12);
  ctx.log.trace("middleware", `requestId ${req.id}`);
  const resp = await next(req);
  resp.headers["X-Request-Id"] = req.id;
  return resp;
};

export const errors: Factory = (next, ctx) => async (req) => {
  ctx.log.trace("middleware", "errors");
  try {
    return await next(req);
  } catch (err) {
    if (err instanceof HttpError || err instanceof ServiceError) return response(err.status, { error: err.message });
    ctx.log.error("request failed", err, { req: req.id, method: req.method, path: req.path });
    return response(500, { error: "internal error" });
  }
};

export const auth: Factory = (next, ctx) => async (req) => {
  const [scheme, token] = (req.header("authorization") ?? "").split(" ", 2);
  if (scheme?.toLowerCase() !== "bearer" || !token) throw new HttpError(401, "missing bearer token");
  let user = tokenCache.get(token);
  if (user === undefined) {
    user = ctx.users.byToken(token) ?? undefined;
    if (user === undefined) throw new HttpError(401, "invalid token");
    tokenCache.set(token, user);
  }
  req.user = user;
  ctx.log.trace("middleware", `auth user=${user.login}`);
  return next(req);
};

export const jsonBody: Factory = (next, ctx) => async (req) => {
  if (["POST", "PUT", "PATCH"].includes(req.method)) {
    const ctype = (req.header("content-type") ?? "").split(";")[0].trim().toLowerCase();
    if (ctype === "application/json") {
      let parsed: unknown;
      try {
        parsed = JSON.parse(req.body.length ? req.body.toString("utf8") : "{}");
      } catch {
        throw new HttpError(400, "body is not valid JSON");
      }
      if (parsed === null || typeof parsed !== "object" || Array.isArray(parsed)) {
        throw new HttpError(400, "body must be a JSON object");
      }
      req.json = parsed as Record<string, unknown>;
    } else {
      req.json = {};
    }
    ctx.log.trace("middleware", `jsonBody keys=${JSON.stringify(Object.keys(req.json).sort())}`);
  }
  return next(req);
};

export const REGISTRY: Record<string, Factory> = { requestId, errors, auth, jsonBody };

/** Wrap endpoint in the named middleware. The first name ends up outermost. */
export function chain(names: string[], endpoint: Next, ctx: Context): Next {
  let handler = endpoint;
  for (const name of [...names].reverse()) {
    const factory = REGISTRY[name];
    if (!factory) throw new Error(`unknown middleware '${name}' in TRACKER_MIDDLEWARE`);
    handler = factory(handler, ctx);
  }
  return handler;
}
