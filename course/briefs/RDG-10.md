# RDG-10 · Explain it to a PM

**AI policy: OFF** · ~3 hours · Competencies: C6 communication, C2 reading & explanation

## Why no tools here

Understanding code is not finished until you can explain its consequences to someone who will make a decision based on what you say. Product managers, support leads and executives decide whether to ship, delay or roll back from engineers' explanations. Plain writing about technical risk is rare and valuable, and it is a test of whether you really understood.

Nobody checks whether you used AI. If you do, the only person who loses is you: an agent will write a fluent memo about code it hasn't run, and the PM will act on it.

## Brief

Brightbox, a small-team workspace product, is about to launch **switch plan anytime**: customers can move to another plan in the middle of a billing period, pay for the rest of the period at the new price, and get back the unused part of the old one. It has been in a beta with 140 customers for two weeks. The tests are green.

The product manager, Dana, has asked you a question (`RDG-10/QUESTION.md`): can it go to every customer on Monday, and if not, what is needed and how long will it take?

1. Read `RDG-10/SYSTEM.md` (how billing works) and `RDG-10/PERSONA.md` (who Dana is and what she knows).
2. Read the feature's code and work out what it does to customers' money. Run it. You have a script that runs one switch for a customer you describe and prints every charge and refund. Try the cases that the beta didn't.
3. Write a memo to Dana, at most **400 words**, who must decide this week. She is smart, busy and not an engineer. The memo must:
   - say in the first two sentences what the decision is and what you recommend;
   - explain the top two risks in terms of customers and money, not code;
   - say how confident you are, and what would change your mind;
   - propose a concrete next step, with an estimate.

No jargon unless you define it in the same sentence. No code, no file names, no names from the code.

Keep your working notes (what you ran, what you saw) wherever you like. Only the memo is assessed, but your reviewer may ask how you know something.

## Material

Choose a variant: `python run.py start RDG-10 --variant py` (or `VARIANT=ts`). Both are the same feature with the same behaviour. The background is the same for both.

| | Both variants | Python (`RDG-10/py/`) | TypeScript (`RDG-10/ts/`) |
|---|---|---|---|
| The question, the PM, the system | `QUESTION.md`, `PERSONA.md`, `SYSTEM.md` | | |
| What each file is, and how to run it | | `README.md` | `README.md` |
| The feature | | `planswitch/` | `planswitch/` |
| Its tests | | `tests/test_switch.py` | `tests/switch.test.ts` |
| Example scenarios | | `scenarios/` | `scenarios/` |

- `python run.py run RDG-10` runs the feature's tests.
- `python run.py run RDG-10 scenarios/monthly-upgrade.json` runs one switch and prints the charges, the refunds and what the customer paid in the end, in cents. Copy a scenario and change it to try your own case.

## Deliverables

- `RDG-10/MEMO.md` (created by `python run.py start`), with the four headings from the template, in order: **Decision and recommendation**, **The risks**, **How confident I am**, **Next step**

## What the checks verify

Run `python run.py check RDG-10`. The checks:

1. find the four headings, in order, with your own words under each;
2. count 150 to 400 words, not counting headings and the To, From and Date lines;
3. find no code: no code blocks, no `inline code`, no file names, no function calls, no `names_from_the_code`;
4. find at least two risks, and an estimate of time in the next step.

`python run.py submit` also writes `RDG-10/MEMO-REPORT.md` for your reviewer: a readability estimate, your first two sentences, and any words a non-engineer may not know. None of it is scored.

## What they can't judge

Anything that matters. Whether your recommendation is clear and right, whether you chose the risks that matter most to Dana, whether they are accurate, whether your confidence is honest, and whether she could act on the memo. Your reviewer reads it in an async review. Where possible they also ask a non-engineer to read it and say what you recommend, what the biggest risk is and what happens next, and compare that with what you meant.

## Submitting

`python run.py submit RDG-10`, then open the pull request it prints and mark RDG-10 submitted on the website. Submitting unlocks a note on what the code does to customers' money, and what a strong memo chose to say.
