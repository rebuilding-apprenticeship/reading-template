# RDG-04 · Tracing a request through an unfamiliar codebase

**AI policy: OFF** · ~5 hours · Competencies: C2 reading & explanation, C1 mental models

## Why no tools here

Real code is not one function. It is a hundred files, three layers of indirection, dependency injection, middleware, and a framework calling your code rather than the other way round. Following one request through all of that is the basic act of understanding a codebase. It is also the first thing you will do on any new team, and the thing agents most often skip when they summarise ("the request is handled by the controller").

Nobody checks whether you used AI. If you do, the only person who loses is you: the summary you'd get is exactly the kind that skips the hops this exercise is about.

## Brief

You are given **tracker**, a small issue-tracking service (about 1,000 lines) that you've never seen. Choose **one** of these three requests:

| Endpoint | What it does |
|---|---|
| `POST /projects/{key}/issues/{number}/comments` | add a comment to an issue |
| `PATCH /projects/{key}/issues/{number}` | close (or reopen) an issue |
| `GET /projects/{key}/issues` | list a project's open issues, a page at a time |

1. Complete the full reading protocol for that request path.
2. Your Pass 2 call chain must include **every hop**: the framework handing over to the project's code, each middleware, the router, anything wrapped around the handler, the handler, the service, each repository call, **the SQL actually sent**, and any background work started by the request.
3. Draw the path as a **sequence diagram** (ASCII or Mermaid).
4. Identify the **one place** on this path where you think a bug is most likely, and explain why.

Some things to hold in mind. The framework here is small and in the repository (`tracker/web/`), but it is still a framework: find where it calls the project's code. The order things run in is not always the order they are written in. Configuration can change the path. And a response being sent is not the end of a request.

## Material

Choose a variant: `python run.py start RDG-04 --variant py` (or `VARIANT=ts`). Both variants are the same service with the same behaviour.

| | Python (`RDG-04/py/`) | TypeScript (`RDG-04/ts/`) |
|---|---|---|
| The service | `tracker/` | `tracker/` |
| Its README: layout, configuration, API | `README.md` | `README.md` |
| Its tests | `tests/` | `tests/` |
| Send one request and show what ran | `scripts/try_request.py` | `scripts/tryRequest.ts` |

The TypeScript variant uses Node's built-in `node:sqlite`, so it needs Node 22.13 or newer.

**Python idioms you'll meet.** *Decorators*: `@a` then `@b` above `def f` means `f = a(b(f))`, so the decorator nearest the function wraps it first and runs its code last. A decorator that registers something runs when the module is imported, not when the function is called. *Context managers*: `with db.transaction():` runs the code before the generator's `yield` on entry and the code after it on exit. *`threading.local()`*: each thread sees its own attributes on the same object.

**TypeScript idioms you'll meet.** *Wrapping instead of decorators*: `route("POST", path, requiresRole("member", idempotent(createComment)))` builds the handler inside out. A class can replace its own method in the constructor (`this.add = transactional(db, this.add.bind(this))`), so the method you read in the class body isn't the one callers get. *`AsyncLocalStorage`*: a value that follows a chain of async calls. Here it only labels log lines.

**Running it.** Read first, then run. Write your whole trace **before** you run anything, then confirm it:

```
python run.py run RDG-04 comment     # or close, or list
python run.py run RDG-04 tests       # the service's own tests
```

`python run.py run` starts a fresh server with demo data, sends the request, and prints each layer the request passed through, every SQL statement (with the thread or task that sent it), the response, and what changed in the database afterwards. Record what it confirmed, and what it showed that your trace missed, in the "After running it" section. Don't rewrite your trace to match: the gap between the two is what your reviewer wants to see. Debuggers, print statements and breakpoints are allowed and encouraged after you've written the trace. Agents are not.

## Deliverables

- `RDG-04/READING.md` (created by `python run.py start` from `RDG-04/READING-template.md`): the five passes, the sequence diagram, "Most likely bug", and "After running it". Give code as `file:line` with the path from your variant's folder, e.g. `tracker/web/routing.py:57`.

## What the checks verify

Run `python run.py check RDG-04`. The checks:

1. find every section, with your own words in it, and exactly one of the three endpoints named;
2. find at least 10 numbered hops in the call chain, each with a `file:line`;
3. check that every `file:line` exists in the code you were given;
4. compare your hops with a curator's reference path for that endpoint: at least 60% of your hops must point into a function on that path (any line of it counts, and other valid routes through the code are allowed), and together they must reach at least 40% of its hops;
5. find at least three SQL statements in the call chain;
6. find a sequence diagram with at least six messages, a "Most likely bug" that points at code, and at least three complete rows in each table.

`python run.py submit` also writes `RDG-04/TRACE-REPORT.md` for your reviewer: which of your hops are on the reference path, and the coverage percentage.

## What they can't judge

Whether each hop says the right thing about the data at that point, your state table and failure analysis, whether your diagram is right, whether you saw what the configuration changes, and whether your most likely bug is a good bet. Your reviewer covers these in a 20-minute explain-back: you walk them through the path with the editor shared.

## Submitting

`python run.py submit RDG-04`, then open the pull request it prints and mark RDG-04 submitted on the website. Submitting unlocks the curator's reference path.
