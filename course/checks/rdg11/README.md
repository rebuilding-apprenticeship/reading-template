# RDG-11 checks

Run with `python run.py check RDG-11`. These checks look at the shape of `REVIEW-PLAN.md` and `REVIEW.md`, and at the order of your commits.

| Check | What it verifies |
|---|---|
| `test_plan_has_every_part` | the plan has What I know before reading, Plan and Time budget, in your words |
| `test_plan_triages` | the Plan table has at least one close, one skim and one skip row, each with a reason |
| `test_plan_covers_every_changed_file` | every file `pr.patch` changes matches a row (a path, a folder or a glob) |
| `test_plan_committed_before_review` | in a git repository: the first commit with a filled plan is no later than the first commit with review comments. Skipped outside git, or before either is committed. A plan and review committed together pass: your reviewer sees the commit times in `REVIEW-REPORT.md` |
| `test_review_has_every_part` | the summary has Checked thoroughly, Checked lightly, Not checked, Top risks, and a Comments table, in your words |
| `test_one_verdict` | exactly one verdict: Approve, Request changes or Comment |
| `test_enough_comments` | at least five comments |
| `test_locations_exist` | every location is a `file:line` (or range) that exists in `head/`, or in `base/` when written `base/…` |
| `test_labels_and_verification` | each comment is labelled blocking, should-fix or nit and says something; every blocking comment says how you'd verify it |
| `test_review_touches_the_change` | at least one comment is on a file the PR changes |
| `test_blocking_review_does_not_approve` | a review with a blocking comment doesn't approve |

`python run.py submit` runs `report.py`, which writes `RDG-11/REVIEW-REPORT.md` for your reviewer: commit times for the plan and the review, and which comments land on a curator issue. The curator's list ships only as salted hashes of line ranges (`issues.json`), so the report can match without the list being readable. It isn't a score: a comment on the right line can still be wrong, and a real issue off the list is worth more than a match.

**Cannot judge:** whether your triage was good (whether the files you read closely were the risky ones), whether your comments find the real problems and are right, your labels, whether your verification would work, and whether the summary tells the truth about your coverage. Your reviewer covers these in the review and a 25-minute explain-back.
