# tracker (TypeScript)

A small issue tracker for teams: projects, issues, comments, and notifications for the people watching an issue. This is the service's repository as its team works on it, version 1.4.2. It has no third-party dependencies: the web layer in `tracker/web/` is the team's own, and storage is SQLite through Node's built-in `node:sqlite` (Node 22.13 or newer).

```
tracker/
  app.ts  config.ts  logs.ts  main.ts
  web/        request/response types, routing, middleware, the HTTP server adapter
  api/        HTTP handlers and the decorators they use
  services/   business rules: comments, issues, events, transactions
  db/         schema, repositories, demo data
  jobs/       background work
scripts/tryRequest.ts     send one request to a fresh server and show what ran
tests/                   end-to-end tests
```

## Running it

```
node --experimental-strip-types tracker/main.ts serve --port 8080 --db /tmp/tracker.db --seed
curl -s -H 'Authorization: Bearer tok-bob' localhost:8080/projects/WEB/issues
```

The demo data has two projects (`WEB`, `OPS`) and five people, each with a token `tok-<name>`: alice, bob, carol, dana, erin.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `TRACKER_DB` | `tracker.db` | SQLite file |
| `TRACKER_MIDDLEWARE` | `requestId,errors,auth,jsonBody` | middleware, outermost first |
| `TRACKER_MODERATION` | `off` | `links`: hold comments that contain a URL for a maintainer. A project's own setting wins |
| `TRACKER_POLL_SECONDS` | `5` | how often background work looks for something to do, at the latest |
| `TRACKER_MAX_COMMENT` | `10000` | longest comment, in characters |
| `TRACKER_SQL_LOG`, `TRACKER_TRACE` | off | log every SQL statement; log each layer a request passes through |

## API

| Request | Who may | Notes |
|---|---|---|
| `GET /projects/{key}/issues?status=open&limit=25&cursor=N` | viewer | one page of issues by number; `next_cursor` for the next page |
| `PATCH /projects/{key}/issues/{number}` with `{"status": "closed"}` | member | `open` or `closed` |
| `POST /projects/{key}/issues/{number}/comments` with `{"body": "…"}` | member | 201, or 202 if held for moderation. Send `Idempotency-Key` to make a retry safe |
| `GET /projects/{key}/issues/{number}/comments` | viewer | held comments only for maintainers |

Every request needs `Authorization: Bearer <token>`. Errors are `{"error": "…"}`.

## Tests

`python run.py run RDG-04 tests` from the repository root, or `node --experimental-strip-types --test 'tests/*.test.ts'` here.
