/** crmsync: keep a local copy of the CRM's customer records, synced every 5 minutes. */
import { CrmClient, FetchTransport } from "./client.ts";
import { TokenBucket } from "./rateLimit.ts";
import { SyncScheduler } from "./scheduler.ts";
import { CustomerStore } from "./store.ts";
import { CustomerSync } from "./sync.ts";

export { CrmClient, CrmError, FetchTransport } from "./client.ts";
export type { Customer, Logger, Page, Response, Transport } from "./client.ts";
export { TokenBucket } from "./rateLimit.ts";
export { SyncScheduler } from "./scheduler.ts";
export { CustomerStore } from "./store.ts";
export { CustomerSync, formatCrmTimestamp } from "./sync.ts";
export type { SyncResult } from "./sync.ts";

/** Wire up the production job: real HTTP transport, SQLite store, 5-minute schedule. */
export function build(baseUrl: string, apiKey: string, dbPath = "customers.db", requestsPerSecond = 5): SyncScheduler {
  const limiter = new TokenBucket(requestsPerSecond, Math.floor(requestsPerSecond));
  const client = new CrmClient(new FetchTransport(baseUrl, apiKey), limiter);
  const sync = new CustomerSync(client, new CustomerStore(dbPath));
  return new SyncScheduler(() => sync.run());
}
