# RDG-11 · Reviewing an agent-built feature at scale

**AI policy: OFF** for you; the material is agent-generated · ~8 hours, of which 4 hours of reading · Competencies: C2 reading & explanation, C3 verification, C6 communication

## Why no tools here

At work you will not get a 350-line agent PR. You will get a large change across many files, touching code you didn't write, delivered at 4 p.m. with a request to review by tomorrow. You cannot read every line with equal care. The skill is to decide where to look: to triage, focus, and say clearly what you did and did not check.

Nobody checks whether you used AI. If you do, the only person who loses is you: you'd be asking the same kind of agent that wrote the PR to approve it.

## Brief

A coding agent was asked to add **multi-currency support** to Ledgerlite, a small ledger service (accounts, transfers, balances, idempotency keys, SQLite). It opened PR #318: about 950 lines of diff across 14 files, with a schema migration, a new money module, an exchange-rate provider with a cache, service and API changes, new tests and documentation. CI is green.

You are the required approver. You have a **4-hour reading budget**. Nobody times you: keep to it honestly, and stop early if you're done.

1. **Before reading any code**, write a review plan: which files you will read closely, which you will skim, and which you will skip, and why. You may read `PR.md` and the list of changed files, nothing else. **Commit the plan on its own.**
2. Review. Write line comments, labelled `blocking`, `should-fix` or `nit` as in RDG-05. For every blocking comment, say how you would verify it.
3. Write a summary for the author and the approver: your verdict; what you checked thoroughly; what you checked lightly; what you did not check; the top risks.
4. After you submit, the curator's issue list is revealed. Write a short retrospective in `RDG-11/RETRO.md` (the template is `RETRO-template.md`): was your plan right? What did you miss, and was it in a file you read or one you skipped? Push it to the same pull request.

You may run both sides' test suites, write your own tests on a scratch copy, and run anything you like. The CI result is part of the PR's claims, not a verdict.

## Material

Choose a variant: `python run.py start RDG-11 --variant py` (or `VARIANT=ts`). The two variants are the same service and the same PR, written for each language.

| | Python (`RDG-11/py/`) | TypeScript (`RDG-11/ts/`) |
|---|---|---|
| The PR: title, description, CI status | `PR.md` | `PR.md` |
| The diff | `pr.patch` | `pr.patch` |
| Ledgerlite before the PR | `base/` | `base/` |
| Ledgerlite after the PR | `head/` | `head/` |

- `python run.py run RDG-11 head` runs the head's test suite (`SIDE=base` for the base).
- `git diff --no-index --stat RDG-11/py/base RDG-11/py/head` lists the changed files, if you prefer that to reading `pr.patch` headers.

## Deliverables

- `RDG-11/REVIEW-PLAN.md` (created by `python run.py start`): **What I know before reading**, a **Plan** table (file or group, close / skim / skip, why) covering every changed file, and a **Time budget**. Committed before your review.
- `RDG-11/REVIEW.md` (created by `python run.py start`): a **Summary** (Verdict, Checked thoroughly, Checked lightly, Not checked, Top risks) and a **Comments** table (location as `file:line` in `head/`, label, comment, how I'd verify)
- after submitting: `RDG-11/RETRO.md`

Don't change the material.

## What the checks verify

Run `python run.py check RDG-11`. The checks:

1. find every part of the plan, with at least one file to read closely, one to skim and one to skip, each with a reason, and every file the PR changes covered by a row;
2. if this is a git repository, confirm the plan was committed no later than your first commit with review comments;
3. find every part of the summary in your own words, and one verdict (a review with a blocking comment doesn't approve);
4. find at least five comments, each with a `file:line` that exists, a label and a comment, with a way to verify every blocking one, and at least one on a file the PR changes.

`python run.py submit` also writes `RDG-11/REVIEW-REPORT.md` for your reviewer: when the plan and the review were committed, and which of your comments land on a curator issue. It isn't a score.

## What they can't judge

Whether your triage was good, whether your comments find the real problems, whether your labels are right, whether your verification would work, and whether your summary tells the truth about what you covered. Your reviewer replies to your review, then talks it through with you in a 25-minute explain-back on your plan and your retrospective.

## Submitting

`python run.py submit RDG-11`, then open the pull request it prints and mark RDG-11 submitted on the website. Submitting unlocks the curator's issue list. Then write `RETRO.md` and push it.
