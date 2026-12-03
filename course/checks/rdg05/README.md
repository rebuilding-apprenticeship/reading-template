# RDG-05 checks

Run with `python run.py check RDG-05`. These checks look at the shape of `REVIEW.md` and `REVIEW-NOTES.md`.

| Check | What it verifies |
|---|---|
| `test_review_has_every_part` | REVIEW.md has Verdict and Comments; REVIEW-NOTES.md has How I approached it, What I ran or checked, and What I didn't review; your own words under each |
| `test_one_verdict` | the Verdict line names exactly one of Approve, Request changes, Comment |
| `test_enough_comments` | at least three rows in the Comments table with Location, Severity and Comment filled |
| `test_locations_exist` | every Location is a `file:line` or `file:first-last` that exists in `head/`, or in `base/` if it starts with `base/` |
| `test_severities_and_verification` | every Severity is `blocking`, `should-fix` or `nit`, and every blocking and should-fix comment has "How I'd verify" filled |
| `test_review_touches_the_change` | at least one comment is on a file listed in `pr.patch` |
| `test_blocking_review_does_not_approve` | a review with a blocking comment doesn't say Approve |

**Cannot judge:** whether your comments find the real problems (the PR has some, and some things that look like problems but aren't), whether your severities are right, whether your verification method would work, whether the author would know exactly what to do, comment quality and tone. Your reviewer replies to your comments in the pull request.
