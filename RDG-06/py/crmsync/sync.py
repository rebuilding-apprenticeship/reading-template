"""Incremental customer sync: fetch everything changed since the last run and upsert it."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from .client import CrmClient, Page
from .store import CustomerStore

log = logging.getLogger("crmsync.sync")

CRM_TIMESTAMP_FORMAT = "%Y-%m-%dT%H:%M:%S"


def format_crm_timestamp(epoch_seconds: float) -> str:
    """Format a Unix timestamp the way the CRM's `updated_since` filter expects.

    The CRM documents its timestamps as UTC with second precision and no offset,
    e.g. ``2026-11-16T09:30:00``.
    """
    return datetime.fromtimestamp(epoch_seconds).strftime(CRM_TIMESTAMP_FORMAT)


@dataclass(frozen=True)
class SyncResult:
    pages: int
    customers: int
    watermark: str


class CustomerSync:
    """One sync run. Safe to run repeatedly: records are upserted by CRM id."""

    def __init__(
        self,
        client: CrmClient,
        store: CustomerStore,
        per_page: int = 100,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._client = client
        self._store = store
        self._per_page = per_page
        self._clock = clock

    def run(self) -> SyncResult:
        # Capture the start time *before* fetching anything. Using it as the next
        # watermark means records that change while we are paging are fetched again
        # on the next run instead of being missed.
        started_at = self._clock()
        since = self._store.get_watermark()
        log.info("Starting customer sync (updated_since=%s)", since or "beginning")

        first = self._client.fetch_page(1, self._per_page, since)
        synced = self._apply(first)
        pages = 1

        # Fetch the remaining pages, if any.
        for page in range(2, first.total_pages):
            synced += self._apply(self._client.fetch_page(page, self._per_page, since))
            pages += 1

        watermark = format_crm_timestamp(started_at)
        self._store.set_watermark(watermark)
        log.info("Customer sync finished: %d customers in %d pages, watermark=%s", synced, pages, watermark)
        return SyncResult(pages=pages, customers=synced, watermark=watermark)

    def _apply(self, page: Page) -> int:
        valid = [c for c in page.customers if c.get("id") and c.get("updated_at")]
        if len(valid) != len(page.customers):
            log.warning("Skipped %d customers without an id or updated_at on page %d",
                        len(page.customers) - len(valid), page.page)
        return self._store.upsert_many(valid)
