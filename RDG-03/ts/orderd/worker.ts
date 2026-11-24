// Background workers: take a job from the spool, charge the order, mark it paid.
import type { Clock } from "./clock.ts";
import type { Logger } from "./logs.ts";
import { PaymentError, type PaymentsClient } from "./payments.ts";
import type { Job, Spool } from "./spool.ts";
import type { OrderStore } from "./store.ts";

export class Worker {
  readonly name: string;
  busy = false;
  private readonly spool: Spool;
  private readonly store: OrderStore;
  private readonly payments: PaymentsClient;
  private readonly clock: Clock;
  private readonly log: Logger;

  constructor(name: string, spool: Spool, store: OrderStore, payments: PaymentsClient, clock: Clock, log: Logger) {
    this.name = name;
    this.spool = spool;
    this.store = store;
    this.payments = payments;
    this.clock = clock;
    this.log = log;
  }

  async run(): Promise<void> {
    for (;;) {
      const job = await this.spool.receive();
      if (job === null) return;
      this.busy = true;
      try {
        await this.process(job);
      } catch (err) {
        this.log.exception("job crashed", err, { worker: this.name, job: job.id });
      } finally {
        this.busy = false;
      }
    }
  }

  async process(job: Job): Promise<void> {
    const started = this.clock.monotonic();
    const order = await this.store.get(job.orderId);
    if (order === undefined) {
      this.log.warn("job for unknown order, dropping", { worker: this.name, job: job.id, order: job.orderId });
      this.spool.ack(job);
      return;
    }
    if (order.status !== "pending") {
      this.log.info("order not pending, skipping", { worker: this.name, order: order.id, status: order.status });
      this.spool.ack(job);
      return;
    }
    let chargeId: string;
    try {
      chargeId = await this.payments.charge(order.id, order.totalCents);
    } catch (err) {
      if (!(err instanceof PaymentError)) throw err;
      if (err.retryable) {
        this.log.warn("charge failed, will retry", { worker: this.name, order: order.id, error: err.message });
        return; // not acked: the spool hands it out again after the visibility timeout
      }
      this.log.error("charge declined", { worker: this.name, order: order.id, error: err.message });
      await this.store.markFailed(order.id, err.message);
      this.spool.ack(job);
      return;
    }
    await this.store.markPaid(order.id, chargeId);
    this.spool.ack(job);
    const ms = Math.round(this.clock.monotonic() - started);
    this.log.info("order paid", { worker: this.name, order: order.id, charge: chargeId, attempt: job.receives, ms });
  }
}
