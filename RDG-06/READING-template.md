# Reading: crmsync (agent-generated)

<!-- The five-pass protocol, plus the brief's issues table and production prediction.
     Replace every … with your words. Give file:line for code (e.g. crmsync/sync.py:42). -->

## 1. Orient
Purpose (before): …
Purpose (after): …
Entry points: …
Boundaries: …

## 2. Data flow — <the input I followed>
1. `path/file.ext:42` — receives …, shape: …
2. …

## 3. State
| State | Written by | Read by | Protected by | Lifetime |
|---|---|---|---|---|

## 4. Failure points & assumptions
| Location | What can fail / what is assumed | What the code does | Risk (L/M/H) |
|---|---|---|---|

## 5. What I'd test
| Test | Level | Catches |
|---|---|---|

## Issues
<!-- Every way the code does not meet the ticket, or meets it only on the happy path.
     #: a number your tests refer to ("issue 2"). Where: file:line. Severity: high, medium or low.
     Scenario: a concrete situation in which it goes wrong. Test: the name of your test, or how you'd test it. -->
| # | Issue | Where | Severity | Scenario | Test |
|---|---|---|---|---|---|

## First production failure
<!-- If this had been merged, what would go wrong first, when, and how would anyone notice? -->
…

## I don't understand yet
- …
