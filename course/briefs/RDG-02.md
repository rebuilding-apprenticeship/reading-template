# RDG-02 · Reading tests to infer intended behaviour

**AI policy: OFF** · ~3 hours · Competencies: C2 reading & explanation, C3 verification

## Why no tools here

Tests are the closest thing most codebases have to a specification. Reading them tells you what the authors *meant*, and the gaps between the tests tell you what nobody decided. Agents generate many tests. Being able to say what a suite does and does not pin down is how you judge them.

Nobody checks whether you used AI. If you do, the only person who loses is you: an agent asked "what does this suite specify" will read the implementation too if it can, and you'll never learn to see a gap.

## Brief

You are given the test suite (57 tests) for a rate-limiting library. **Don't read the implementation yet.**

1. From the tests alone, write the library's specification: its public API, and its behaviour, including edge cases, in plain sentences. Mark each behaviour as *tested* (name the test) or *inferred*.
2. List five behaviours the tests do **not** pin down: places where two reasonable implementations would both pass. For each, describe the two implementations.
3. Write two new tests that close the most important gaps. Say why you chose those two.
4. **Then** open the implementation. Was your specification right? Record where it differed.

Read the assertions, not the test names. A name says what the author meant to test; the assertion says what they did test.

## Material

Choose a variant: `python run.py start RDG-02 --variant py` (or `VARIANT=ts`). Both suites test the same library with the same cases.

| | Python (`RDG-02/py/`) | TypeScript (`RDG-02/ts/`) |
|---|---|---|
| The suite | `tests/test_ratelimit.py`, `tests/conftest.py` | `tests/rateLimiter.test.ts`, `tests/helpers.ts` |
| Your tests | `tests/test_gaps.py` (you create it) | `tests/gaps.test.ts` (you create it) |
| The implementation | `impl/`, **not until step 4** | `impl/`, **not until step 4** |

Run the suite with `python run.py run RDG-02`.

**Python idioms you'll meet.** *Fixtures*: a test that takes a parameter named `clock` or `make_limiter` gets the object built by the function of that name in `conftest.py`; each test gets a fresh one. *Parametrisation*: `@pytest.mark.parametrize("rate, cost, expected", [...])` runs the test once per tuple, so one function can be five tests.

**TypeScript idioms you'll meet.** The suite uses Node's built-in test runner (`node:test`). *Fake timers*: `mock.timers.enable({ apis: ["Date"], now })` (in `helpers.ts`'s `freezeTime`) freezes `Date.now()`, and `mock.timers.tick(ms)` moves it forward; nothing really waits. The limiter reads `Date.now()` unless you pass a `now` option. *Table-driven tests*: a `for` loop over an array of cases, calling `it(...)` once per case.

Both suites import the library through a small indirection (`conftest.py`'s path setup, or `tests/subject.ts`) so the checks can run your tests against other builds. Leave it as it is.

**The honour system.** `impl/` sits in the repository because the tests need it to run. Don't open it, or `impl/alternatives.json`, until you've committed steps 1–3. Reading it first turns this into a different, easier exercise.

## Deliverables

- `RDG-02/SPEC.md` (created by `python run.py start` from `RDG-02/SPEC-template.md`), with sections API, Behaviour, Gaps, New tests, and Spec vs reality (step 4)
- your two tests in `tests/test_gaps.py` or `tests/gaps.test.ts`. Each one says which gap it closes: `test_gap2_…` or `"gap 2: …"` in its name (Python may put it in the docstring instead)
- commit steps 1–3 before step 4, so your reviewer can see the spec as it was before you read the code

## What the checks verify

Run `python run.py check RDG-02`. The checks:

1. find each part of SPEC.md, with your own words in it, and at least five gaps;
2. confirm the given tests are unchanged and still pass;
3. run your new tests against the implementation: there must be at least two, and they must pass;
4. check each new test names a gap from your list;
5. run your new tests against several **alternative builds**. Each one passes the whole given suite but decides an untested behaviour differently. Each of your tests must fail against at least one of them; a test that passes against all of them doesn't pin down anything the suite didn't already.

## What they can't judge

Whether your spec is accurate, whether you told "tested" from "inferred" correctly, whether your five gaps are the ones that matter and your two-implementation examples hold up, whether your two tests are the right two, and what you learned in step 4. Your reviewer covers these in an async review and a 15-minute explain-back on the gap list. If you're sure a test closes a real gap that no alternative build covers, say so in your pull request.

## Submitting

`python run.py submit RDG-02`, then open the pull request it prints and mark RDG-02 submitted on the website.
