"""Background workers: take a job from the spool, charge the order, mark it paid."""

from __future__ import annotations

from .clock import Clock
from .logs import Logger
from .payments import PaymentError, PaymentsClient
from .spool import Job, Spool
from .store import OrderStore


class Worker:
    def __init__(self, name: str, spool: Spool, store: OrderStore, payments: PaymentsClient, clock: Clock, log: Logger) -> None:
        self.name = name
        self._spool = spool
        self._store = store
        self._payments = payments
        self._clock = clock
        self._log = log
        self.busy = False

    async def run(self) -> None:
        while True:
            job = await self._spool.receive()
            if job is None:
                return
            self.busy = True
            try:
                await self.process(job)
            except Exception as exc:
                self._log.exception("job crashed", exc, worker=self.name, job=job.id)
            finally:
                self.busy = False

    async def process(self, job: Job) -> None:
        started = self._clock.monotonic()
        order = await self._store.get(job.order_id)
        if order is None:
            self._log.warn("job for unknown order, dropping", worker=self.name, job=job.id, order=job.order_id)
            self._spool.ack(job)
            return
        if order.status != "pending":
            self._log.info("order not pending, skipping", worker=self.name, order=order.id, status=order.status)
            self._spool.ack(job)
            return
        try:
            charge_id = await self._payments.charge(order.id, order.total_cents)
        except PaymentError as exc:
            if exc.retryable:
                self._log.warn("charge failed, will retry", worker=self.name, order=order.id, error=str(exc))
                return  # not acked: the spool hands it out again after the visibility timeout
            self._log.error("charge declined", worker=self.name, order=order.id, error=str(exc))
            await self._store.mark_failed(order.id, str(exc))
            self._spool.ack(job)
            return
        await self._store.mark_paid(order.id, charge_id)
        self._spool.ack(job)
        ms = round((self._clock.monotonic() - started) * 1000)
        self._log.info("order paid", worker=self.name, order=order.id, charge=charge_id, attempt=job.receives, ms=ms)
