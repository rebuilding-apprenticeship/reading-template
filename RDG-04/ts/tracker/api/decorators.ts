// Wrappers that handlers are composed with before they are registered with route().
import type { Handler } from "../web/routing.ts";
import { HttpError, response } from "../web/http.ts";

export const ROLE_RANK: Record<string, number> = { viewer: 1, member: 2, maintainer: 3 };

function named(wrapper: Handler, handler: Handler): Handler {
  Object.defineProperty(wrapper, "name", { value: handler.name });
  return wrapper;
}

/**
 * Load the project named by the {key} path parameter and the caller's role in it.
 *
 * Someone who isn't a member gets 404, not 403, so private project keys don't leak.
 * Sets req.project and req.role for the handler.
 */
export function requiresRole(minimum: string, handler: Handler): Handler {
  return named(async (req, ctx) => {
    const found = ctx.projects.membership(String(req.params.key), req.user!.id);
    if (found === null) throw new HttpError(404, "no such project");
    const [project, role] = found;
    if (ROLE_RANK[role] < ROLE_RANK[minimum]) throw new HttpError(403, `this needs the ${minimum} role; you are a ${role}`);
    req.project = project;
    req.role = role;
    ctx.log.trace("decorator", `requiresRole(${minimum}) ok: ${req.user!.login} is ${role} in ${project.key}`);
    return handler(req, ctx);
  }, handler);
}

/**
 * Make a POST safe to retry: a repeated Idempotency-Key (per user) gets the first response again.
 *
 * Without the header the handler just runs. Only responses below 500 are remembered.
 */
export function idempotent(handler: Handler): Handler {
  return named(async (req, ctx) => {
    const key = req.header("idempotency-key");
    if (!key) return handler(req, ctx);
    const stored = ctx.idempotency.get(req.user!.id, key);
    if (stored !== null) {
      const [status, body] = stored;
      ctx.log.trace("decorator", `idempotent: replaying key=${key}`);
      return response(status, body, { "Idempotent-Replay": "true" });
    }
    const resp = await handler(req, ctx);
    if (resp.status < 500) {
      // Saved once the response has gone out, so this write never delays the client.
      req.afterResponse(() => ctx.idempotency.save(req.user!.id, key, resp.status, resp.body, ctx.now()));
    }
    return resp;
  }, handler);
}
