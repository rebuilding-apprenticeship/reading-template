// Wiring: build the repositories, services and background worker, and the request pipeline.
import "./api/index.ts"; // importing the handlers registers their routes
import type { Settings } from "./config.ts";
import { Database } from "./db/database.ts";
import * as repos from "./db/repos.ts";
import { Notifier } from "./jobs/notifier.ts";
import { Log } from "./logs.ts";
import { CommentService } from "./services/comments.ts";
import { EventBus } from "./services/events.ts";
import { IssueService } from "./services/issues.ts";
import type { Request, Response } from "./web/http.ts";
import { chain, type Next } from "./web/middleware.ts";
import { ROUTES, Router } from "./web/routing.ts";

export function utcNow(): string {
  return new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
}

/** What handlers and middleware can reach. One per App, shared by every request. */
export interface Context {
  users: repos.UserRepo;
  projects: repos.ProjectRepo;
  idempotency: repos.IdempotencyRepo;
  issues: IssueService;
  comments: CommentService;
  notifier: Notifier;
  log: Log;
  now: () => string;
}

export class App {
  readonly settings: Settings;
  readonly log: Log;
  readonly db: Database;
  readonly events: EventBus;
  readonly notifier: Notifier;
  readonly ctx: Context;
  private readonly pipeline: Next;

  constructor(settings: Settings, clock: () => string = utcNow, log?: Log) {
    this.settings = settings;
    this.log = log ?? new Log({ trace: settings.trace, sql: settings.sqlLog });
    this.db = new Database(settings.dbPath, this.log);
    const users = new repos.UserRepo(this.db);
    const outbox = new repos.OutboxRepo(this.db);
    const issueRepo = new repos.IssueRepo(this.db);
    this.events = new EventBus(this.db, outbox, clock, this.log);
    this.notifier = new Notifier(this.db, outbox, new repos.NotificationRepo(this.db), new repos.WatcherRepo(this.db),
      users, clock, this.log, settings.pollSeconds);
    this.events.subscribe(() => this.notifier.kick());
    this.ctx = {
      users,
      projects: new repos.ProjectRepo(this.db),
      idempotency: new repos.IdempotencyRepo(this.db),
      issues: new IssueService(this.db, issueRepo, new repos.LabelRepo(this.db), users, this.events, clock, this.log),
      comments: new CommentService(this.db, issueRepo, new repos.CommentRepo(this.db), this.events, settings, clock, this.log),
      notifier: this.notifier,
      log: this.log,
      now: clock,
    };
    const router = new Router(ROUTES);
    this.pipeline = chain(settings.middleware, (req) => router.dispatch(req, this.ctx), this.ctx);
  }

  handle(req: Request): Promise<Response> {
    return this.pipeline(req);
  }

  migrate(): void {
    this.db.migrate();
  }

  start(): void {
    this.notifier.start();
  }

  async stop(): Promise<void> {
    await this.notifier.stop();
  }
}
