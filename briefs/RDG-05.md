# RDG-05 · Reading a diff: a simulated PR review

**AI policy: OFF** · ~3 hours · Competencies: C2 reading & explanation, C3 verification, C6 communication

## Why no tools here

At work you will read most code as a diff, without its context, and decide whether it should be merged. A diff is a special kind of reading: you have to rebuild the surrounding code in your head and ask what the change *doesn't* touch that it should have. This is the bridge from reading to verification.

Nobody checks whether you used AI. If you do, the only person who loses is you: an agent reviewing a diff reads the lines that changed, and this exercise is about the ones that didn't.

## Brief

A teammate has opened pull request **#142, "Add cursor pagination to the comments endpoint"**, against the tracker you traced in RDG-04. CI is green. You are the required approver.

1. Read the description, then the diff, then whatever of the surrounding code you need.
2. Leave **review comments**. Each one has a location, a severity (`blocking`, `should-fix` or `nit`), what you'd ask the author to do, and **how you would verify** the concern: the test, query or experiment that would show it.
3. Give a **summary verdict**: **Approve**, **Request changes** or **Comment**, with a few sentences a busy author could act on in five minutes.
4. Write short **review notes** for your reviewer: how you approached it, what you ran, and what you didn't review.

Some things to hold in mind. CI being green tells you the tests the author wrote pass. The description says what the author meant to do; the diff says what they did. Not everything that looks wrong is wrong, and a comment that asks for a change that isn't needed costs the author time too. Code the diff doesn't show is still part of the change.

## Material

Choose a variant: `python run.py start RDG-05 --variant py` (or `VARIANT=ts`). Both are the same PR in the same service.

| | Python (`RDG-05/py/`) | TypeScript (`RDG-05/ts/`) |
|---|---|---|
| The PR: title, description, CI status | `PR.md` | `PR.md` |
| The diff | `pr.patch` | `pr.patch` |
| The code before (`main`) and after (the PR branch) | `base/`, `head/` | `base/`, `head/` |

`base/` is exactly the RDG-04 code. Compare the two sides however you like (`diff -ru base head`, your editor's folder compare, or `git diff --no-index base head`). Run each side's tests with `python run.py run RDG-05 head` (or `SIDE=base`). You may add tests or scripts of your own in a scratch folder and run them against either side: that is how you check a concern before you write it down. Agents are not allowed.

## Deliverables

- `RDG-05/REVIEW.md` (created by `python run.py start`): a **Verdict** section (`Verdict: Request changes`, and a summary) and a **Comments** table: `#`, `Location`, `Severity`, `Comment`, `How I'd verify`. Give locations as `file:line` in `head/` (e.g. `tracker/api/comments.py:30`), or `base/…` for a line the PR deleted.
- `RDG-05/REVIEW-NOTES.md` (created by `python run.py start`): how you approached it, what you ran or checked, what you didn't review and why.

## What the checks verify

Run `python run.py check RDG-05`. The checks:

1. find the Verdict and Comments sections in REVIEW.md and the three sections of REVIEW-NOTES.md, with your own words in each;
2. find exactly one verdict: Approve, Request changes or Comment;
3. find at least three comments, each with a location, a severity and a comment;
4. check every location is a `file:line` (or range) that exists in `head/` (or in `base/`, if you wrote `base/` first);
5. check every severity is `blocking`, `should-fix` or `nit`, and every `blocking` and `should-fix` comment says how you'd verify it;
6. check at least one comment is on a file the PR changes, and that a review with a `blocking` comment doesn't approve.

## What they can't judge

Whether your comments find the real problems, whether your severities are right, whether your verification would work, whether the author would know exactly what to do, and your tone. Your reviewer replies to your comments in the pull request, as a senior on a real PR would, and asks follow-up questions rather than giving corrections.

## Submitting

`python run.py submit RDG-05`, then open the pull request it prints and mark RDG-05 submitted on the website. Submitting unlocks the curator's notes on the PR.
