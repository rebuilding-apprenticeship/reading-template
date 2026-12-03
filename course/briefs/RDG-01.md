# RDG-01 · Explain a function

**AI policy: OFF** · ~2 hours · Competencies: C2 reading & explanation, C6 communication

## Why no tools here

The smallest unit of reading is a function you did not write. Start there, with no distractions, and practise saying *exactly* what it does: not what its name says it does, not what you'd expect, but what the code does on every input. An agent will happily summarise the function for you. That summary is often right and occasionally wrong in the one place that matters. You are learning to be the person who knows which.

Nobody checks whether you used AI. If you do, the only person who loses is you: the predictions are the exercise, and a prediction you didn't make yourself teaches you nothing.

## Brief

Here are three functions, each in the language you choose:

1. an LRU cache's `get`/`put` pair;
2. a tokeniser for a config format;
3. a retry helper with backoff.

For each, write:

- **One sentence**: what it does.
- **Contract**: inputs, outputs, side effects, errors, and what the caller must guarantee.
- **Three inputs** chosen to show its behaviour at its edges, with your predicted output for each. Then run them through the scratch harness and record what actually happened.
- **One surprise**: something it does that its name or docstring doesn't tell you.

Use passes 1, 3 and 4 of the reading protocol (Orient, State, Failure points & assumptions). `course/READING-TEMPLATE.md` describes all five passes; the per-function template has the ones this exercise needs.

Read the code, not just the comments. Comments can be wrong.

## Material

Choose a variant: `python run.py start RDG-01 --variant py` (or `VARIANT=ts`). Both variants have the same three functions with the same behaviour.

| | Python (`RDG-01/py/`) | TypeScript (`RDG-01/ts/`) |
|---|---|---|
| LRU cache | `lru_cache.py` | `lruCache.ts` |
| Retry helper | `retry.py` | `retry.ts` |
| Config tokeniser | `config_tokenizer.py` | `configTokenizer.ts` |
| Your cases | `scratch/cases_lru.py`, `cases_retry.py`, `cases_tokenizer.py` | `scratch/cases_lru.ts`, `cases_retry.ts`, `cases_tokenizer.ts` |
| Test doubles | `scratch/fakes.py` | `scratch/fakes.ts` |

Python needs 3.12+. TypeScript needs Node 22+ (the harness runs `.ts` files directly with `--experimental-strip-types`; nothing to install).

`python run.py start` creates `RDG-01/READING-lru.md`, `READING-retry.md` and `READING-tokenizer.md` from `RDG-01/READING-function-template.md`.

## How to work: predict, commit, then run

1. Read the function. Fill in every section of its READING file except the Actual and Right? columns.
2. Write your three cases in `scratch/cases_<name>`. Each case is a function with no arguments that returns something worth seeing. Its name goes in the Case column of your Predictions table, exactly. The `example…` case shows the format; it doesn't count.
3. **Commit** the READING file and the cases file. That commit is your prediction, on the record.
4. Run the harness: `python run.py run RDG-01 lru` (or `retry`, `tokenizer`). It prints each case's result and appends it to `RDG-01/runs/<name>.txt`, along with the commit you ran at.
5. Fill in Actual and Right?. Where you were wrong, say what you had assumed. Commit again, including `RDG-01/runs/`.

Running the harness before you commit doesn't stop you, but the run log records it and your reviewer sees it. A wrong prediction honestly recorded is worth more than a right one made after the fact.

## Deliverables

- `RDG-01/READING-lru.md`, `READING-retry.md`, `READING-tokenizer.md`, each with predictions committed before the harness ran (a separate commit)
- your cases in `RDG-01/<variant>/scratch/`
- `RDG-01/runs/*.txt`, written by the harness

## What the checks verify

Run `python run.py check RDG-01`. The checks:

1. find every section of the template in each READING file, with your own words under it;
2. find at least three predictions per function, each with an actual result;
3. find each predicted case in the harness log;
4. check that the harness run happened at a commit where those predictions were already written.

## What they can't judge

Whether your one-sentence summary is accurate and really one sentence, whether your contract is complete, whether your inputs sit at the edges or just look like they do, whether you marked your predictions honestly, and whether you found the thing the docstring doesn't say. That's the exercise. Your reviewer covers it in an async written review, with questions.

## Submitting

`python run.py submit RDG-01`. It also writes `RDG-01/PREDICTIONS-REPORT.md`, a predicted-vs-actual table for your reviewer. Then open the pull request it prints and mark RDG-01 submitted on the website. Submitting unlocks a short note about these functions.
