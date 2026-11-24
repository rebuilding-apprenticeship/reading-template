"""Client for the payment gateway."""

from __future__ import annotations

import uuid
from typing import Callable, Protocol

from .clock import Clock, wait_for
from .logs import Logger

SLOW_MS = 5000


class Gateway(Protocol):
    async def charge(self, *, key: str, amount_cents: int, reference: str) -> dict:
        """{"status": 200, "charge_id": "..."} or {"status": 402 | 503, ...}"""


class PaymentError(Exception):
    def __init__(self, message: str, retryable: bool = True) -> None:
        super().__init__(message)
        self.retryable = retryable


class PaymentsClient:
    def __init__(
        self,
        gateway: Gateway,
        clock: Clock,
        log: Logger,
        *,
        timeout_s: float,
        retries: int,
        new_id: Callable[[], str] = lambda: uuid.uuid4().hex,
    ) -> None:
        self._gateway = gateway
        self._clock = clock
        self._log = log
        self._timeout = timeout_s
        self._retries = retries
        self._new_id = new_id

    async def charge(self, order_id: str, amount_cents: int, idempotency_key: str | None = None) -> str:
        """Charge ``amount_cents`` for ``order_id`` and return the gateway's charge id.

        Timeouts and 503s are retried up to ``retries`` times with the same
        idempotency key, so a retry never charges twice. Pass your own key to make
        separate calls safe too; by default each call gets a fresh one.
        """
        key = idempotency_key or f"idem-{self._new_id()}"
        for attempt in range(1, self._retries + 2):
            started = self._clock.monotonic()
            try:
                resp = await wait_for(
                    self._clock,
                    self._gateway.charge(key=key, amount_cents=amount_cents, reference=order_id),
                    self._timeout,
                )
            except TimeoutError:
                self._log.warn("payments timeout", order=order_id, attempt=attempt, timeout_ms=round(self._timeout * 1000))
                continue
            ms = round((self._clock.monotonic() - started) * 1000)
            if resp["status"] == 503:
                self._log.warn("payments unavailable, retrying", order=order_id, attempt=attempt, ms=ms)
                continue
            if resp["status"] != 200:
                raise PaymentError(f"declined with status {resp['status']}", retryable=False)
            if ms > SLOW_MS:
                self._log.warn("payments slow response", order=order_id, ms=ms)
            self._log.info("charge ok", order=order_id, charge=resp["charge_id"], amount=amount_cents, ms=ms)
            return resp["charge_id"]
        raise PaymentError(f"gave up after {self._retries + 1} attempts")
