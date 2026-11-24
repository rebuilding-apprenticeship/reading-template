"""devkit: run orderd on your laptop, in-process, on a simulated clock.

    from devkit import Sim

    sim = Sim(log_dir="out", start="2026-10-12T10:00:00Z", seed=1)
    host = sim.host("orders-1")

    async def scenario():
        await host.start()
        await host.post_order("alice", [("sku-001", 1)])
        await sim.sleep(60)                  # 60 simulated seconds, instantly
        await host.sigterm(grace=10)

    sim.run(scenario())                      # logs land in out/orders-1.log

See RDG-03/README.md for everything the fakes can do.
"""

from .sim import FakeCatalogUpstream, FakeDB, FakeGateway, FakeMetrics, Host, Sim, VirtualClock

__all__ = ["Sim", "Host", "VirtualClock", "FakeDB", "FakeGateway", "FakeCatalogUpstream", "FakeMetrics"]
