"""Settings, read once from the environment at startup."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

# Outermost first. The order matters: `errors` must wrap everything that can raise.
DEFAULT_MIDDLEWARE = ("request_id", "errors", "auth", "json_body")
MODERATION_MODES = ("off", "links")


@dataclass(frozen=True)
class Settings:
    db_path: str = "tracker.db"
    middleware: tuple[str, ...] = DEFAULT_MIDDLEWARE
    # "links": comments containing a URL are held for a maintainer to approve. A project's own
    # moderation setting, when it has one, wins over this.
    moderation: str = "off"
    poll_seconds: float = 5.0
    max_comment_length: int = 10_000
    sql_log: bool = False
    trace: bool = False


def from_env(env: Mapping[str, str] = os.environ) -> Settings:
    def flag(name: str) -> bool:
        return env.get(name, "").strip().lower() in ("1", "true", "yes", "on")

    names = env.get("TRACKER_MIDDLEWARE", ",".join(DEFAULT_MIDDLEWARE))
    moderation = env.get("TRACKER_MODERATION", "off").strip().lower()
    if moderation not in MODERATION_MODES:
        raise ValueError(f"TRACKER_MODERATION must be one of {', '.join(MODERATION_MODES)}, not {moderation!r}")
    return Settings(
        db_path=env.get("TRACKER_DB", "tracker.db"),
        middleware=tuple(n.strip() for n in names.split(",") if n.strip()),
        moderation=moderation,
        poll_seconds=float(env.get("TRACKER_POLL_SECONDS", "5")),
        max_comment_length=int(env.get("TRACKER_MAX_COMMENT", "10000")),
        sql_log=flag("TRACKER_SQL_LOG"),
        trace=flag("TRACKER_TRACE"),
    )
