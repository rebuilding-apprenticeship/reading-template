# RDG-06 · Plausible but subtly wrong: reading agent-generated code

**AI policy: OFF** for you; the material is agent-generated · ~4 hours · Competencies: C2 reading & explanation, C1 mental models, C3 verification

## Why no tools here

Agent-written code is a new genre with its own reading challenges. It is fluent, consistently styled, well commented and confidently named: all the signals that, in human code, suggest care. Its defects are not those of a tired human. They are plausible defaults: a timeout that isn't propagated, a retry that isn't idempotent, an error swallowed with a log line, a lock on writes but not reads. You need to learn to read *past* the fluency.

Nobody checks whether you used AI. If you do, the only person who loses is you: the agent that reviews this code is the same kind of agent that wrote it.

## Brief

An agent was given this ticket:

> *Add a background job that syncs customer records from the CRM API every 5 minutes, with retries and rate limiting. Must not create duplicates.*

It produced the code in `RDG-06/<variant>/crmsync/` (about 400 lines across six files) and the tests next to it. The tests pass.

1. Do the full reading protocol (`course/READING-TEMPLATE.md`): orient, follow the data, find the state, find the failure points, what you'd test.
2. List every way the code does **not** meet the ticket, or meets it only on the happy path.
3. For each issue, rate its severity (high, medium or low) and write the test that would expose it. Write real tests for your **top three** at least. They should fail against this code: that is the point.
4. Answer: if this had been merged, what is the first thing that would have gone wrong in production, and when?

Read the code, not the comments. A comment says what the author meant; the code says what happens. The ticket and the CRM's API notes are the specification. Where the code and the notes disagree, the notes win.

## Material

Choose a variant: `python run.py start RDG-06 --variant py` (or `VARIANT=ts`). The two variants are the same job written for each language, with the same behaviour.

| | Python (`RDG-06/py/`) | TypeScript (`RDG-06/ts/`) |
|---|---|---|
| The ticket, the CRM's API notes, and what each file is | `README.md` | `README.md` |
| The generated code | `crmsync/` | `crmsync/` |
| The generated tests | `tests/test_sync.py`, `tests/conftest.py` | `tests/sync.test.ts`, `tests/helpers.ts` |
| A fake CRM, with latency, 429s, 5xx and shifting pages (not generated) | `sandbox/fake_crm.py` | `sandbox/fakeCrm.ts` |
| Your tests | `tests/test_issues.py` (you create it) | `tests/issues.test.ts` (you create it) |

Run the tests, yours included, with `python run.py run RDG-06`. The README shows how to use the fake CRM in a test. Running the code, adding print statements on a scratch branch, and changing the fake's behaviour from your tests are all allowed and encouraged. Agents are not.

## Deliverables

- `RDG-06/READING.md` (created by `python run.py start`), with the five passes, an **Issues** table (number, issue, where as `file:line`, severity, a concrete scenario, the test), a **First production failure** section, and your "I don't understand yet" list
- your tests in `tests/test_issues.py` or `tests/issues.test.ts`, at least three, each naming the issue it exposes: `test_issue2_…` or `"issue 2: …"` (Python may put it in the docstring instead)

Don't change the generated code, the fake or the given tests. Your tests should fail against the code as it is.

## What the checks verify

Run `python run.py check RDG-06`. The checks:

1. find each part of READING.md with your own words in it;
2. find at least three issues in the table, each with a `file:line` that exists, a severity, a scenario and a test;
3. confirm the generated code, the fake and the given tests are unchanged, and the given tests pass;
4. find at least three tests in your file, each naming an issue from your table;
5. run your tests against the generated code, where each must **fail**, and against a **corrected build** of it, where each must **pass**. A test that fails against both is flagged as probably wrong: it tests something the ticket doesn't ask for, or it has a bug of its own.

The corrected build ships inside `course/checks/rdg06/`, encoded so you don't read it by accident. Don't decode it before you submit; it is the answer.

## What they can't judge

Whether your issue list is complete, whether your severities and scenarios are right, whether you found the issues that need two runs or two instances to appear, and whether your production-failure prediction is specific and plausible. Your reviewer covers these in a 20-minute explain-back. If you're sure a test exposes a real issue the corrected build doesn't fix, say so in your pull request.

## Submitting

`python run.py submit RDG-06`, then open the pull request it prints and mark RDG-06 submitted on the website. Submitting unlocks the defect notes and how the code was produced.
