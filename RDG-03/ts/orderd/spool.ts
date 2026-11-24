/**
 * A durable, local job queue.
 *
 * Every change is appended to <dataDir>/spool.jsonl as one JSON record per line,
 * and restore() replays the file at startup, so queued jobs survive a restart.
 *
 * A received job is hidden from other receivers for `visibilityTimeoutMs`. If it
 * isn't acked by then, it is handed out again: delivery is at-least-once.
 */
import { closeSync, existsSync, mkdirSync, openSync, readFileSync, statSync, writeSync } from "node:fs";
import { dirname } from "node:path";
import type { Clock } from "./clock.ts";
import type { Logger } from "./logs.ts";

const POLL_MS = 250;

export interface Job {
  id: string;
  orderId: string;
  visibleAt: number;
  receives: number;
}

export interface SpoolOptions {
  visibilityTimeoutMs: number;
  blockBytes: number;
  flushMs: number;
}

export class Spool {
  closed = false;
  private readonly path: string;
  private readonly clock: Clock;
  private readonly log: Logger;
  private readonly opts: SpoolOptions;
  private readonly jobs = new Map<string, Job>();
  private seq = 0;
  private buf: Buffer = Buffer.alloc(0);
  private fd: number | null = null;

  constructor(path: string, clock: Clock, log: Logger, opts: SpoolOptions) {
    this.path = path;
    this.clock = clock;
    this.log = log;
    this.opts = opts;
  }

  get size(): number {
    return this.jobs.size;
  }

  /** Rebuild the queue from the spool file. Returns the number of pending jobs. */
  restore(): number {
    mkdirSync(dirname(this.path), { recursive: true });
    if (existsSync(this.path)) {
      const lines = readFileSync(this.path, "utf8").split("\n");
      if (lines.at(-1) === "") lines.pop();
      for (const raw of lines) {
        const rec = JSON.parse(raw);
        if (rec.op === "put") {
          this.jobs.set(rec.id, { id: rec.id, orderId: rec.order, visibleAt: 0, receives: 0 });
          this.seq = Math.max(this.seq, Number(rec.id.split("-")[1]));
        } else if (rec.op === "ack") {
          this.jobs.delete(rec.id);
        }
      }
    }
    this.fd = openSync(this.path, "a", 0o644);
    this.log.info("spool restored", { jobs: this.jobs.size, bytes: statSync(this.path).size });
    return this.jobs.size;
  }

  put(orderId: string): Job {
    this.seq += 1;
    const job: Job = { id: `j-${this.seq}`, orderId, visibleAt: 0, receives: 0 };
    this.jobs.set(job.id, job);
    this.append({ op: "put", id: job.id, order: orderId, at: Math.round(this.clock.now()) / 1000 });
    return job;
  }

  /** Wait for a visible job and lease it. Resolves null once the spool is closed. */
  async receive(): Promise<Job | null> {
    while (!this.closed) {
      const now = this.clock.monotonic();
      for (const job of this.jobs.values()) {
        if (job.visibleAt <= now) {
          job.visibleAt = now + this.opts.visibilityTimeoutMs;
          job.receives += 1;
          return job;
        }
      }
      await this.clock.sleep(POLL_MS);
    }
    return null;
  }

  /** Remove a finished job. False if it was already gone. */
  ack(job: Job): boolean {
    if (!this.jobs.delete(job.id)) return false;
    this.append({ op: "ack", id: job.id });
    return true;
  }

  private append(record: object): void {
    this.buf = Buffer.concat([this.buf, Buffer.from(JSON.stringify(record) + "\n")]);
    // Write whole blocks only: one write per block keeps the disk happy under load.
    while (this.buf.length >= this.opts.blockBytes) {
      writeSync(this.fd!, this.buf.subarray(0, this.opts.blockBytes));
      this.buf = this.buf.subarray(this.opts.blockBytes);
    }
  }

  flush(): void {
    if (this.buf.length > 0 && this.fd !== null) {
      writeSync(this.fd, this.buf);
      this.buf = Buffer.alloc(0);
    }
  }

  async flushLoop(isRunning: () => boolean): Promise<void> {
    while (isRunning()) {
      await this.clock.sleep(this.opts.flushMs);
      if (isRunning()) this.flush();
    }
  }

  close(): void {
    this.closed = true;
    this.flush();
    if (this.fd !== null) {
      closeSync(this.fd);
      this.fd = null;
    }
  }
}
