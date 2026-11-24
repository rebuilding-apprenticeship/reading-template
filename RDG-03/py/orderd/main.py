"""Production entry point: python -m orderd.main

Wires the real adapters (Postgres, the payment gateway, the catalog service, statsd)
and an HTTP server in front of Api.handle. Those adapters live in the platform
repository and are not part of this excerpt; devkit/ wires fakes instead.
"""

from __future__ import annotations

import asyncio
import os
import signal
import socket
import sys

from .app import App
from .clock import RealClock


def main() -> int:
    from platform_adapters import catalog_service, gateway, http_server, postgres, statsd  # type: ignore[import-not-found]

    async def run() -> None:
        app = App(
            os.environ, host=socket.gethostname(), version=os.environ.get("ORDERD_VERSION", "dev"),
            clock=RealClock(), sink=lambda line: print(line, flush=True),
            db=postgres.connect(), gateway=gateway.client(), catalog_upstream=catalog_service.client(), metrics=statsd,
        )
        await app.start()
        stop = asyncio.Event()
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, stop.set)
        async with http_server.serve(app.api.handle):
            await stop.wait()
        await app.shutdown()

    try:
        asyncio.run(run())
    except Exception:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
