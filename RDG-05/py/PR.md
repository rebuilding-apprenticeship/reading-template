# #142 · Add cursor pagination to the comments endpoint

| | |
|---|---|
| Author | priya-n |
| Branch | `priya/comments-pagination` → `main` |
| Reviewers | you (required approver) |
| CI | ✓ tests (19 passed) · ✓ lint |
| Changes | 5 files, +121 −9 |

## Description

Issues with long discussions make `GET /projects/{key}/issues/{number}/comments` slow: it returns every comment in one response. The biggest issue in production has about 1,400 comments and the mobile app times out loading it. This PR adds cursor pagination to that endpoint.

- New query parameters: `limit` (default 50), `order` (`asc` or `desc`, default `asc`), and `page_token`.
- The response is now `{"items": [...], "next": "<token>"}`. `next` is `null` on the last page; pass it back as `page_token` to get the following page.
- Page tokens are opaque (base64url JSON), so we can change what's in them later without breaking clients. Encoding and decoding live in the new `tracker/pagination.py`.
- Comments are now ordered by `id` instead of `created_at`. Ids only grow, and `created_at` has one-second resolution, so two comments in the same second used to come back in either order, which would make a cursor on `created_at` skip or repeat them.
- To know whether there is a next page without a `COUNT(*)`, we fetch `limit + 1` rows and drop the extra one.

This is backwards compatible: `items` is unchanged, and clients that don't pass `limit` get the first 50 comments, which covers almost every issue.

## Testing

New tests in `tests/test_comments_pagination.py` cover the first page, a page that holds everything, the default page size, `desc` order, a bad `order`, and a garbage token. The whole suite passes locally and in CI.

## Where to look

| | |
|---|---|
| The diff | `pr.patch` (as `git diff main...priya/comments-pagination` would show it) |
| The code before | `base/` (this is `main`: the tracker you traced in RDG-04) |
| The code after | `head/` (the PR branch) |
| Run the tests | `make run EX=RDG-05 SIDE=head` (or `SIDE=base`) |
