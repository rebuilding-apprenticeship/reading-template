// Client for the payment gateway.
import { randomUUID } from "node:crypto";
import { type Clock, TimeoutError, withTimeout } from "./clock.ts";
import type { Logger } from "./logs.ts";

const SLOW_MS = 5000;

export interface GatewayResponse {
  status: number;
  charge_id?: string;
}

export interface Gateway {
  charge(req: { key: string; amountCents: number; reference: string }): Promise<GatewayResponse>;
}

export class PaymentError extends Error {
  readonly retryable: boolean;
  constructor(message: string, retryable = true) {
    super(message);
    this.name = "PaymentError";
    this.retryable = retryable;
  }
}

export interface PaymentsOptions {
  timeoutMs: number;
  retries: number;
  newId?: () => string;
}

export class PaymentsClient {
  private readonly gateway: Gateway;
  private readonly clock: Clock;
  private readonly log: Logger;
  private readonly timeoutMs: number;
  private readonly retries: number;
  private readonly newId: () => string;

  constructor(gateway: Gateway, clock: Clock, log: Logger, opts: PaymentsOptions) {
    this.gateway = gateway;
    this.clock = clock;
    this.log = log;
    this.timeoutMs = opts.timeoutMs;
    this.retries = opts.retries;
    this.newId = opts.newId ?? (() => randomUUID().replaceAll("-", ""));
  }

  /**
   * Charge `amountCents` for `orderId` and return the gateway's charge id.
   *
   * Timeouts and 503s are retried up to `retries` times with the same idempotency
   * key, so a retry never charges twice. Pass your own key to make separate calls
   * safe too; by default each call gets a fresh one.
   */
  async charge(orderId: string, amountCents: number, idempotencyKey?: string): Promise<string> {
    const key = idempotencyKey ?? `idem-${this.newId()}`;
    for (let attempt = 1; attempt <= this.retries + 1; attempt++) {
      const started = this.clock.monotonic();
      let resp: GatewayResponse;
      try {
        resp = await withTimeout(this.clock, this.gateway.charge({ key, amountCents, reference: orderId }), this.timeoutMs);
      } catch (err) {
        if (!(err instanceof TimeoutError)) throw err;
        this.log.warn("payments timeout", { order: orderId, attempt, timeout_ms: this.timeoutMs });
        continue;
      }
      const ms = Math.round(this.clock.monotonic() - started);
      if (resp.status === 503) {
        this.log.warn("payments unavailable, retrying", { order: orderId, attempt, ms });
        continue;
      }
      if (resp.status !== 200) throw new PaymentError(`declined with status ${resp.status}`, false);
      if (ms > SLOW_MS) this.log.warn("payments slow response", { order: orderId, ms });
      this.log.info("charge ok", { order: orderId, charge: resp.charge_id, amount: amountCents, ms });
      return resp.charge_id!;
    }
    throw new PaymentError(`gave up after ${this.retries + 1} attempts`);
  }
}
