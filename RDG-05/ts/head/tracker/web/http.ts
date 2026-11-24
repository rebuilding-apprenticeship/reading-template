// Request and response objects, and the error type handlers throw to send an error response.
import type { Project, User } from "../db/repos.ts";

export class Request {
  id = "";
  params: Record<string, string | number> = {}; // from the route pattern
  json: Record<string, unknown> | null = null; // set by the jsonBody middleware
  user: User | null = null; // set by the auth middleware
  project: Project | null = null; // set by requiresRole
  role: string | null = null; // set by requiresRole
  readonly afterHooks: Array<() => void> = [];
  readonly method: string;
  readonly path: string;
  readonly query: Record<string, string>;
  readonly headers: Record<string, string>; // names lower-cased
  readonly body: Buffer;

  constructor(method: string, path: string, query: Record<string, string>, headers: Record<string, string>, body: Buffer) {
    this.method = method;
    this.path = path;
    this.query = query;
    this.headers = headers;
    this.body = body;
  }

  header(name: string): string | undefined {
    return this.headers[name.toLowerCase()];
  }

  /** Run fn once the response has been written to the client (see server.ts). */
  afterResponse(fn: () => void): void {
    this.afterHooks.push(fn);
  }
}

export interface Response {
  status: number;
  body: unknown;
  headers: Record<string, string>;
}

export function response(status: number, body: unknown = null, headers: Record<string, string> = {}): Response {
  return { status, body, headers };
}

export class HttpError extends Error {
  readonly status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}
