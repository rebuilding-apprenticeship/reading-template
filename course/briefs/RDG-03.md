# RDG-03 · Reading logs and stack traces

**AI policy: OFF** · ~3 hours · Competencies: C2 reading & explanation, C1 mental models

## Why no tools here

In production you meet code first through its failures. A log line or a stack trace is a kind of code to read, compressed and out of order, and turning it back into "this line, with this state, under this condition" is the core diagnostic skill. Agents will propose fixes for a stack trace instantly. You must be able to judge whether the agent has found the cause or only a symptom.

Nobody checks whether you used AI. If you do, the only person who loses is you: the next time a trace points at a line that isn't the bug, you won't know.

## Brief

A small order service, orderd, has had three production incidents. For each you are given several minutes of logs from one or more machines, any stack traces they contain, and the code at the deployed commit.

- **Incident A:** a crash loop on startup.
- **Incident B:** intermittent 500s under load, with an `AttributeError` (Python) or `TypeError` (TypeScript).
- **Incident C:** no errors at all, but orders were charged twice.

For each:

1. give the **timeline** from the logs;
2. point to the **line that failed** and the **state** that made it fail;
3. explain the **root cause**, not just the symptom;
4. say what **log line should have existed** to make this faster to diagnose.

Then write a **reproduction script** for at least one incident.

Some things to hold in mind. The line in the trace is where the failure surfaced, not necessarily where it was caused. Timestamps come from each machine's own clock. Not every error in a log has anything to do with the incident. And "add a null check" is not a root-cause fix.

## Material

Choose a variant: `python run.py start RDG-03 --variant py` (or `VARIANT=ts`). Both variants are the same service with the same three incidents; the logs were produced by running that variant's code.

| | Python (`RDG-03/py/`) | TypeScript (`RDG-03/ts/`) |
|---|---|---|
| The code at the deployed commit | `orderd/` | `orderd/` |
| What each file does, and how to read that language's traces | `README.md` | `README.md` |
| The incidents: logs, plus a `README.md` with what was reported | `incidents/A`, `B`, `C` | `incidents/A`, `B`, `C` |
| A local reproduction environment | `devkit/` | `devkit/` |

Start with the variant's `README.md`: it includes a one-paragraph guide to reading its trace format (Python tracebacks read bottom-up; Node traces read top-down and async ones can be truncated).

The logs are large. Use `grep`, `less`, `sort` and `awk` freely; that's reading, not cheating. Debuggers and running the service are allowed and encouraged. Agents are not.

**The devkit** runs the real orderd code on your laptop, in-process, on a simulated clock, with a fake database, payment gateway and catalog service you can make slow, flaky or wrong. Ten simulated minutes take a second or two. The variant's README shows how. Use it to confirm a hypothesis before you write it down.

## Deliverables

- `RDG-03/INCIDENTS.md` (created by `python run.py start`), with the four parts for each incident
- a reproduction script for at least one incident: `RDG-03/<variant>/repro/incident_A.py` (or `_B`, `_C`; `.ts` for TypeScript). Run it with `python run.py run RDG-03 A`. Write the devkit's logs to the directory in the `REPRO_OUT` environment variable (the README's example does)

## What the checks verify

Run `python run.py check RDG-03`. The checks:

1. find the four parts for each incident, with your own words in each;
2. find at least three timestamped events in each timeline;
3. find a named component of the system in each root cause;
4. check that each "failing line" gives a `file:line` that exists in the code;
5. run each reproduction script and look for that incident's failure signature in its output and logs: for A, the startup failure in the spool's restore; for B, the exception behind the 500; for C, two successful charges for one order.

## What they can't judge

Whether your root cause is the cause or a symptom, whether you separated the cause from the trigger, whether your timeline holds up when the clocks disagree, whether you found everything the incident affected, and whether your log line would really have helped. That's the exercise. Your reviewer reads it in an async written review.

## Submitting

`python run.py submit RDG-03`, then open the pull request it prints and mark RDG-03 submitted on the website. Submitting unlocks the incident write-ups.
