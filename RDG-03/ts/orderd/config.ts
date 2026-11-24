// Configuration from the environment. Every setting has a default.
import { join } from "node:path";
import type { Logger } from "./logs.ts";

// 2.8.1: raised from 20000. The gateway's p99 went up after their migration.
export const defaults = { paymentsTimeoutMs: 45000 };

export interface Config {
  host: string;
  version: string;
  dataDir: string;
  workers: number;
  visibilityTimeoutMs: number;
  paymentsTimeoutMs: number;
  paymentsRetries: number;
  catalogRefreshMs: number;
  spoolBlockBytes: number;
  spoolFlushMs: number;
  statsdAddr: string;
}

export function load(env: Record<string, string | undefined>, host: string, version: string, log: Logger): Config {
  const num = (name: string, fallback: number): number => {
    const raw = env[name];
    if (raw === undefined) return fallback;
    const value = Number(raw);
    if (raw.trim() === "" || Number.isNaN(value)) {
      log.warn("config: not a number, using default", { key: name, value: raw, default: fallback });
      return fallback;
    }
    return value;
  };

  if (env.PAYMENTS_TIMEOUT_MS === undefined) {
    log.warn("config: PAYMENTS_TIMEOUT_MS not set, using default", { default: defaults.paymentsTimeoutMs });
  }
  if (env.ORDERD_QUEUE_URL !== undefined) {
    log.warn("config: ORDERD_QUEUE_URL is deprecated and ignored; the spool is local now");
  }

  return {
    host,
    version,
    dataDir: env.ORDERD_DATA_DIR ?? join("/var/lib/orderd"),
    workers: Math.trunc(num("ORDERD_WORKERS", 2)),
    visibilityTimeoutMs: num("SPOOL_VISIBILITY_TIMEOUT_S", 30) * 1000,
    paymentsTimeoutMs: num("PAYMENTS_TIMEOUT_MS", defaults.paymentsTimeoutMs),
    paymentsRetries: Math.trunc(num("PAYMENTS_RETRIES", 2)),
    catalogRefreshMs: num("CATALOG_REFRESH_S", 300) * 1000,
    spoolBlockBytes: Math.trunc(num("SPOOL_BLOCK_BYTES", 512)),
    spoolFlushMs: num("SPOOL_FLUSH_S", 5) * 1000,
    statsdAddr: env.STATSD_ADDR ?? "127.0.0.1:8125",
  };
}
