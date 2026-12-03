# Reading (RDG)

Weeks 2–14. You read code you didn't write and say exactly what it does, where it can fail, and what you'd test. The track runs a few weeks behind Fundamentals, so what you read matches what you've just built: a cache after your key-value store, a durable queue's failures after your own write-ahead log.

This is one repository for the whole track. Each exercise is a branch that you open as a pull request for review. Most of the judging is done by a reviewer reading your write-up and asking you questions; the checks only confirm the shape of what you hand in.

## Setup (once)

**Use a codespace.** On your repository's GitHub page choose **Code → Codespaces → Create codespace on main**. It opens VS Code in your browser with everything installed: Python, Node 22, Go, Java, uv and the checks' tools. It works the same on any laptop. When it's ready, run `python run.py doctor` in its terminal to confirm. Codespaces stop after 30 idle minutes and keep your work; reopen yours from the same menu.

**Or work on your own machine** (macOS, Linux or Windows):

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and Python 3.11+. The checks are written in Python and uv installs everything they need.
   - **macOS:** `brew install uv python`
   - **Windows:** `choco install uv python` (in an administrator PowerShell), or the installers from each link
2. For the TypeScript variant, Node 22.13+ (RDG-04 and RDG-05 use Node's built-in `node:sqlite`): `brew install node` or `choco install nodejs`. The TypeScript material runs `.ts` files directly, so there's nothing to install with npm.
3. Run:

   ```
   python run.py setup
   python run.py doctor       # says exactly what's missing, if anything
   python run.py hooks        # optional: show the exercise's checks before each commit
   ```

On macOS, if `python` isn't found, use `python3`.

## Working on an exercise

Every exercise's material comes in two variants, `py/` and `ts/`, with the same behaviour. Choose one per exercise. RDG-09 is the exception: you read a language you don't use, `go` or `java`.

```
python run.py start RDG-01 --variant py   # creates branch rdg-01, records the variant, creates your deliverable files
python run.py run RDG-01 lru              # run the exercise's material (each brief says what this does)
python run.py check                       # run the checks of the exercise you're on
python run.py submit                      # commit, push, and print the pull-request link
```

## Where your work goes

| Yours to write and edit | |
|---|---|
| `RDG-01/READING-lru.md`, `RDG-02/SPEC.md` and the rest | your write-ups, in each exercise's folder. `python run.py start` creates them from the templates next to them |
| tests and scripts the brief asks for | in the exercise's material, where the brief says (RDG-03's reproduction scripts go in `RDG-03/py/repro/`, say) |

| Leave alone | |
|---|---|
| the rest of each `RDG-xx/` folder | the code you read and the templates. Read it; don't change it |
| `course/` | the programme's part: the briefs, the checks, and `READING-TEMPLATE.md`, the reading protocol every exercise uses. If something here looks wrong, ask; don't change it |
| `run.py`, `.programme/` | the commands, and what `python run.py update` uses |

`python run.py` on its own lists every command.

## Keeping up to date

Now and then the programme fixes a check or clarifies a brief. `python run.py doctor` tells you when there's something new, and `python run.py update` brings it in: it changes only files you haven't touched, commits the update on `main`, and merges it into the branch you're on. Your code and write-ups are never changed; if a file you've edited also changed in the programme, it's left alone and listed. `python run.py update --dry-run` shows what it would do.

## Exercises

| Week | Exercise | Brief |
|---|---|---|
| 2 | RDG-01 · Explain a function | [course/briefs/RDG-01.md](course/briefs/RDG-01.md) |
| 3 | RDG-02 · Reading tests to infer intended behaviour | [course/briefs/RDG-02.md](course/briefs/RDG-02.md) |
| 4 | RDG-03 · Reading logs and stack traces | [course/briefs/RDG-03.md](course/briefs/RDG-03.md) |
| 5 | RDG-04 · Tracing a request through an unfamiliar codebase | [course/briefs/RDG-04.md](course/briefs/RDG-04.md) |
| 6 | RDG-05 · Reading a diff: a simulated PR review | [course/briefs/RDG-05.md](course/briefs/RDG-05.md) |
| 7 | RDG-06 · Plausible but subtly wrong: reading agent-generated code | [course/briefs/RDG-06.md](course/briefs/RDG-06.md) |
| 8 | RDG-07 · Reading a concurrency-heavy module | [course/briefs/RDG-07.md](course/briefs/RDG-07.md) |
| 9 | RDG-08 · Legacy and obfuscated code | [course/briefs/RDG-08.md](course/briefs/RDG-08.md) |
| 10 | RDG-09 · Reading in an unfamiliar language | [course/briefs/RDG-09.md](course/briefs/RDG-09.md) |
| 11 | RDG-10 · Explain it to a PM | [course/briefs/RDG-10.md](course/briefs/RDG-10.md) |
| 12–13 | RDG-11 · Reviewing an agent-built feature at scale | [course/briefs/RDG-11.md](course/briefs/RDG-11.md) |
| 14 | RDG-12 ★ · Live explain-back on an unseen codebase (gate) | [course/briefs/RDG-12.md](course/briefs/RDG-12.md) |

RDG-12 is the track's gate: a live session on a codebase you haven't seen. It isn't in this repository; `RDG-12/PREPARATION.md` says how to get ready.

## The rules, briefly

- **AI is off for reading and explaining.** Nobody checks. The track exists to make you the person who can tell whether an agent's summary of some code is right, and using an agent here skips exactly that.
- **Some material is closed until you've done a step.** RDG-02's implementation sits in `impl/` because its tests need it. Don't open it until the brief says. Notes on planted bugs and incident write-ups are revealed on the website after you mark an exercise submitted.
- **The checks are the floor, not the grade.** Each brief says what the checks can't judge. Your reviewer covers it.
- **Don't edit `course/` or the material.** If you think a check is wrong, say so in your pull request, or use **Flag** on the exercise page of the website.
