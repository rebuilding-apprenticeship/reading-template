# RDG-09 · Reading in an unfamiliar language

**AI policy: OFF** · ~4 hours · Competencies: C2 reading & explanation, C1 mental models

## Why no tools here

Your mental models (durability, concurrency, framing, transactions) are language-independent. This exercise tests whether they really are. You will read code in a language you don't know and find that most of what matters carries over. You will also learn which language-specific semantics you have to look up rather than assume.

Nobody checks whether you used AI. If you do, the only person who loses is you: an agent will translate the code into your language for you, and the one thing this exercise teaches, which assumptions don't survive the translation, goes with it.

## Brief

You are given a small write-ahead-log key-value store in a language you have not used. It is the same design you built in FND-04: length-prefixed records with a CRC32, replay that drops a torn tail and stops on corruption in the middle, and compaction into a snapshot and a new log segment. Someone else wrote it.

1. **Map** each part of it to the corresponding part of your own FND-04 code.
2. Find the **two places where its design differs** from yours, and judge which is better.
3. Find the **durability bug**. There is one: a write that was acknowledged can be gone after a power cut. Say where, give the scenario step by step, and the fix.
4. List every **language feature you had to look up**, and what you assumed before you did. Mark which assumptions were wrong.

Write "What I assumed" in the Looked-up table *before* you look the feature up. That column is the point of the exercise.

## Material

Read a language that isn't yours. Python learners read Go; TypeScript learners read Java. If you already know that one, take the other. `python run.py start RDG-09 --variant go` (or `VARIANT=java`).

| | Go (`RDG-09/go/`) | Java (`RDG-09/java/`) |
|---|---|---|
| Record format | `walkv/record.go` | `src/walkv/Record.java` |
| File-system interface, real disk | `walkv/fs.go` | `src/walkv/Disk.java`, `src/walkv/OsDisk.java` |
| The store: recovery, writes, compaction | `walkv/store.go` | `src/walkv/Store.java` |
| A pretend disk for crash tests | `sim/disk.go` | `src/walkv/sim/SimDisk.java` |
| Demo program | `cmd/demo/main.go` | `src/demo/Main.java` |
| Captured output | `expected-output/` | `expected-output/` |

Start with the variant's `README.md`. It has a one-page reading guide to that language: how errors work, how concurrency works, and what close, flush and sync mean. It's not a tutorial. For anything else, use the language's official documentation. You also need your own FND-04 repository open next to it.

- `python run.py run RDG-09 demo` runs the store on a real directory: writes, a restart, compaction, concurrent writers, a corrupt record in the middle, a torn record at the end.
- `python run.py run RDG-09 crash` runs it on the pretend disk, cuts the power at each step of a commit and of a compaction, recovers, and reports any acknowledged write that's gone. **Run it after you've written up the bug, not before** (and the same goes for `expected-output/crash.txt`). It's there to confirm what you found by reading.

Your codespace has Go 1.22+ and JDK 17+. On your own machine, install the one you need; if you'd rather not, read `expected-output/`: the output is the same on every run. You may change the code to test a fix, then run `crash` again; put it back before you submit, so your line numbers stay right.

Debuggers, print statements and your own scratch programs are allowed. Agents are not.

## Deliverables

- `RDG-09/READING.md` (created by `python run.py start`): the mapping table, the two design differences with your judgement, the durability bug (where, scenario, fix), the Looked-up table, and what you don't understand yet

## What the checks verify

Run `python run.py check RDG-09`. The checks look at the structure of your submission only:

1. every section of READING.md, with your own words in each;
2. at least six rows in the mapping table, each with a `file:line` in this code and the matching part of your FND-04;
3. at least one `file:line` in the durability bug section;
4. every `file:line` that names a `.go` or `.java` file exists in the variant you chose;
5. at least three rows in the Looked-up table.

## What they can't judge

Whether your mapping is right, whether your design judgements hold up, whether you found the real bug and your scenario could happen, and whether your fix is enough. Nor whether you wrote your assumptions before looking them up. That's the exercise. Your reviewer covers it in a 20-minute explain-back, ideally someone fluent in the language you read. Expect to be asked whether the bug could exist in your own language too.

## Submitting

`python run.py submit RDG-09`, then open the pull request it prints and mark RDG-09 submitted on the website. Submitting unlocks the write-up of the bug.
