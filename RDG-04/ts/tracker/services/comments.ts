// Comments on issues.
import type { Settings } from "../config.ts";
import type { Database } from "../db/database.ts";
import type { Comment, CommentRepo, IssueRepo, Project, User } from "../db/repos.ts";
import type { Log } from "../logs.ts";
import { Invalid, NotFound } from "./errors.ts";
import type { EventBus } from "./events.ts";
import { transactional } from "./tx.ts";

const MENTION = /(?<![\w@])@([a-z][a-z0-9-]{1,30})/gi;
const LINK = /\bhttps?:\/\//i;

export class CommentService {
  private readonly db: Database;
  private readonly issues: IssueRepo;
  private readonly comments: CommentRepo;
  private readonly events: EventBus;
  private readonly settings: Settings;
  private readonly clock: () => string;
  private readonly log: Log;

  constructor(db: Database, issues: IssueRepo, comments: CommentRepo, events: EventBus, settings: Settings, clock: () => string, log: Log) {
    this.db = db;
    this.issues = issues;
    this.comments = comments;
    this.events = events;
    this.settings = settings;
    this.clock = clock;
    this.log = log;
    this.add = transactional(db, this.add.bind(this));
  }

  add(project: Project, number: number, author: User, role: string, body: unknown): Comment {
    const text = typeof body === "string" ? body.trim() : "";
    if (!text) throw new Invalid("body is required");
    if (text.length > this.settings.maxCommentLength) {
      throw new Invalid(`body is longer than ${this.settings.maxCommentLength} characters`);
    }
    const issue = this.issues.getByNumber(project.id, number);
    if (issue === null) throw new NotFound(`no issue ${project.key}-${number}`);

    const state = this.moderationState(project, role, text);
    const now = this.clock();
    const comment = this.comments.insert(issue.id, author.id, text, state, now);
    this.log.trace("service", `comment ${comment.id} on ${project.key}-${number} state=${state}`);
    if (state === "visible") {
      this.issues.bumpComments(issue.id, now);
      this.events.emit("comment.created", {
        comment_id: comment.id,
        issue_id: issue.id,
        issue: `${project.key}-${issue.number}`,
        author_id: author.id,
        mentions: [...new Set([...text.matchAll(MENTION)].map((m) => m[1].toLowerCase()))].sort(),
      });
    }
    return comment;
  }

  listForIssue(project: Project, number: number, role: string): Comment[] {
    const issue = this.issues.getByNumber(project.id, number);
    if (issue === null) throw new NotFound(`no issue ${project.key}-${number}`);
    return this.comments.listForIssue(issue.id, role === "maintainer");
  }

  private moderationState(project: Project, role: string, text: string): "visible" | "held" {
    const mode = project.moderation ?? this.settings.moderation;
    if (mode === "links" && role !== "maintainer" && LINK.test(text)) return "held";
    return "visible";
  }
}
