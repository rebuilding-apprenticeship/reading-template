"""Scratch harness: run your edge-case inputs and record what actually happened.

    python3 scratch/run.py lru         (from RDG-01/py/, or from the repo root: python run.py run RDG-01 lru)

It runs every function in CASES from scratch/cases_<name>.py, prints each result,
and writes the same lines to RDG-01/runs/<name>.txt with the commit you ran at.
Commit your predictions BEFORE you run this: the checks look for that order.
"""

from __future__ import annotations

import datetime
import importlib
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VARIANT_DIR = HERE.parent
EXERCISE_DIR = VARIANT_DIR.parent
NAMES = ("lru", "retry", "tokenizer")


def git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=EXERCISE_DIR, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def describe(fn) -> str:
    try:
        return "-> " + repr(fn())
    except Exception as exc:  # we want to see every failure, whatever its type
        return f"raised {type(exc).__name__}: {exc}"


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in NAMES:
        print(f"usage: python3 scratch/run.py {'|'.join(NAMES)}")
        return 2
    name = sys.argv[1]
    sys.path[:0] = [str(VARIANT_DIR), str(HERE)]
    cases = importlib.import_module(f"cases_{name}").CASES

    reading = f"READING-{name}.md"
    commit = git("rev-parse", "--short", "HEAD") or "none"
    dirty = "yes" if git("status", "--porcelain", "--", reading) else "no"
    if dirty == "yes":
        print(f"Warning: {reading} has changes that aren't committed. The brief asks you to commit your")
        print("predictions before running. This run is recorded with uncommitted=yes.\n")

    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines = [f"# run {stamp} variant=py function={name} commit={commit} uncommitted={dirty}"]
    for fn in cases:
        lines.append(f"case {fn.__name__} {describe(fn)}")
    print("\n".join(lines[1:]))

    out = EXERCISE_DIR / "runs" / f"{name}.txt"
    out.parent.mkdir(exist_ok=True)
    with out.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"\nRecorded in RDG-01/runs/{name}.txt. Now fill in the Actual column of {reading}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
