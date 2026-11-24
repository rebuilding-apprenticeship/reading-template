"""Production entry point: python -m tracker.main serve --port 8080 [--seed]"""

from __future__ import annotations

import argparse
import dataclasses
import signal
import sys
import threading

from . import config
from .app import App
from .db.seed import seed
from .web.server import serve


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tracker")
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8080)
    s.add_argument("--db")
    s.add_argument("--seed", action="store_true", help="load the demo data into an empty database")
    args = parser.parse_args(argv)

    settings = config.from_env()
    if args.db:
        settings = dataclasses.replace(settings, db_path=args.db)
    app = App(settings)
    app.migrate()
    if args.seed:
        seed(app.db)
    app.start()
    httpd = serve(app, args.host, args.port)
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=httpd.shutdown).start())
    app.log.info("listening", host=args.host, port=httpd.server_address[1], db=settings.db_path)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        app.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
