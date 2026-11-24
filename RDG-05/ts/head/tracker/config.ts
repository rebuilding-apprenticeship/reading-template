// Settings, read once from the environment at startup.

// Outermost first. The order matters: `errors` must wrap everything that can throw.
export const DEFAULT_MIDDLEWARE = ["requestId", "errors", "auth", "jsonBody"] as const;
export const MODERATION_MODES = ["off", "links"] as const;

export interface Settings {
  dbPath: string;
  middleware: string[];
  // "links": comments containing a URL are held for a maintainer to approve. A project's own
  // moderation setting, when it has one, wins over this.
  moderation: "off" | "links";
  pollSeconds: number;
  maxCommentLength: number;
  sqlLog: boolean;
  trace: boolean;
}

export function defaults(overrides: Partial<Settings> = {}): Settings {
  return {
    dbPath: "tracker.db",
    middleware: [...DEFAULT_MIDDLEWARE],
    moderation: "off",
    pollSeconds: 5,
    maxCommentLength: 10_000,
    sqlLog: false,
    trace: false,
    ...overrides,
  };
}

export function fromEnv(env: Record<string, string | undefined> = process.env): Settings {
  const flag = (name: string) => ["1", "true", "yes", "on"].includes((env[name] ?? "").trim().toLowerCase());
  const moderation = (env.TRACKER_MODERATION ?? "off").trim().toLowerCase();
  if (!(MODERATION_MODES as readonly string[]).includes(moderation)) {
    throw new Error(`TRACKER_MODERATION must be one of ${MODERATION_MODES.join(", ")}, not '${moderation}'`);
  }
  return defaults({
    dbPath: env.TRACKER_DB ?? "tracker.db",
    middleware: (env.TRACKER_MIDDLEWARE ?? DEFAULT_MIDDLEWARE.join(",")).split(",").map((n) => n.trim()).filter(Boolean),
    moderation: moderation as Settings["moderation"],
    pollSeconds: Number(env.TRACKER_POLL_SECONDS ?? "5"),
    maxCommentLength: Number(env.TRACKER_MAX_COMMENT ?? "10000"),
    sqlLog: flag("TRACKER_SQL_LOG"),
    trace: flag("TRACKER_TRACE"),
  });
}
