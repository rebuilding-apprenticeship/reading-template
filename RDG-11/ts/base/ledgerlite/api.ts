// The JSON API: routes, request validation, and errors as status codes. No business rules here.
import { LedgerError, ValidationError } from "./errors.ts";
import { parseAmount } from "./money.ts";
import type { Ledger } from "./service.ts";

export interface Response {
  status: number;
  body: any;
}
type Body = Record<string, unknown>;
type Headers = Record<string, string>;
interface Request { body: Body; headers: Headers; params: Record<string, string> }
type Handler = (args: string[], req: Request) => Response;

export class Api {
  readonly ledger: Ledger;
  private readonly routes: Array<[string, RegExp, Handler]>;

  constructor(ledger: Ledger) {
    this.ledger = ledger;
    this.routes = [
      ["POST", /^\/accounts$/, (_, r) => this.openAccount(r)],
      ["GET", /^\/accounts\/(\d+)$/, ([id]) => ({ status: 200, body: this.ledger.getAccount(Number(id)) })],
      ["POST", /^\/accounts\/(\d+)\/close$/, ([id]) => ({ status: 200, body: this.ledger.closeAccount(Number(id)) })],
      ["POST", /^\/accounts\/(\d+)\/deposits$/, ([id], r) => this.deposit(Number(id), r)],
      ["GET", /^\/accounts\/(\d+)\/statement$/, ([id], r) => this.statement(Number(id), r)],
      ["POST", /^\/transfers$/, (_, r) => this.createTransfer(r)],
      ["GET", /^\/transfers\/(\d+)$/, ([id]) => ({ status: 200, body: this.ledger.getTransfer(Number(id)) })],
    ];
  }

  handle(method: string, path: string, body: Body | null = null, headers: Headers = {}): Response {
    const [route, query = ""] = path.split("?", 2);
    const params = Object.fromEntries(query.split("&").filter((p) => p.includes("=")).map((p) => p.split("=", 2)));
    for (const [verb, pattern, handler] of this.routes) {
      const m = pattern.exec(route);
      if (m && verb === method) {
        try {
          return handler(m.slice(1), { body: body ?? {}, headers, params });
        } catch (e) {
          if (e instanceof LedgerError) return { status: e.status, body: { error: e.message } };
          throw e;
        }
      }
    }
    return { status: 404, body: { error: `no route for ${method} ${route}` } };
  }

  private openAccount({ body }: Request): Response {
    if (typeof body.name !== "string") throw new ValidationError("name is required");
    return { status: 201, body: this.ledger.openAccount(body.name, Boolean(body.allow_overdraft ?? false)) };
  }

  private deposit(accountId: number, { body, headers }: Request): Response {
    const [transfer, created] = this.ledger.deposit(accountId, parseAmount(body.amount), key(headers));
    return { status: created ? 201 : 200, body: transfer };
  }

  private createTransfer({ body, headers }: Request): Response {
    const { from, to } = body;
    if (!Number.isInteger(from) || !Number.isInteger(to)) throw new ValidationError("from and to must be account ids");
    const [transfer, created] = this.ledger.transfer(from as number, to as number, parseAmount(body.amount), key(headers),
      String(body.memo ?? ""));
    return { status: created ? 201 : 200, body: transfer };
  }

  private statement(accountId: number, { params }: Request): Response {
    const raw = params.limit ?? "50";
    const limit = /^\d+$/.test(raw) ? Math.min(Math.max(Number(raw), 1), 200) : 50;
    return { status: 200, body: { entries: this.ledger.statement(accountId, limit) } };
  }
}

function key(headers: Headers): string | null {
  const found = Object.entries(headers).find(([k]) => k.toLowerCase() === "idempotency-key");
  if (!found) return null;
  if (found[1].length < 1 || found[1].length > 128) throw new ValidationError("Idempotency-Key must be 1 to 128 characters");
  return found[1];
}
