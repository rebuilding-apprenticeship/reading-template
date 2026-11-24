# Incident B · intermittent 500s on POST /orders (2026-10-12)

**What was reported.** At 10:04 UTC marketing sent a campaign email and traffic rose over the next few minutes. The load balancer recorded a handful of 500s from both orderd hosts, in short bursts a few minutes apart. Customers saw "something went wrong" and most retried successfully. Nothing was deployed that day.

The bundle covers 09:58 to 10:12. The three machines' clocks are synced with NTP, in theory.

| File | What it is |
|---|---|
| `lb-1.log` | the load balancer: one line per POST /orders, with the status and which host answered |
| `orders-1.log` | orderd on orders-1 |
| `orders-2.log` | orderd on orders-2 |
