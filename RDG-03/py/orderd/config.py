"""Configuration from the environment. Every setting has a default."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from .logs import Logger

# 2.8.1: raised from 20000. The gateway's p99 went up after their migration.
DEFAULT_PAYMENTS_TIMEOUT_MS = 45000


@dataclass(frozen=True)
class Config:
    host: str
    version: str
    data_dir: Path
    workers: int
    visibility_timeout_s: float
    payments_timeout_s: float
    payments_retries: int
    catalog_refresh_s: float
    spool_block_bytes: int
    spool_flush_s: float
    statsd_addr: str


def load(env: Mapping[str, str], host: str, version: str, log: Logger) -> Config:
    def num(name: str, default: float) -> float:
        raw = env.get(name)
        if raw is None:
            return default
        try:
            return float(raw)
        except ValueError:
            log.warn("config: not a number, using default", key=name, value=raw, default=default)
            return default

    if "PAYMENTS_TIMEOUT_MS" not in env:
        log.warn("config: PAYMENTS_TIMEOUT_MS not set, using default", default=DEFAULT_PAYMENTS_TIMEOUT_MS)
    if "ORDERD_QUEUE_URL" in env:
        log.warn("config: ORDERD_QUEUE_URL is deprecated and ignored; the spool is local now")

    return Config(
        host=host,
        version=version,
        data_dir=Path(env.get("ORDERD_DATA_DIR", "/var/lib/orderd")),
        workers=int(num("ORDERD_WORKERS", 2)),
        visibility_timeout_s=num("SPOOL_VISIBILITY_TIMEOUT_S", 30),
        payments_timeout_s=num("PAYMENTS_TIMEOUT_MS", DEFAULT_PAYMENTS_TIMEOUT_MS) / 1000,
        payments_retries=int(num("PAYMENTS_RETRIES", 2)),
        catalog_refresh_s=num("CATALOG_REFRESH_S", 300),
        spool_block_bytes=int(num("SPOOL_BLOCK_BYTES", 512)),
        spool_flush_s=num("SPOOL_FLUSH_S", 5),
        statsd_addr=env.get("STATSD_ADDR", "127.0.0.1:8125"),
    )
