// Domain events, through a transactional outbox.
//
// emit() writes the event to the outbox table in the caller's transaction, so an event exists if and
// only if the change that caused it committed. Listeners hear that there is something new once the
// transaction commits; they read the outbox themselves. Today the only listener is the notifier.
import type { Database } from "../db/database.ts";
import type { OutboxRepo } from "../db/repos.ts";
import type { Log } from "../logs.ts";

export class EventBus {
  private readonly listeners: Array<() => void> = [];
  private readonly db: Database;
  private readonly outbox: OutboxRepo;
  private readonly clock: () => string;
  private readonly log: Log;

  constructor(db: Database, outbox: OutboxRepo, clock: () => string, log: Log) {
    this.db = db;
    this.outbox = outbox;
    this.clock = clock;
    this.log = log;
  }

  subscribe(listener: () => void): void {
    this.listeners.push(listener);
  }

  emit(topic: string, payload: Record<string, unknown>): number {
    const eventId = this.outbox.insert(topic, stableJson(payload), this.clock());
    this.log.trace("events", `emit ${topic} outbox_id=${eventId}`);
    this.db.afterCommit(() => this.notify());
    return eventId;
  }

  private notify(): void {
    for (const listener of this.listeners) listener();
  }
}

/** JSON with keys sorted, so the same payload is always the same text. */
export function stableJson(value: unknown): string {
  return JSON.stringify(value, (_key, v) =>
    v && typeof v === "object" && !Array.isArray(v) ? Object.fromEntries(Object.entries(v).sort(([a], [b]) => (a < b ? -1 : 1))) : v,
  );
}
