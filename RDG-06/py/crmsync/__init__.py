"""crmsync: keep a local copy of the CRM's customer records, synced every 5 minutes."""

from __future__ import annotations

from .client import CrmClient, CrmError, Page, Response, UrllibTransport
from .ratelimit import TokenBucket
from .scheduler import SyncScheduler
from .store import CustomerStore
from .sync import CustomerSync, SyncResult, format_crm_timestamp

__all__ = [
    "CrmClient", "CrmError", "CustomerStore", "CustomerSync", "Page", "Response", "SyncResult",
    "SyncScheduler", "TokenBucket", "UrllibTransport", "build", "format_crm_timestamp",
]


def build(base_url: str, api_key: str, db_path: str = "customers.db", requests_per_second: float = 5.0) -> SyncScheduler:
    """Wire up the production job: real HTTP transport, SQLite store, 5-minute schedule."""
    limiter = TokenBucket(rate=requests_per_second, capacity=int(requests_per_second))
    client = CrmClient(UrllibTransport(base_url, api_key), limiter)
    sync = CustomerSync(client, CustomerStore(db_path))
    return SyncScheduler(sync.run)
