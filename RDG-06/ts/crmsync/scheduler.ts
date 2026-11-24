/** Runs the customer sync every few minutes. */
import type { Logger } from "./client.ts";

export const DEFAULT_INTERVAL_MS = 5 * 60 * 1000; // 5 minutes, as required by the ticket

export interface SyncSchedulerOptions {
  intervalMs?: number;
  runImmediately?: boolean;
  log?: Logger;
}

/**
 * Calls `job` every `intervalMs` until stopped.
 *
 * A failing run is logged and does not stop the schedule; the next run is scheduled
 * only after the previous one has finished, so runs never overlap.
 */
export class SyncScheduler {
  runs = 0;
  failures = 0;
  private readonly job: () => Promise<unknown>;
  private readonly intervalMs: number;
  private readonly runImmediately: boolean;
  private readonly log: Logger;
  private timer: ReturnType<typeof setTimeout> | undefined;
  private running: Promise<void> | undefined;
  private stopped = false;
  private started = false;

  constructor(job: () => Promise<unknown>, options: SyncSchedulerOptions = {}) {
    this.job = job;
    this.intervalMs = options.intervalMs ?? DEFAULT_INTERVAL_MS;
    this.runImmediately = options.runImmediately ?? true;
    this.log = options.log ?? console;
  }

  start(): void {
    if (this.started) throw new Error("scheduler already started");
    this.started = true;
    this.schedule(this.runImmediately ? 0 : this.intervalMs);
  }

  /** Stop scheduling new runs and wait for a run in progress to finish. */
  async stop(): Promise<void> {
    this.stopped = true;
    if (this.timer !== undefined) clearTimeout(this.timer);
    await this.running;
  }

  private schedule(delayMs: number): void {
    if (this.stopped) return;
    this.timer = setTimeout(() => {
      this.running = this.runOnce().finally(() => this.schedule(this.intervalMs));
    }, delayMs);
  }

  private async runOnce(): Promise<void> {
    this.runs++;
    try {
      await this.job();
    } catch (err) {
      // Keep the schedule alive; the next run will retry.
      this.failures++;
      this.log.error(`Customer sync failed; will retry in ${Math.round(this.intervalMs / 1000)}s: ${String(err)}`);
    }
  }
}
