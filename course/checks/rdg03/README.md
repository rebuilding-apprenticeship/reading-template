# RDG-03 checks

Run with `python run.py check RDG-03`. These checks look at the shape of `INCIDENTS.md` and run your reproduction.

| Check | What it verifies |
|---|---|
| `test_incident_has_every_part` | Incidents A, B and C each have Timeline, Failing line and state, Root cause, and The log line that should have existed, with your own words under each |
| `test_timeline_has_timestamps` | each timeline has at least three lines with a time in them |
| `test_root_cause_names_a_component` | each root cause names a part of the system (spool, catalog, worker, payments, store, config, supervisor, …) |
| `test_failing_line_points_at_code` | each "failing line" section gives at least one `file:line`, and it exists in the code you were given |
| `test_reproduction_reproduces` | each script in `RDG-03/<variant>/repro/` (`incident_A`, `incident_B` or `incident_C`; at least one) runs within 2 minutes and its output or logs show that incident's failure signature |

Failure signatures: **A**, a `startup failed` line whose trace is a JSON parse error in the spool's restore; **B**, the `price_cents`/`priceCents` exception behind the 500; **C**, two `charge ok` lines for one order with different charge ids.

**Cannot judge:** whether your root cause is the cause or a symptom, whether the line you point at is the bug or only where it surfaced, whether your timeline is right (including whose clock each timestamp comes from), the difference between cause and trigger, and whether your log line would really have helped. That is the exercise, and your reviewer reads it.
