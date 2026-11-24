// HTTP handlers. The HTTP server itself (not part of this excerpt) calls Api.handle.
import type { Catalog } from "./catalog.ts";
import type { Clock } from "./clock.ts";
import type { Logger } from "./logs.ts";
import type { Spool } from "./spool.ts";
import type { Order, OrderStore } from "./store.ts";

const MAX_LINES = 50;

class BadRequest extends Error {}

interface Line {
  sku: string;
  qty: number;
}

type Body = Record<string, unknown>;
type Response = [number, Record<string, unknown>];

export class Api {
  accepting = true;
  private readonly catalog: Catalog;
  private readonly store: OrderStore;
  private readonly spool: Spool;
  private readonly clock: Clock;
  private readonly log: Logger;

  constructor(catalog: Catalog, store: OrderStore, spool: Spool, clock: Clock, log: Logger) {
    this.catalog = catalog;
    this.store = store;
    this.spool = spool;
    this.clock = clock;
    this.log = log;
  }

  async handle(method: string, path: string, body: Body | null, reqId: string): Promise<Response> {
    const route = `${method} ${path}`;
    if (!this.accepting) return [503, { error: "shutting down" }];
    try {
      if (method === "POST" && path === "/orders") return await this.createOrder(body ?? {}, reqId);
      if (method === "GET" && path.startsWith("/orders/")) return await this.getOrder(path.slice("/orders/".length));
      return [404, { error: "no such route" }];
    } catch (err) {
      if (err instanceof BadRequest) {
        this.log.info("bad request", { req: reqId, route, error: err.message });
        return [400, { error: err.message }];
      }
      this.log.exception("request failed", err, { req: reqId, route, status: 500 });
      return [500, { error: "internal error" }];
    }
  }

  async createOrder(body: Body, reqId: string): Promise<Response> {
    const lines = parseLines(body);
    const unknown = lines.filter((line) => !this.catalog.knows(line.sku)).map((line) => line.sku);
    if (unknown.length > 0) throw new BadRequest(`unknown sku: ${unknown.join(", ")}`);
    const orderId = await this.store.nextId();
    const total = lines.reduce((sum, line) => sum + this.price(line), 0);
    const order: Order = {
      id: orderId,
      customer: String(body.customer ?? ""),
      lines: lines.map((l) => [l.sku, l.qty]),
      totalCents: total,
      status: "pending",
      chargeId: null,
      history: [],
    };
    await this.store.insert(order);
    this.spool.put(orderId);
    this.log.info("order created", { order: orderId, req: reqId, total_cents: total });
    return [201, { id: orderId, total_cents: total, status: order.status }];
  }

  async getOrder(orderId: string): Promise<Response> {
    const order = await this.store.get(orderId);
    if (order === undefined) return [404, { error: "no such order" }];
    return [200, { id: order.id, status: order.status, total_cents: order.totalCents }];
  }

  private price(line: Line): number {
    const product = this.catalog.get(line.sku);
    return product!.priceCents * line.qty;
  }
}

function parseLines(body: Body): Line[] {
  const raw = body.lines;
  if (!Array.isArray(raw) || raw.length === 0) throw new BadRequest("lines must be a non-empty list");
  if (raw.length > MAX_LINES) throw new BadRequest(`at most ${MAX_LINES} lines`);
  return raw.map((item: Record<string, unknown>) => {
    const sku = item.sku;
    const qty = item.qty ?? 1;
    if (typeof sku !== "string" || !Number.isInteger(qty) || (qty as number) < 1) {
      throw new BadRequest(`bad line: ${JSON.stringify(item)}`);
    }
    return { sku, qty: qty as number };
  });
}
