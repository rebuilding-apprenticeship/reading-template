// Issue endpoints.
import type { Context } from "../app.ts";
import { HttpError, response, type Request } from "../web/http.ts";
import { route } from "../web/routing.ts";
import { requiresRole } from "./decorators.ts";

const DEFAULT_PAGE = 25;
const MAX_PAGE = 100;

function integer(value: string): number {
  if (!/^-?\d+$/.test(value.trim())) throw new HttpError(400, "limit and cursor must be integers");
  return Number(value);
}

async function listIssues(req: Request, ctx: Context) {
  const limit = Math.min(Math.max(integer(req.query.limit ?? String(DEFAULT_PAGE)), 1), MAX_PAGE);
  const after = "cursor" in req.query ? integer(req.query.cursor) : null;
  const [items, nextCursor] = ctx.issues.list(req.project!, req.query.status ?? "open", after, limit);
  return response(200, { items, next_cursor: nextCursor });
}

async function updateIssue(req: Request, ctx: Context) {
  const body = req.json ?? {};
  if (Object.keys(body).some((k) => k !== "status")) throw new HttpError(422, "only status can be changed here");
  return response(200, ctx.issues.setStatus(req.project!, Number(req.params.number), req.user!, body.status));
}

route("GET", "/projects/{key}/issues", requiresRole("viewer", listIssues));
route("PATCH", "/projects/{key}/issues/{number:int}", requiresRole("member", updateIssue));
