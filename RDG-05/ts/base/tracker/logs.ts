// Logging. Plain lines on stderr; trace and SQL lines only when switched on in the settings.
// There is one thread, so each line says which *task* it came from: the request, or the notifier.

import { AsyncLocalStorage } from "node:async_hooks";

const task = new AsyncLocalStorage<string>();

/** Run fn with every log line inside it (and inside anything it awaits) labelled `name`. */
export function inTask<T>(name: string, fn: () => T): T {
  return task.run(name, fn);
}

export class Log {
  tracing: boolean;
  sqlEnabled: boolean;
  private readonly write: (line: string) => void;

  constructor(opts: { trace?: boolean; sql?: boolean; write?: (line: string) => void } = {}) {
    this.tracing = opts.trace ?? false;
    this.sqlEnabled = opts.sql ?? false;
    this.write = opts.write ?? ((line) => process.stderr.write(line + "\n"));
  }

  info(msg: string, fields: Record<string, unknown> = {}): void {
    this.write([`info  ${msg}`, ...Object.entries(fields).map(([k, v]) => `${k}=${v}`)].join(" "));
  }

  error(msg: string, err: unknown, fields: Record<string, unknown> = {}): void {
    this.write([`error ${msg}`, ...Object.entries(fields).map(([k, v]) => `${k}=${v}`)].join(" "));
    this.write(err instanceof Error ? (err.stack ?? String(err)) : String(err));
  }

  trace(component: string, msg: string): void {
    if (this.tracing) this.write(`[${(task.getStore() ?? "main").padStart(9)}] ${component.padEnd(10)} ${msg}`);
  }

  sql(statement: string, params: unknown[]): void {
    if (this.sqlEnabled) {
      const compact = statement.split(/\s+/).join(" ").trim();
      this.write(`[${(task.getStore() ?? "main").padStart(9)}] sql        ${compact}  ${JSON.stringify(params)}`);
    }
  }
}
