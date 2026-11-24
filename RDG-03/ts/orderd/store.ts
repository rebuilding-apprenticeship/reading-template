// Orders, kept in the orders database.
import type { Clock } from "./clock.ts";
import type { Logger } from "./logs.ts";

const SLOW_QUERY_MS = 500;

export interface Order {
  id: string;
  customer: string;
  lines: [string, number][];
  totalCents: number;
  status: "pending" | "paid" | "failed";
  chargeId: string | null;
  history: string[];
}

export interface Database {
  incr(name: string): Promise<number>;
  get(key: string): Promise<Order | undefined>;
  put(key: string, value: Order): Promise<void>;
}

export class OrderStore {
  private readonly db: Database;
  private readonly clock: Clock;
  private readonly log: Logger;

  constructor(db: Database, clock: Clock, log: Logger) {
    this.db = db;
    this.clock = clock;
    this.log = log;
  }

  private async timed<T>(what: string, work: Promise<T>): Promise<T> {
    const started = this.clock.monotonic();
    const result = await work;
    const ms = Math.round(this.clock.monotonic() - started);
    if (ms > SLOW_QUERY_MS) this.log.warn("slow query", { query: what, ms });
    return result;
  }

  async nextId(): Promise<string> {
    return `o-${await this.timed("next_id", this.db.incr("order_seq"))}`;
  }

  async insert(order: Order): Promise<void> {
    await this.timed("insert", this.db.put(order.id, order));
  }

  async get(orderId: string): Promise<Order | undefined> {
    return this.timed("get", this.db.get(orderId));
  }

  async markPaid(orderId: string, chargeId: string): Promise<void> {
    const order = (await this.get(orderId))!;
    order.status = "paid";
    order.chargeId = chargeId;
    order.history.push(`paid ${chargeId}`);
    await this.timed("update", this.db.put(orderId, order));
  }

  async markFailed(orderId: string, reason: string): Promise<void> {
    const order = (await this.get(orderId))!;
    order.status = "failed";
    order.history.push(`failed ${reason}`);
    await this.timed("update", this.db.put(orderId, order));
  }
}
