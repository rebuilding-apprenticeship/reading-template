# Incident C · customers charged twice (2026-10-15)

**What was reported.** No alert fired and the error rate looked normal. The next morning support had tickets from three customers charged twice for one order: **o-1267**, **o-1285** and **o-1306**. Finance confirmed two separate charges at the gateway for each. The gateway's status page reported "degraded performance" from 14:19 to 14:26 UTC.

Support wants to know whether other customers were affected, and engineering wants to know whether to blame the gateway.

| File | What it is |
|---|---|
| `orders-1.log` | orderd on orders-1, the only host that day |
