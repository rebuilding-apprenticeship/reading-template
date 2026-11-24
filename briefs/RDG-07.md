# RDG-07 · Reading a concurrency-heavy module

**AI policy: OFF** · ~5 hours · Competencies: C2 reading & explanation, C1 mental models

## Why no tools here

Concurrent code is where reading and running diverge most: you can run it a thousand times without seeing the bug. Reading is the only reliable defence. You have now written races by hand (FND-06). This exercise asks you to find one in serious code written by someone else, with locks, events, await points, and comments explaining why it's safe.

Nobody checks whether you used AI. If you do, the only person who loses is you: an agent will happily tell you a pool is thread-safe because its comments say so, and you will be the one on call.

## Brief

You are given the connection pool from a service's database layer (about 380 lines in Python, 350 in TypeScript, plus a fake driver): acquire with timeout, release with a session reset, direct hand-off to waiting callers, health checks, max lifetime, idle eviction and a background reaper. Its tests pass.

1. Do the full reading protocol in `RDG-07/READING.md`. **Pass 3 is the heart of this exercise**: list every piece of shared state and, for every read and write of it, what protects it. Use the table.
2. State the **invariants** the pool maintains (for example "`size` never exceeds `max_size`", or "every connection the pool owns is idle, in use, or being handed over"). For each, argue that the code preserves it, or show an interleaving where it doesn't.
3. One race exists in this code. (We know of exactly one; there may be more.) Find it, and give the **interleaving**: numbered steps, each naming who acts (T1, T2, the reaper…) and the `file:line`. Say what goes wrong for the service, and how you'd fix it.

Some things to hold in mind. Not every read without the lock is a bug, and not every comment that explains why something is safe is right. Code after a `with self._lock:` block, or after an `await`, runs in a different world from the code before it. Ask "what if the other thread is *here*?" at every one of those points.

## Material

Choose a variant: `python run.py start RDG-07 --variant py` (or `VARIANT=ts`). Both are the same pool with the same behaviour. Python uses threads; TypeScript uses async functions, where the interleavings happen at `await`s and timer callbacks.

| | Python (`RDG-07/py/`) | TypeScript (`RDG-07/ts/`) |
|---|---|---|
| The pool | `pool/pool.py` | `pool/pool.ts` |
| The fake driver | `pool/fakedb.py` | `pool/fakedb.ts` |
| The tests | `tests/test_pool.py` | `tests/pool.test.ts` |
| The stress run | `stress.py` | `stress.ts` |

Start with the variant's `README.md`: it has a short guide to that language's concurrency primitives as this code uses them.

- `python run.py run RDG-07` runs the tests.
- `python run.py run RDG-07 stress` runs the stress script: many workers, a small pool, short timeouts, for a few seconds, then it checks the pool's bookkeeping. **Run it after you've written up the race, not before.** It's there to confirm a hypothesis, not to find one. It may or may not show anything on a given run.
- Optionally, write a **demonstration**: `RDG-07/<variant>/demo/race_demo.py` (or `.ts`) that sets up your interleaving on purpose and exits 1 if the bug showed. `python run.py run RDG-07 demo` runs it. The variant's README says how.

Debuggers, print statements and your own scratch scripts are allowed. Agents are not.

## Deliverables

- `RDG-07/READING.md` (created by `python run.py start`), with every section: the protocol passes, a shared-state table, the invariants, and the race (interleaving, what goes wrong, fix)
- optionally, `RDG-07/<variant>/demo/race_demo.py` or `.ts`

## What the checks verify

Run `python run.py check RDG-07`. The checks:

1. find every section of READING.md, with your own words in each;
2. find at least five rows in the shared-state table, each saying what it is, who writes it, who reads it, and what protects it;
3. find at least three invariants;
4. find an interleaving of at least three numbered steps, naming at least two actors, with at least one `file:line` that exists in the code;
5. if you wrote a demonstration: run it against this code until it shows the bug (it must, within ten runs), and against a fixed build of the pool five times (it must never fail there). A demonstration that fails against the fixed build is showing something other than the race.

## What they can't judge

Whether your state table is complete and right, whether your invariant arguments hold, whether your interleaving is the real race (and is possible), and whether your fix fixes it without breaking something else. That's the exercise. Your reviewer covers it in a 25-minute explain-back: they will pick one invariant and ask you to defend it line by line.

## Submitting

`python run.py submit RDG-07`, then open the pull request it prints and mark RDG-07 submitted on the website. Submitting unlocks the write-up of the race.
