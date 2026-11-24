"""Wiring: build the repositories, services and background worker, and the request pipeline."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone

from .config import Settings
from .db import repos
from .db.database import Database
from .jobs.notifier import Notifier
from .logs import Log
from .services.comments import CommentService
from .services.events import EventBus
from .services.issues import IssueService
from .web.http import Request, Response
from .web.middleware import chain
from .web.routing import ROUTES, Router

def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

@dataclass
class Context:
    """What handlers and middleware can reach. One per App, shared by every request."""

    users: repos.UserRepo
    projects: repos.ProjectRepo
    idempotency: repos.IdempotencyRepo
    issues: IssueService
    comments: CommentService
    notifier: Notifier
    log: Log
    now: Callable[[], str]

class App:
    def __init__(self, settings: Settings, clock: Callable[[], str] = utc_now, log: Log | None = None) -> None:
        self.settings = settings
        self.log = log or Log(trace=settings.trace, sql=settings.sql_log)
        self.db = Database(settings.db_path, self.log)
        users, outbox = repos.UserRepo(self.db), repos.OutboxRepo(self.db)
        issue_repo = repos.IssueRepo(self.db)
        self.events = EventBus(self.db, outbox, clock, self.log)
        self.notifier = Notifier(self.db, outbox, repos.NotificationRepo(self.db), repos.WatcherRepo(self.db),
                                 users, clock, self.log, settings.poll_seconds)
        self.events.subscribe(self.notifier.kick)
        self.ctx = Context(
            users=users,
            projects=repos.ProjectRepo(self.db),
            idempotency=repos.IdempotencyRepo(self.db),
            issues=IssueService(self.db, issue_repo, repos.LabelRepo(self.db), users, self.events, clock, self.log),
            comments=CommentService(self.db, issue_repo, repos.CommentRepo(self.db), self.events, settings, clock, self.log),
            notifier=self.notifier,
            log=self.log,
            now=clock,
        )
        from . import api  # noqa: F401  importing the handlers registers their routes

        router = Router(ROUTES)
        self._pipeline = chain(settings.middleware, lambda req: router.dispatch(req, self.ctx), self.ctx)

    def handle(self, req: Request) -> Response:
        return self._pipeline(req)

    def migrate(self) -> None:
        self.db.migrate()

    def start(self) -> None:
        self.notifier.start()

    def stop(self) -> None:
        self.notifier.stop()

