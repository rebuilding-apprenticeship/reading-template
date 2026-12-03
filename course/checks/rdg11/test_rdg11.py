"""RDG-11 · Reviewing an agent-built feature at scale.

What these checks verify (structure, plus the order of your commits):
  1. REVIEW-PLAN.md says what you knew before reading, has a Plan table and a Time budget.
  2. The plan triages: at least one file to read closely, one to skim and one to skip, each with a reason.
  3. Every file the PR changes is covered by a row of the plan (a path, a folder or a glob).
  4. If this is a git repository: the plan was committed no later than the first commit with review comments.
  5. REVIEW.md has a verdict, Checked thoroughly, Checked lightly, Not checked and Top risks, in your words.
  6. At least five comments, each with a file:line that exists in head/ (or base/), a label
     (blocking, should-fix, nit) and a comment; every blocking comment says how you'd verify it.
  7. At least one comment is on a file the PR changes; a review with a blocking comment doesn't approve.

What they cannot judge (your reviewer will): whether your triage was good, whether your comments find
the real problems, your labels, whether your verification would work, and whether the summary tells the
truth about your coverage.
"""

from __future__ import annotations

import re

import pytest

from harness import markdown as md
from rdg11 import common as c

MIN_COMMENTS = 5
MIN_WHY_WORDS = 3
PLAN_PARTS = {("know before", "before reading"): "What I know before reading", ("plan",): "Plan",
              ("time budget", "budget"): "Time budget"}
SUMMARY_PARTS = {("thoroughly",): "Checked thoroughly", ("lightly",): "Checked lightly",
                 ("not checked",): "Not checked", ("top risk", "risks"): "Top risks", ("comments",): "Comments"}


def _read(path) -> str:
    if not path.exists():
        pytest.fail(f"RDG-11/{path.name} doesn't exist yet.\nFix: python run.py start RDG-11 --variant py (or ts) creates it from its template.",
                    pytrace=False)
    return path.read_text(encoding="utf-8")


def _missing_parts(text: str, template: str, parts: dict, name: str) -> list[str]:
    secs, tmpl = md.sections(text), md.sections(template)
    problems = []
    for keys, title in parts.items():
        sec = md.find(secs, *keys)
        if sec is None:
            problems.append(f"{name} has no '{title}' heading")
        elif not md.own_words(sec, (md.find(tmpl, *keys) or md.Section(2, "")).text):
            problems.append(f"{name} has nothing of yours under '{title}'")
    return problems


# --- the plan ---------------------------------------------------------------------------------------

def test_plan_has_every_part():
    problems = _missing_parts(_read(c.PLAN), c.PLAN_TEMPLATE.read_text(encoding="utf-8"), PLAN_PARTS, "REVIEW-PLAN.md")
    assert not problems, "\n".join(problems) + "\nExpected the headings from RDG-11/REVIEW-PLAN-template.md, with your words under each."


def test_plan_triages():
    rows = c.plan_rows(_read(c.PLAN))
    seen = {d: 0 for d in c.DECISIONS}
    bad = []
    for n, r in enumerate(rows, 1):
        d = c.decision(r)
        label = c.col(r, "file") or f"row {n}"
        if d is None:
            bad.append(f"{label}: Decision is '{c.col(r, 'decision')}', expected one of close, skim, skip")
            continue
        seen[d] += 1
        if len(re.findall(r"\w+", c.col(r, "why"))) < MIN_WHY_WORDS or not md.filled(c.col(r, "why")):
            bad.append(f"{label}: no reason (Why) given for '{d}'")
    assert not bad, "These rows of the Plan table aren't complete:\n  " + "\n  ".join(bad)
    empty = [d for d, k in seen.items() if k == 0]
    assert not empty, (
        f"The Plan has no row marked {', '.join(empty)}.\n"
        "Expected at least one file (or group) to read closely, one to skim and one to skip, each with why. "
        "With 4 hours for this PR, reading everything with the same care isn't a plan."
    )


def test_plan_covers_every_changed_file(rdg11_variant):
    cells = [c.col(r, "file") for r in c.plan_rows(_read(c.PLAN)) if c.decision(r)]
    uncovered = [f for f in c.changed_files(rdg11_variant) if not any(c.covers(cell, f) for cell in cells)]
    assert not uncovered, (
        "Your plan doesn't say what you'll do with these files the PR changes:\n  " + "\n  ".join(uncovered)
        + "\nExpected every changed file to be covered by a row: its path (ledgerlite/fx.py), a folder (tests/), "
        "or a glob (tests/test_*.py), with close, skim or skip. Skipping is a decision too; write it down."
    )


