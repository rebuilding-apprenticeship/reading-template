# Reading: tracker — <the request I traced>

<!-- RDG-04 uses all five passes, plus a sequence diagram and your "most likely bug".
     Replace every … with your words. Give code as file:line (for example tracker/web/routing.py:57),
     with the path from your variant's folder. Write it all BEFORE you run python run.py run RDG-04. -->

## Endpoint
<!-- Copy one of the three from the brief, exactly. -->
Endpoint: …

## 1. Orient
Purpose (before): …
Purpose (after): …
Entry points: …
Boundaries: …

## 2. Data flow — <the request I traced>
<!-- Every hop, in order: the framework, each middleware, the router, decorators, the handler, the
     service, each repository call with the SQL it sends, and anything that happens after the response.
     One numbered item per hop, each with a file:line. -->
1. `path/file.ext:42` — receives …, shape: …
2. …

## Sequence diagram
<!-- Mermaid (sequenceDiagram) or ASCII, inside a code block. One arrow per message. -->
```
…
```

## 3. State
| State | Written by | Read by | Protected by | Lifetime |
|---|---|---|---|---|

## 4. Failure points & assumptions
| Location | What can fail / what is assumed | What the code does | Risk (L/M/H) |
|---|---|---|---|

## 5. What I'd test
| Test | Level | Catches |
|---|---|---|

## Most likely bug
<!-- The one place on this path where you think a bug is most likely, with file:line, and why.
     Then: how you would check it. -->
…

## After running it
<!-- Fill this in AFTER python run.py run RDG-04 …: what the run confirmed, and what it showed
     that your trace missed or got wrong. Don't rewrite the trace above; say what changed here. -->
…

## I don't understand yet
- …
