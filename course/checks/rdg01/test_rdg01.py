"""RDG-01 · Explain a function.

What these checks verify (structure only):
  1. A READING file per function, with every section the brief asks for, in your own words.
  2. At least three predictions per function (cases other than the example), each with an actual result.
  3. Each predicted case was run through the scratch harness (it's in RDG-01/runs/<fn>.txt).
  4. The predictions were committed BEFORE the harness ran: the run records the commit, and at that
     commit your READING file already had the predictions.

What they cannot judge (your reviewer will): whether your sentence and contract are accurate, whether
your cases really probe the edges, whether "Right?" is honest, and the quality of the surprise.
"""

from __future__ import annotations

import pytest

from harness import markdown as md
from harness.repo import REPO, git
from rdg01.common import FUNCTIONS, SECTIONS, TEMPLATE, committed_reading, predictions, reading_path, runs

FNS = list(FUNCTIONS)
MIN_PREDICTIONS = 3


def _text(fn: str) -> str:
    path = reading_path(fn)
    if not path.exists():
        pytest.fail(
            f"RDG-01/READING-{fn}.md doesn't exist yet. Expected one READING file per function.\n"
            "Fix: python run.py start RDG-01 --variant py (or ts) creates all three from the template.",
            pytrace=False,
        )
    return path.read_text(encoding="utf-8")


def test_variant_chosen(rdg01_variant):
    assert (REPO / "RDG-01" / rdg01_variant).is_dir()


@pytest.mark.parametrize("fn", FNS)
def test_reading_has_every_section(fn):
    text = _text(fn)
    secs = md.sections(text)
    template_secs = md.sections(TEMPLATE)
    missing, empty = [], []
    for keys, name in SECTIONS.items():
        sec = md.find(secs, *keys)
        if sec is None:
            missing.append(name)
            continue
        if "prediction" in keys:
            continue  # checked by test_predictions_made_and_run
        tmpl = md.find(template_secs, *keys)
        if not md.own_words(sec, tmpl.text if tmpl else ""):
            empty.append(name)
    assert not missing, (
        f"RDG-01/READING-{fn}.md has no heading for: {', '.join(missing)}.\n"
        "Expected the headings from RDG-01/READING-function-template.md (wording can vary a little)."
    )
    assert not empty, (
        f"RDG-01/READING-{fn}.md still has nothing of yours under: {', '.join(empty)}.\n"
        "Expected your own words under each heading, not the template's … placeholders."
    )


@pytest.mark.parametrize("fn", FNS)
def test_predictions_made_and_run(fn):
    rows = predictions(_text(fn))
    assert len(rows) >= MIN_PREDICTIONS, (
        f"The Predictions table in RDG-01/READING-{fn}.md has {len(rows)} case(s) of your own; "
        f"the brief asks for {MIN_PREDICTIONS}. (Cases named example… don't count.)\n"
        "Expected: one row per case, with Case matching a case name in your scratch/cases file."
    )
    no_prediction = [r["case"] for r in rows if not md.filled(r["predicted"])]
    assert not no_prediction, f"These cases in READING-{fn}.md have no prediction: {', '.join(no_prediction)}."
    no_actual = [r["case"] for r in rows if not md.filled(r["actual"])]
    assert not no_actual, (
        f"These cases in READING-{fn}.md have no Actual result yet: {', '.join(no_actual)}.\n"
        f"After committing your predictions, run  python run.py run RDG-01 {fn}  and copy what happened."
    )
    all_runs = runs(fn)
    assert all_runs, (
        f"RDG-01/runs/{fn}.txt doesn't exist, so the harness hasn't been run for {fn}.\n"
        f"Fix: commit your predictions, then  python run.py run RDG-01 {fn}  (it writes that file; commit it too)."
    )
    ran = set().union(*(r.results for r in all_runs))
    not_run = [r["case"] for r in rows if r["case"] not in ran]
    assert not not_run, (
        f"These cases from READING-{fn}.md never appear in RDG-01/runs/{fn}.txt: {', '.join(not_run)}.\n"
        "Expected: the Case column uses the exact function (or key) name from your cases file, and you ran it."
    )


@pytest.mark.parametrize("fn", FNS)
def test_predictions_committed_before_running(fn):
    rows = predictions(_text(fn))
    cases = {r["case"] for r in rows}
    if not cases:
        pytest.fail(f"No predictions in READING-{fn}.md yet (see test_predictions_made_and_run).", pytrace=False)
    if git("rev-parse", "--git-dir") is None:
        pytest.fail("This isn't a git repository, so the checks can't see the order of your commits.", pytrace=False)
    candidates = [r for r in runs(fn) if cases <= set(r.results)]
    if not candidates:
        pytest.fail(f"No harness run in RDG-01/runs/{fn}.txt includes all of: {', '.join(sorted(cases))}.", pytrace=False)
    problems = []
    for run in candidates:
        if run.uncommitted:
            problems.append(f"{run.header}\n    READING-{fn}.md had uncommitted changes when this ran.")
            continue
        before = committed_reading(run.commit, fn)
        if before is None:
            problems.append(f"{run.header}\n    commit {run.commit} doesn't have READING-{fn}.md (or isn't in this repository).")
            continue
        then = {r["case"]: r for r in predictions(before)}
        unpredicted = [c for c in sorted(cases) if c not in then or not md.filled(then[c]["predicted"])]
        if unpredicted:
            problems.append(f"{run.header}\n    at commit {run.commit} there was no prediction yet for: {', '.join(unpredicted)}")
            continue
        return  # this run happened after the predictions were committed
    pytest.fail(
        f"None of the harness runs for {fn} happened after your predictions were committed.\n"
        "Expected: commit READING-" + fn + ".md with Predicted filled in (Actual empty), then run the harness.\n"
        "What the checks found:\n  " + "\n  ".join(problems) + "\n"
        "If you ran it too early, that's worth saying in your pull request. Your reviewer sees this either way.",
        pytrace=False,
    )
