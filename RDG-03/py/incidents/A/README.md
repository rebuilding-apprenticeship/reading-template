# Incident A · crash loop after a deploy (2026-10-07)

**What was reported.** At about 09:12 UTC the deploy runner started rolling out orderd 2.8.1 to orders-1 (change CHG-2291: raise the default payments timeout from 20 s to 45 s). orders-1 never came back healthy. On-call rolled back to 2.8.0 at about 09:19 and it still didn't come up. At about 09:24 on-call, out of ideas, moved the spool file out of the data directory (it's here as `spool.jsonl.bad`) and orderd started. Orders were down for about twelve minutes.

**Open questions from the on-call note.** Was it the 2.8.1 change? Why didn't the rollback fix it? Is it safe to deploy 2.8.1 again?

| File | What it is |
|---|---|
| `orders-1.log` | orderd's own log on orders-1 |
| `supervisor.log` | the process supervisor on orders-1: what it started, stopped and killed |
| `deploy.log` | the deploy runner. It runs on a different machine (`deploy-runner-2`) |
| `spool.jsonl.bad` | the file on-call moved aside, exactly as it was |
