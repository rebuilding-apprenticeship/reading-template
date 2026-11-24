// An in-memory stand-in for the database driver, so the pool can run on a laptop.
//
// Each operation can be given a latency (a function returning milliseconds, called once per
// operation) and can be made to fail. Every operation that has a latency awaits a real timer, so
// other tasks run in the meantime, just as they would while a real driver waits on its socket.

export type Latency = () => number;

const none: Latency = () => 0;

/** Anything the driver can throw: a dropped socket, a failed handshake, a server-side error. */
export class DbError extends Error {
  override name = "DbError";
}

export class FakeDatabase {
  connectLatency: Latency = none;
  pingLatency: Latency = none;
  resetLatency: Latency = none;
  failConnect = false;
  opened = 0;
  closed = 0;
  private nextId = 1;

  get openConnections(): number {
    return this.opened - this.closed;
  }

  async connect(): Promise<FakeConnection> {
    await pause(this.connectLatency);
    if (this.failConnect) throw new DbError("connection refused");
    this.opened += 1;
    return new FakeConnection(this, this.nextId++);
  }

  /** @internal */
  closedOne(): void {
    this.closed += 1;
  }
}

export class FakeConnection {
  broken = false;
  isClosed = false;
  inTransaction = false;
  readonly statements: string[] = [];
  private readonly db: FakeDatabase;
  readonly id: number;

  constructor(db: FakeDatabase, id: number) {
    this.db = db;
    this.id = id;
  }

  async execute(sql: string): Promise<void> {
    this.check();
    const verb = sql.trim().split(/\s+/)[0]?.toUpperCase() ?? "";
    if (verb === "BEGIN") this.inTransaction = true;
    else if (verb === "COMMIT" || verb === "ROLLBACK") this.inTransaction = false;
    this.statements.push(sql);
  }

  async ping(): Promise<boolean> {
    await pause(this.db.pingLatency);
    return !(this.broken || this.isClosed);
  }

  /** Roll back whatever the last user left open and clear session settings. */
  async reset(): Promise<void> {
    await pause(this.db.resetLatency);
    this.check();
    if (this.inTransaction) {
      this.statements.push("ROLLBACK");
      this.inTransaction = false;
    }
  }

  async close(): Promise<void> {
    if (!this.isClosed) {
      this.isClosed = true;
      this.db.closedOne();
    }
  }

  private check(): void {
    if (this.isClosed) throw new DbError(`connection ${this.id} is closed`);
    if (this.broken) throw new DbError(`connection ${this.id}: server closed the connection unexpectedly`);
  }
}

async function pause(latency: Latency): Promise<void> {
  const ms = latency();
  if (ms > 0) await new Promise((resolve) => setTimeout(resolve, ms));
}
