"""RDG-05 · Reading a diff: a simulated PR review.

What these checks verify (structure only):
  1. REVIEW.md has a Verdict and a Comments table; REVIEW-NOTES.md has its three sections. Your own words.
  2. Exactly one verdict: Approve, Request changes, or Comment.
  3. At least three comments, each with a location, a severity and a comment.
  4. Every location is a file:line (or range) that exists in head/ (or base/, when you say so).
  5. Every severity is blocking, should-fix or nit; every blocking and should-fix says how you'd verify it.
  6. At least one comment is on a file the PR changes; a review with a blocking comment doesn't approve.

What they cannot judge (your reviewer will): whether you found the real problems, your severities,
whether your verification would work, whether the author could act on your comments, and your tone.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from harness import markdown as md
from harness.repo import REPO

DIR = REPO / "RDG-05"
REVIEW, NOTES = DIR / "REVIEW.md", DIR / "REVIEW-NOTES.md"
VERDICTS = {"approve": "Approve", "request changes": "Request changes", "comment": "Comment"}
SEVERITIES = ("blocking", "should-fix", "nit")
MIN_COMMENTS = 3
LOCATION = re.compile(r"((?:[\w.-]+/)*[\w.-]+\.(?:py|ts|sql|json)):(\d+)(?:\s*[-–]\s*(\d+))?")
NOTE_PARTS = {("approached",): "How I approached it", ("ran", "checked"): "What I ran or checked",
              ("didnt review", "didn t review", "not review"): "What I didn't review, and why"}


def _read(path: Path) -> str:
    if not path.exists():
        pytest.fail(f"RDG-05/{path.name} doesn't exist yet.\nFix: python run.py start RDG-05 --variant py (or ts) creates it from its template.", pytrace=False)
    return path.read_text(encoding="utf-8")


def _template(name: str) -> str:
    return (DIR / name).read_text(encoding="utf-8")


def _section(text: str, *keys: str) -> md.Section | None:
    return md.find(md.sections(text), *keys)


def _comments() -> list[dict[str, str]]:
    sec = _section(_read(REVIEW), "comments")
    if sec is None:
        pytest.fail("RDG-05/REVIEW.md has no Comments heading. Expected '## Comments' with the table from the template.", pytrace=False)
    rows = [r for r in md.table(sec) if any(md.filled(v) for k, v in r.items() if k not in ("", "#"))]
    return rows


def _col(row: dict[str, str], name: str) -> str:
    for k, v in row.items():
        if md.norm(name) in k:
            return v.strip()
    return ""


def _verdicts() -> list[str]:
    sec = _section(_read(REVIEW), "verdict")
    if sec is None:
        return []
    line = next((l for l in sec.lines if re.match(r"\s*[*_]*verdict[*_]*\s*:", l, re.I)), "")
    value = md.norm(line.split(":", 1)[1]) if ":" in line else ""
    return [name for key, name in VERDICTS.items() if re.search(rf"\b{key}\b", value)]


def _changed_files(variant: str) -> set[str]:
    patch = (DIR / variant / "pr.patch").read_text(encoding="utf-8")
    return set(re.findall(r"^diff --git a/(\S+) b/", patch, re.M))


def _resolve(variant: str, location: str) -> tuple[str | None, str | None]:
    """(path relative to the side's folder, problem) for one Location cell."""
    m = LOCATION.search(location)
    if not m:
        return None, f"'{location}' has no file:line"
    raw, first, last = m.group(1), int(m.group(2)), int(m.group(3) or m.group(2))
    rel = raw
    for prefix in ("RDG-05/", f"{variant}/"):
        rel = rel.removeprefix(prefix)
    side = "head"
    if rel.startswith(("base/", "head/")):
        side, rel = rel.split("/", 1)
    root = DIR / variant / side
    path = root / rel
    if not path.is_file():
        matches = [p for p in root.rglob(Path(rel).name) if str(p.relative_to(root)).endswith(rel) and "__pycache__" not in p.parts]
        if len(matches) != 1:
            return None, f"{raw}:{first} ({'no such file' if not matches else 'more than one file matches; give more of the path'} in {side}/)"
        path = matches[0]
    n = len(path.read_text(encoding="utf-8").splitlines())
    if first < 1 or last > n or last < first:
        return None, f"{raw}:{first} ({path.relative_to(root)} in {side}/ has {n} lines)"
    return str(path.relative_to(root)), None


def test_review_has_every_part():
    review, notes = _read(REVIEW), _read(NOTES)
    tmpl = md.sections(_template("REVIEW-template.md"))
    problems = []
    for keys, name in {("verdict",): "Verdict", ("comments",): "Comments"}.items():
        sec = md.find(md.sections(review), *keys)
        if sec is None:
            problems.append(f"REVIEW.md has no '{name}' heading")
        elif not md.own_words(sec, (md.find(tmpl, *keys) or md.Section(2, "")).text):
            problems.append(f"REVIEW.md has nothing of yours under '{name}'")
    ntmpl = md.sections(_template("REVIEW-NOTES-template.md"))
    for keys, name in NOTE_PARTS.items():
        sec = md.find(md.sections(notes), *keys)
        if sec is None:
            problems.append(f"REVIEW-NOTES.md has no '{name}' heading")
        elif not md.own_words(sec, (md.find(ntmpl, *keys) or md.Section(2, "")).text):
            problems.append(f"REVIEW-NOTES.md has nothing of yours under '{name}'")
    assert not problems, "\n".join(problems) + "\nExpected the headings from RDG-05/REVIEW-template.md and REVIEW-NOTES-template.md, with your words under each."


def test_one_verdict():
    found = _verdicts()
    assert len(found) == 1, (
        f"The Verdict section of RDG-05/REVIEW.md should give exactly one verdict ({'none found' if not found else 'found ' + ', '.join(found)}).\n"
        "Expected a line like  Verdict: Request changes  (or Approve, or Comment)."
    )


def test_enough_comments():
    rows = _comments()
    complete = [r for r in rows if md.filled(_col(r, "location")) and md.filled(_col(r, "severity")) and md.filled(_col(r, "comment"))]
    assert len(complete) >= MIN_COMMENTS, (
        f"The Comments table has {len(complete)} complete comment(s); expected at least {MIN_COMMENTS}.\n"
        "Expected one row per comment with Location, Severity and Comment filled."
    )


def test_locations_exist(rdg05_variant):
    bad = []
    for r in _comments():
        loc = _col(r, "location")
        if md.filled(loc):
            _, problem = _resolve(rdg05_variant, loc)
            if problem:
                bad.append(f"comment {_col(r, '#') or '?'}: {problem}")
    assert not bad, (
        f"These locations don't point at code in RDG-05/{rdg05_variant}/head/ (or base/):\n  " + "\n  ".join(bad)
        + "\nExpected file:line or file:first-last, with the path from head/ (e.g. tracker/api/comments.py:30); write base/ first for a deleted line."
    )


def test_severities_and_verification():
    bad_sev, no_verify = [], []
    for r in _comments():
        sev = md.norm(_col(r, "severity")).replace(" ", "-")
        n = _col(r, "#") or "?"
        if sev not in SEVERITIES:
            bad_sev.append(f"comment {n}: '{_col(r, 'severity')}'")
        elif sev != "nit" and not md.filled(_col(r, "verify")):
            no_verify.append(f"comment {n} ({sev})")
    assert not bad_sev, "These severities aren't one of blocking, should-fix, nit:\n  " + "\n  ".join(bad_sev)
    assert not no_verify, (
        "These comments don't say how you'd verify them:\n  " + "\n  ".join(no_verify)
        + "\nExpected, for every blocking and should-fix comment, the test, query or experiment that would show the problem."
    )


def test_review_touches_the_change(rdg05_variant):
    changed = _changed_files(rdg05_variant)
    on_change = [p for r in _comments() if md.filled(_col(r, "location"))
                 for p, problem in [_resolve(rdg05_variant, _col(r, "location"))] if p in changed]
    assert on_change, (
        "None of your comments is on a file the PR changes. Comments on code the PR didn't touch are welcome, "
        f"but a review needs at least one on the change itself.\nThe PR changes: {', '.join(sorted(changed))}."
    )


def test_blocking_review_does_not_approve():
    blocking = [r for r in _comments() if md.norm(_col(r, "severity")) == "blocking"]
    if blocking and _verdicts() == ["Approve"]:
        pytest.fail(
            f"The review approves the PR but has {len(blocking)} blocking comment(s).\n"
            "Expected: Request changes when something blocks the merge, or downgrade the comment if it doesn't.",
            pytrace=False,
        )
