// The notifier: a background task that turns outbox events into notifications for people.
//
// It wakes when kicked (the event bus kicks it after a transaction that emitted events commits) or
// every pollSeconds, whichever comes first, and works through the outbox oldest first. It runs on the
// same event loop as the requests: "background" means "not awaited by any request".
import type { Database } from "../db/database.ts";
import type { NotificationRepo, OutboxRepo, UserRepo, WatcherRepo } from "../db/repos.ts";
import { inTask, type Log } from "../logs.ts";

type Payload = Record<string, any>;

export class Notifier {
  static readonly BATCH = 20;
  private wake: (() => void) | null = null;
  private kicked = false;
  private stopping = false;
  private loop: Promise<void> | null = null;
  private readonly handlers: Record<string, (event: Payload) => void> = {
    "comment.created": (e) => this.onCommentCreated(e),
    "issue.closed": (e) => this.onStatusChanged(e),
    "issue.reopened": (e) => this.onStatusChanged(e),
  };
  private readonly db: Database;
  private readonly outbox: OutboxRepo;
  private readonly notifications: NotificationRepo;
  private readonly watchers: WatcherRepo;
  private readonly users: UserRepo;
  private readonly clock: () => string;
  private readonly log: Log;
  private readonly pollSeconds: number;

  constructor(db: Database, outbox: OutboxRepo, notifications: NotificationRepo, watchers: WatcherRepo,
    users: UserRepo, clock: () => string, log: Log, pollSeconds: number) {
    this.db = db;
    this.outbox = outbox;
    this.notifications = notifications;
    this.watchers = watchers;
    this.users = users;
    this.clock = clock;
    this.log = log;
    this.pollSeconds = pollSeconds;
  }

  start(): void {
    this.loop = inTask("notifier", () => this.run());
  }

  async stop(): Promise<void> {
    this.stopping = true;
    this.wake?.();
    await this.loop;
  }

  kick(): void {
    this.log.trace("notifier", "kicked");
    this.kicked = true;
    this.wake?.();
  }

  private async run(): Promise<void> {
    while (!this.stopping) {
      if (!this.kicked) {
        await new Promise<void>((resolve) => {
          const timer = setTimeout(resolve, this.pollSeconds * 1000);
          this.wake = () => {
            clearTimeout(timer);
            resolve();
          };
        });
      }
      this.wake = null;
      this.kicked = false;
      if (this.stopping) break;
      try {
        this.processPending();
      } catch (err) {
        this.log.error("notifier batch failed", err);
      }
    }
  }

  /** Handle up to BATCH pending events, each in its own transaction. Returns how many. */
  processPending(): number {
    let done = 0;
    for (const event of this.outbox.pending(Notifier.BATCH)) {
      this.db.transaction(() => {
        const handler = this.handlers[event.topic];
        if (handler) handler(JSON.parse(event.payload));
        this.outbox.markProcessed(event.id, this.clock());
      });
      this.log.trace("notifier", `processed outbox_id=${event.id} ${event.topic}`);
      done++;
    }
    return done;
  }

  private onCommentCreated(event: Payload): void {
    const recipients = new Set(this.watchers.forIssue(event.issue_id));
    for (const u of this.users.byLogins(event.mentions)) recipients.add(u.id);
    recipients.delete(event.author_id);
    const author = this.users.byId(event.author_id)!;
    for (const userId of [...recipients].sort((a, b) => a - b)) {
      this.notifications.insert(userId, "comment", event.issue_id, `${author.login} commented on ${event.issue}`, this.clock());
    }
    // Commenting on an issue subscribes you to it.
    this.watchers.add(event.issue_id, event.author_id);
  }

  private onStatusChanged(event: Payload): void {
    const recipients = new Set(this.watchers.forIssue(event.issue_id));
    if (event.assignee_id) recipients.add(event.assignee_id);
    recipients.delete(event.actor_id);
    const verb = event.status === "closed" ? "closed" : "reopened";
    for (const userId of [...recipients].sort((a, b) => a - b)) {
      this.notifications.insert(userId, "status", event.issue_id, `${event.actor} ${verb} ${event.issue}`, this.clock());
    }
  }
}
