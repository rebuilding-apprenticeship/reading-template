# Reading: <codebase or file>

<!-- The five-pass reading protocol. Every RDG exercise uses it; each brief says which passes
     it asks for. Rough time split: Orient 10%, Data flow 30%, State 20%, Failure points 25%,
     What I'd test 15%. -->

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

## I don't understand yet
- …
