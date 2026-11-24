// The route table. Handler modules register their routes with route() when they are imported
// (app.ts imports api/index.ts, which imports every handler module).
import type { Context } from "../app.ts";
import { HttpError, type Request, type Response } from "./http.ts";

export type Handler = (req: Request, ctx: Context) => Promise<Response>;

export interface Route {
  method: string;
  pattern: string;
  regex: RegExp;
  names: string[];
  ints: Set<string>;
  handler: Handler;
}

export const ROUTES: Route[] = [];

/** Register handler for METHOD and a path pattern like /projects/{key}/issues/{number:int}. */
export function route(method: string, pattern: string, handler: Handler): void {
  ROUTES.push(compile(method, pattern, handler));
}

function compile(method: string, pattern: string, handler: Handler): Route {
  const names: string[] = [];
  const ints = new Set<string>();
  const source = pattern.split("/").map((part) => {
    const m = part.match(/^\{(\w+)(?::(int))?\}$/);
    if (!m) return part.replace(/[.*+?^$()|[\]\\]/g, "\\$&");
    names.push(m[1]);
    if (m[2] === "int") {
      ints.add(m[1]);
      return "(\\d+)";
    }
    return "([^/]+)";
  });
  return { method, pattern, regex: new RegExp(`^${source.join("/")}$`), names, ints, handler };
}

function match(r: Route, path: string): Record<string, string | number> | null {
  const m = r.regex.exec(path);
  if (!m) return null;
  return Object.fromEntries(r.names.map((name, i) => [name, r.ints.has(name) ? Number(m[i + 1]) : m[i + 1]]));
}

export class Router {
  private readonly routes: Route[];

  constructor(routes: Route[]) {
    this.routes = [...routes];
  }

  async dispatch(req: Request, ctx: Context): Promise<Response> {
    const allowed: string[] = [];
    for (const r of this.routes) {
      const params = match(r, req.path);
      if (params === null) continue;
      if (r.method !== req.method) {
        allowed.push(r.method);
        continue;
      }
      req.params = params;
      ctx.log.trace("router", `${r.method} ${r.pattern} -> ${r.handler.name}`);
      return r.handler(req, ctx);
    }
    if (allowed.length) throw new HttpError(405, `method not allowed (try ${allowed.sort().join(", ")})`);
    throw new HttpError(404, "no such route");
  }
}
