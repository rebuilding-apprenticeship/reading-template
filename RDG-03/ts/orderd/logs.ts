// logfmt logging: one line per event, stack traces on the lines after.
import type { Clock } from "./clock.ts";

const LEVELS = { debug: 10, info: 20, warn: 30, error: 40 } as const;
type Level = keyof typeof LEVELS;
export type Fields = Record<string, unknown>;

function fmt(value: unknown): string {
  const text = String(value);
  if (text === "" || /[ ="]/.test(text)) return '"' + text.replaceAll('"', '\\"') + '"';
  return text;
}

export class Logger {
  readonly host: string;
  readonly comp: string;
  private readonly clock: Clock;
  private readonly sink: (line: string) => void;
  private readonly min: number;

  constructor(host: string, comp: string, clock: Clock, sink: (line: string) => void, level: Level = "info") {
    this.host = host;
    this.comp = comp;
    this.clock = clock;
    this.sink = sink;
    this.min = LEVELS[level];
  }

  child(comp: string): Logger {
    const out = new Logger(this.host, comp, this.clock, this.sink);
    (out as unknown as { min: number }).min = this.min;
    return out;
  }

  emit(level: Level, msg: string, fields: Fields = {}, err?: unknown): void {
    if (LEVELS[level] < this.min) return;
    const stamp = new Date(Math.floor(this.clock.now())).toISOString();
    const parts = [stamp, `level=${level}`, `host=${this.host}`, `comp=${this.comp}`, `msg=${fmt(msg)}`];
    for (const [k, v] of Object.entries(fields)) parts.push(`${k}=${fmt(v)}`);
    let line = parts.join(" ");
    if (err !== undefined) line += "\n" + (err instanceof Error ? (err.stack ?? String(err)) : String(err));
    this.sink(line);
  }

  debug(msg: string, fields?: Fields): void {
    this.emit("debug", msg, fields);
  }
  info(msg: string, fields?: Fields): void {
    this.emit("info", msg, fields);
  }
  warn(msg: string, fields?: Fields): void {
    this.emit("warn", msg, fields);
  }
  error(msg: string, fields?: Fields): void {
    this.emit("error", msg, fields);
  }
  exception(msg: string, err: unknown, fields?: Fields): void {
    this.emit("error", msg, fields, err);
  }
}
