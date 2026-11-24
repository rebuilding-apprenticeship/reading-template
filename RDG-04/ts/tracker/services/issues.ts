// Issues: listing and status changes.
import type { Database } from "../db/database.ts";
import type { Issue, IssueRepo, LabelRepo, Project, User, UserRepo } from "../db/repos.ts";
import type { Log } from "../logs.ts";
import { Invalid, NotFound } from "./errors.ts";
import type { EventBus } from "./events.ts";
import { transactional } from "./tx.ts";

export const STATUSES = ["open", "closed"];

export interface IssueJson {
  key: string;
  number: number;
  title: string;
  status: string;
  labels: string[];
  assignee: string | null;
  comments: number;
  updated_at: string;
}

export class IssueService {
  private readonly issues: IssueRepo;
  private readonly labels: LabelRepo;
  private readonly users: UserRepo;
  private readonly events: EventBus;
  private readonly clock: () => string;
  private readonly log: Log;

  constructor(db: Database, issues: IssueRepo, labels: LabelRepo, users: UserRepo, events: EventBus, clock: () => string, log: Log) {
    this.issues = issues;
    this.labels = labels;
    this.users = users;
    this.events = events;
    this.clock = clock;
    this.log = log;
    this.setStatus = transactional(db, this.setStatus.bind(this));
  }

  /** One page of issues by number, and the cursor for the next page (null on the last page). */
  list(project: Project, status: string, after: number | null, limit: number): [IssueJson[], number | null] {
    if (!STATUSES.includes(status)) throw new Invalid(`status must be one of ${STATUSES.join(", ")}`);
    let rows = this.issues.listPage(project.id, status, after, limit + 1);
    const hasMore = rows.length > limit;
    rows = rows.slice(0, limit);
    const items = rows.map((issue) => {
      const assignee = issue.assignee_id ? this.users.byId(issue.assignee_id) : null;
      return issueJson(project, issue, this.labels.forIssue(issue.id), assignee);
    });
    const nextCursor = hasMore ? rows[rows.length - 1].number : null;
    this.log.trace("service", `list ${project.key} status=${status} -> ${items.length} issues, next=${nextCursor}`);
    return [items, nextCursor];
  }

  setStatus(project: Project, number: number, actor: User, status: unknown): IssueJson {
    if (typeof status !== "string" || !STATUSES.includes(status)) throw new Invalid(`status must be one of ${STATUSES.join(", ")}`);
    let issue = this.issues.getByNumber(project.id, number);
    if (issue === null) throw new NotFound(`no issue ${project.key}-${number}`);
    if (issue.status !== status) {
      const now = this.clock();
      this.issues.setStatus(issue.id, status, now);
      issue = this.issues.getByNumber(project.id, number)!;
      this.log.trace("service", `${project.key}-${number} -> ${status}`);
      this.events.emit(`issue.${status === "closed" ? "closed" : "reopened"}`, {
        issue_id: issue.id,
        issue: `${project.key}-${issue.number}`,
        actor_id: actor.id,
        actor: actor.login,
        assignee_id: issue.assignee_id,
        status,
      });
    }
    const assignee = issue.assignee_id ? this.users.byId(issue.assignee_id) : null;
    return issueJson(project, issue, this.labels.forIssue(issue.id), assignee);
  }
}

export function issueJson(project: Project, issue: Issue, labels: string[], assignee: User | null): IssueJson {
  return {
    key: `${project.key}-${issue.number}`,
    number: issue.number,
    title: issue.title,
    status: issue.status,
    labels,
    assignee: assignee ? assignee.login : null,
    comments: issue.comment_count,
    updated_at: issue.updated_at,
  };
}
