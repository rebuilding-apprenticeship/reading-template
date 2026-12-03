# RDG-08 · Legacy and obfuscated code

**AI policy: OFF** · ~5 hours · Competencies: C2 reading & explanation, C6 communication

## Why no tools here

Most code you inherit was not written to be read. Names lie, comments are stale, the same logic is copy-pasted with small differences, and the important behaviour hides in a branch that looks dead. You have to recover intent from behaviour. This is also how you will often read agent code that has been patched many times.

Nobody checks whether you used AI. If you do, the only person who loses is you: an agent will explain this code from its names and comments, and in this code the names and comments are what's wrong.

## Brief

You are given `billing_calc`, the pricing engine behind a company's monthly invoice run (about 470 lines of engine and rate tables in Python, 510 in TypeScript). It has been in production since 2016 and has had many owners. It has single-letter names, three near-duplicate functions, magic numbers, a function that is far too long, state that lives between invoices, dead branches (and one that only looks dead), and comments that are now wrong. There are no tests.

1. Write the **specification** of what it computes, as a table of rules: "when the plan is X and usage is over Y, then …". Run it with any input you like. Every rule should point at the evidence: a case and the line.
2. Pin the behaviour down as you go with **characterisation tests**: inputs whose current outputs you record, so that you can't claim a rule you haven't checked, and so that a later refactoring can prove it changed nothing. The harness records and checks them for you.
3. For each of the three **near-duplicates**, explain the difference, guess *why* it exists, and say whether you think the difference is a bug or intended, with your evidence.
4. Identify every **magic number** and give it a name.
5. Find the **comment that is most dangerously wrong**, and say why it's the most dangerous.
6. Propose (but don't do) a **refactoring plan**: what order, what tests first.

Read and run; don't refactor. Changing the code while you read it destroys the evidence.

## Material

Choose a variant: `python run.py start RDG-08 --variant py` (or `VARIANT=ts`). The two variants are the same engine with the same behaviour, written the way each language's legacy code tends to look.

| | Python (`RDG-08/py/`) | TypeScript (`RDG-08/ts/`) |
|---|---|---|
| What each file is, the input fields, and how the harness works | `README.md` | `README.md` |
| The engine | `billing_calc.py` | `billing_calc.ts` |
| The rate, tax and coupon tables | `legacy_rates.py` | `legacy_rates.ts` |
| The runner and the harness (not legacy code) | `run.py`, `characterise.py` | `run.ts`, `characterise.ts` |
| Example inputs (both variants) | `RDG-08/examples/` | `RDG-08/examples/` |

- `python run.py run RDG-08 examples/team-monthly.json` prints the invoice for one input. An input is one invoice, or a list of invoices calculated in order as one run.
- Your characterisation cases live in `RDG-08/cases.json` (created by `python run.py start`). Add a case with `"expected": null`, then `python run.py run RDG-08 record` fills in what the code does now, and `python run.py run RDG-08 check` shows any case whose output differs, field by field.

Write scratch inputs anywhere you like. Debuggers and print statements on a scratch copy are fine. Agents are not.

## Deliverables

- `RDG-08/READING.md` (created by `python run.py start`): **Rules** (a table: When, Then, Evidence), **Near-duplicates**, **Magic numbers** (a glossary: number, where, name, meaning), **The most dangerous comment**, **Refactoring plan** (numbered steps), and **I don't understand yet**
- `RDG-08/cases.json`: your characterisation cases, all recorded

Don't change the code in `RDG-08/<variant>/`.

## What the checks verify

Run `python run.py check RDG-08`. The checks:

1. find every section of READING.md, with your own words in each;
2. find at least 12 rules, three near-duplicate rows with a `file:line` each, at least 10 magic numbers with a `file:line` and a name, a `file:line` for the dangerous comment, and at least three refactoring steps;
3. confirm every `file:line` exists in the variant you chose, and that the code is unchanged;
4. run your cases: each must have an expected output and pass on the code as shipped;
5. run your cases against **ten mutants** of the code, each a copy with one rule changed a little (a boundary moved, a branch dropped, a constant changed). Your cases must fail against at least **6 of 10**. A mutant your cases don't catch is a rule they don't pin down. The checks tell you how many survived, not which.

The mutants ship inside `course/checks/rdg08/`, encoded so you don't read them by accident. Don't decode them before you submit.

## What they can't judge

Whether your rules are right and complete (your reviewer compares the table with the curator's list), whether you told the intended quirks from the bugs with evidence, whether your names for the numbers say what they mean, whether you found the most dangerous comment, and whether your refactoring plan is in a safe order. Your reviewer covers these in an async written review.

## Submitting

`python run.py submit RDG-08`, then open the pull request it prints and mark RDG-08 submitted on the website. Submitting unlocks the curator's rule list and notes on the near-duplicates.
