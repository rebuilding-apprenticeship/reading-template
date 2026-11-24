// Comment endpoints.
import type { Context } from "../app.ts";
import type { Comment } from "../db/repos.ts";
import { BadPageToken, decodePageToken } from "../pagination.ts";
import { HttpError, response, type Request } from "../web/http.ts";
import { route } from "../web/routing.ts";
import { idempotent, requiresRole } from "./decorators.ts";

const DEFAULT_PAGE_SIZE = 50;

async function createComment(req: Request, ctx: Context) {
  const number = Number(req.params.number);
  const comment = ctx.comments.add(req.project!, number, req.user!, req.role!, (req.json ?? {}).body);
  // 202: stored, but held for a maintainer to approve.
  const status = comment.state === "visible" ? 201 : 202;
  return response(status, commentJson(comment, req.project!.key, number, req.user!.login));
}

/**
 * One page of comments, oldest first by default.
 *
 * Query: limit (default 50), order (asc or desc), page_token (from the previous page's "next").
 */
async function listComments(req: Request, ctx: Context) {
  const number = Number(req.params.number);
  const limit = Number.parseInt(req.query.limit ?? String(DEFAULT_PAGE_SIZE), 10);
  let after: number | null = null;
  if ("page_token" in req.query) {
    try {
      after = decodePageToken(req.query.page_token);
    } catch (err) {
      if (err instanceof BadPageToken) throw new HttpError(400, "invalid page_token");
      throw err;
    }
  }
  const [comments, nextToken] = ctx.comments.listPage(req.project!, number, req.role!, after, limit, req.query.order ?? "asc");
  const ids = [...new Set(comments.map((c) => c.author_id))].sort((a, b) => a - b);
  const authors = new Map(ctx.users.byIds(ids).map((u) => [u.id, u.login]));
  return response(200, {
    items: comments.map((c) => commentJson(c, req.project!.key, number, authors.get(c.author_id)!)),
    next: nextToken,
  });
}

route("POST", "/projects/{key}/issues/{number:int}/comments", requiresRole("member", idempotent(createComment)));
route("GET", "/projects/{key}/issues/{number:int}/comments", requiresRole("viewer", listComments));

export function commentJson(comment: Comment, projectKey: string, number: number, authorLogin: string) {
  return {
    id: comment.id,
    issue: `${projectKey}-${number}`,
    author: authorLogin,
    body: comment.body,
    state: comment.state,
    created_at: comment.created_at,
  };
}