def test_plan_committed_before_review():
    order = c.history()
    if order is None:
        pytest.skip("This isn't a git repository (or has no commits), so the order of your commits can't be checked. "
                    "Your reviewer will ask when you wrote the plan.")
    if order.plan is None and order.review is None:
        pytest.skip("Neither a filled plan nor review comments are committed yet. Commit REVIEW-PLAN.md on its own "
                    "before you read any code; once you commit your review, this check confirms the order.")
    if order.review is not None and order.plan is None:
        pytest.fail(
            f"Your review comments are committed (commit {order.review[0][:8]}), but no commit has a filled REVIEW-PLAN.md.\n"
            "Expected: the plan committed first, before you read code; the review in later commits.",
            pytrace=False,
        )
    if order.review is not None and order.position[order.review[0]] < order.position[order.plan[0]]:
        pytest.fail(
            f"Review comments were committed (commit {order.review[0][:8]}, {order.review[1]}) before the plan "
            f"(commit {order.plan[0][:8]}, {order.plan[1]}).\n"
            "Expected: the plan committed before you read code; the review after it. Don't rewrite history to fix "
            "this: say what happened in your pull request.",
            pytrace=False,
        )


# --- the review -------------------------------------------------------------------------------------

def test_review_has_every_part():
    text = _read(c.REVIEW)
    problems = _missing_parts(text, c.REVIEW_TEMPLATE.read_text(encoding="utf-8"), SUMMARY_PARTS, "REVIEW.md")
    risks = md.find(md.sections(text), "top risk", "risks")
    if risks is not None and not md.list_items(risks):
        problems.append("REVIEW.md's 'Top risks' has no list items (one risk per item, most serious first)")
    assert not problems, "\n".join(problems) + "\nExpected the headings from RDG-11/REVIEW-template.md, with your words under each."


def test_one_verdict():
    found = c.verdicts(_read(c.REVIEW))
    assert len(found) == 1, (
        f"The Summary of RDG-11/REVIEW.md should give exactly one verdict ({'none found' if not found else 'found ' + ', '.join(found)}).\n"
        "Expected a line like  Verdict: Request changes  (or Approve, or Comment)."
    )


def test_enough_comments():
    rows = c.comments(_read(c.REVIEW))
    complete = [r for r in rows if all(md.filled(c.col(r, k)) for k in ("location", "label", "comment"))]
    assert len(complete) >= MIN_COMMENTS, (
        f"The Comments table has {len(complete)} complete comment(s); expected at least {MIN_COMMENTS}.\n"
        "Expected one row per comment with Location, Label and Comment filled."
    )


def test_locations_exist(rdg11_variant):
    bad = []
    for r in c.comments(_read(c.REVIEW)):
        loc = c.col(r, "location")
        if md.filled(loc):
            found = c.resolve(rdg11_variant, loc)
            if found.problem:
                bad.append(f"comment {c.col(r, '#') or '?'}: {found.problem}")
    assert not bad, (
        f"These locations don't point at code in RDG-11/{rdg11_variant}/head/ (or base/):\n  " + "\n  ".join(bad)
        + "\nExpected file:line or file:first-last, with the path from head/ (e.g. ledgerlite/fx.py:40); "
        "write base/ first for a line the PR deleted."
    )


def test_labels_and_verification():
    bad_label, no_verify = [], []
    for r in c.comments(_read(c.REVIEW)):
        label = md.norm(c.col(r, "label")).replace(" ", "-")
        n = c.col(r, "#") or "?"
        if label not in c.LABELS:
            bad_label.append(f"comment {n}: '{c.col(r, 'label')}'")
        elif label == "blocking" and not md.filled(c.col(r, "verify")):
            no_verify.append(f"comment {n}")
    assert not bad_label, "These labels aren't one of blocking, should-fix, nit:\n  " + "\n  ".join(bad_label)
    assert not no_verify, (
        "These blocking comments don't say how you'd verify them:\n  " + "\n  ".join(no_verify)
        + "\nExpected, for every blocking comment, the test, query or experiment that would show the problem."
    )


def test_review_touches_the_change(rdg11_variant):
    changed = set(c.changed_files(rdg11_variant))
    on_change = [loc.path for r in c.comments(_read(c.REVIEW)) if md.filled(c.col(r, "location"))
                 for loc in [c.resolve(rdg11_variant, c.col(r, "location"))] if loc.path in changed]
    assert on_change, (
        "None of your comments is on a file the PR changes. A review needs at least one on the change itself.\n"
        f"The PR changes: {', '.join(sorted(changed))}."
    )


def test_blocking_review_does_not_approve():
    text = _read(c.REVIEW)
    blocking = [r for r in c.comments(text) if md.norm(c.col(r, "label")) == "blocking"]
    if blocking and c.verdicts(text) == ["Approve"]:
        pytest.fail(
            f"The review approves the PR but has {len(blocking)} blocking comment(s).\n"
            "Expected: Request changes when something blocks the merge, or relabel the comment if it doesn't.",
            pytrace=False,
        )
