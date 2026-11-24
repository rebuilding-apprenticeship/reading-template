# Reading: the connection pool

<!-- RDG-07 uses the whole protocol. Pass 3 (State), the Invariants and the Race are the heart of it.
     Replace every … with your words. Give file:line for code (e.g. pool/pool.py:120). -->

## 1. Orient
Purpose (before): …
Purpose (after): …
Entry points: …
Boundaries: …

## 2. Data flow — one acquire() that has to wait, and the release() that serves it
1. `pool/…:…` — …
2. …

## 3. State
<!-- Every piece of shared state. For each, every place that writes it and every place that reads it,
     with file:line, and what protects each access (the lock, single-owner, an Event, "atomic step
     between awaits", nothing). One row per piece of state. -->
| State | Written by | Read by | Protected by | Lifetime |
|---|---|---|---|---|

## Invariants
<!-- One numbered item per invariant (e.g. "size never exceeds max_size"). Under each, argue that
     the code preserves it, line by line, or give an interleaving where it doesn't. -->
1. …

## The race
### Interleaving
<!-- Numbered steps. Name the actor in each step (T1, T2, the reaper, …) and give file:line. -->
1. …

### What goes wrong
…

### How I'd fix it
…

## 4. Failure points & assumptions
| Location | What can fail / what is assumed | What the code does | Risk (L/M/H) |
|---|---|---|---|

## 5. What I'd test
| Test | Level | Catches |
|---|---|---|

## I don't understand yet
- …
