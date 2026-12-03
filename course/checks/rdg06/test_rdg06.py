"""RDG-06 · Plausible but subtly wrong: reading agent-generated code.

What these checks verify (structure, plus what can be run):
  1. READING.md has the protocol passes, an Issues table, a first-production-failure prediction and
     an "I don't understand yet" list, in your own words.
  2. The Issues table has at least three issues, each with a file:line that exists, a severity
     (high, medium or low), a scenario and a test.
  3. The generated code, the fake CRM and the given tests are unchanged, and the given tests pass.
  4. Your test file has at least three tests, each naming the issue it exposes ("issue 2").
  5. Each of your tests fails against the generated code, and passes against a corrected build.
     A test that fails against both is probably wrong (it tests something the ticket doesn't ask for,
     or it's broken).

What they cannot judge (your reviewer will): whether your issue list is complete, whether your
severities and scenarios are right, and whether your production-failure prediction is plausible.
"""

from __future__ import annotations

import hashlib
import json
import re
import tempfile
from pathlib import Path

import pytest

from harness import markdown as md
from harness.repo import REPO
from rdg06 import suite

READING = REPO / "RDG-06" / "READING.md"
TEMPLATE = (REPO / "RDG-06" / "READING-template.md").read_text(encoding="utf-8")
PARTS = {("orient",): "1. Orient", ("data flow",): "2. Data flow", ("state",): "3. State",
         ("failure",): "4. Failure points & assumptions", ("what id test", "what i d test"): "5. What I'd test",
         ("issues",): "Issues", ("first production", "production failure"): "First production failure",
         ("dont understand", "don t understand", "not understand"): "I don't understand yet"}
MIN_ISSUES = 3
MIN_TESTS = 3
SEVERITY = re.compile(r"\b(high|medium|med|low|critical|h|m|l)\b", re.I)
CODE_REF = re.compile(r"([\w./-]+\.(?:py|ts)):(\d+)")


def _sections():
    if not READING.exists():
        pytest.fail("RDG-06/READING.md doesn't exist yet.\nFix: python run.py start RDG-06 --variant py (or ts) creates it from the template.",
                    pytrace=False)
    return md.sections(READING.read_text(encoding="utf-8"))


def _issues() -> list[dict[str, str]]:
    sec = md.find(_sections(), "issues")
    if sec is None:
        pytest.fail("RDG-06/READING.md has no 'Issues' heading. Expected the heading and table from the template.", pytrace=False)
    rows = [r for r in md.table(sec) if any(md.filled(v) for v in r.values())]
    return rows


def _issue_numbers() -> set[int]:
    out = set()
    for r in _issues():
        m = re.search(r"\d+", r.get("", "") or r.get("#", "") or next(iter(r.values()), ""))
        if m:
            out.add(int(m.group()))
    return out


def _new_file(variant: str) -> Path:
    path = suite.material(variant) / suite.NEW[variant]
    if not path.exists():
        pytest.fail(
            f"Your tests aren't there yet. Expected them in RDG-06/{variant}/{suite.NEW[variant]}.\n"
            "Write one test per issue you want to prove, named for its issue (see the brief).",
            pytrace=False,
        )
    return path


def test_reading_has_every_part():
    secs = _sections()
    tmpl = md.sections(TEMPLATE)
    missing = [name for keys, name in PARTS.items() if md.find(secs, *keys) is None]
    assert not missing, (
        f"RDG-06/READING.md has no heading for: {', '.join(missing)}.\n"
        "Expected the headings from RDG-06/READING-template.md (wording can vary a little)."
    )
    empty = []
    for keys, name in PARTS.items():
        t = md.find(tmpl, *keys)
        if not md.own_words(md.find(secs, *keys), t.text if t else ""):
            empty.append(name)
    assert not empty, f"RDG-06/READING.md has nothing of yours yet under: {', '.join(empty)}."


def test_issues_table_is_complete(rdg06_variant):
    rows = _issues()
    assert len(rows) >= MIN_ISSUES, (
        f"The Issues table in RDG-06/READING.md has {len(rows)} issue(s); the brief asks for every issue you find, "
        f"and these checks expect at least {MIN_ISSUES}.\nExpected one row per issue: #, Issue, Where, Severity, Scenario, Test."
    )
    root = suite.material(rdg06_variant)
    problems = []
    for i, r in enumerate(rows, 1):
        label = f"row {i}"
        for col in ("issue", "scenario", "test"):
            if not md.filled(r.get(col, "")):
                problems.append(f"{label}: '{col.capitalize()}' is empty")
        if not SEVERITY.search(r.get("severity", "")):
            problems.append(f"{label}: Severity should be high, medium or low (got '{r.get('severity', '')}')")
        refs = CODE_REF.findall(r.get("where", ""))
        if not refs:
            problems.append(f"{label}: 'Where' has no file:line (e.g. crmsync/sync.{'py' if rdg06_variant == 'py' else 'ts'}:42)")
        for path, line in refs:
            f = next((c for c in [root / path, *root.rglob(Path(path).name)] if c.is_file()), None)
            if f is None:
                problems.append(f"{label}: {path} isn't a file in RDG-06/{rdg06_variant}/")
            elif not 1 <= int(line) <= len(f.read_text(encoding="utf-8").splitlines()):
                problems.append(f"{label}: {path}:{line} is past the end of the file")
    assert not problems, "The Issues table in RDG-06/READING.md isn't complete yet:\n  " + "\n  ".join(problems)


def test_material_unchanged_and_given_tests_pass(rdg06_variant):
    given = json.loads((suite.HERE / "given.json").read_text())[rdg06_variant]
    root = suite.material(rdg06_variant)
    changed = [p for p, h in given.items()
               if not (root / p).exists() or hashlib.sha256((root / p).read_bytes()).hexdigest() != h]
    assert not changed, (
        f"These files in RDG-06/{rdg06_variant}/ were changed: {', '.join(changed)}.\n"
        "The generated code, the fake CRM and the given tests must stay as they are, so your tests run against "
        "what the agent wrote. Restore them with: git checkout main -- RDG-06/" + rdg06_variant
    )
    r = suite.run(rdg06_variant, [suite.GIVEN_TESTS[rdg06_variant]])
    failed = [t for t, ok in r.passed.items() if not ok]
    assert r.passed and not failed, (
        f"The given tests should pass, and {'these fail: ' + ', '.join(failed) if failed else 'they did not run'}.\n"
        + r.output[-1500:]
    )


def test_tests_name_their_issue(rdg06_variant):
    _new_file(rdg06_variant)
    r = suite.run(rdg06_variant, [suite.NEW[rdg06_variant]])
    assert len(r.passed) >= MIN_TESTS, (
        f"RDG-06/{rdg06_variant}/{suite.NEW[rdg06_variant]} has {len(r.passed)} test(s) that ran; expected at least {MIN_TESTS}, "
        "one for each of your top three issues.\n" + ("Output:\n" + r.output[-1500:] if not r.passed else "")
    )
    known = _issue_numbers()
    problems = []
    for tid in r.passed:
        refs = suite.issue_refs(rdg06_variant, tid)
        if not refs:
            problems.append(f"{tid}: doesn't say which issue it exposes (put 'issue 2' in its name"
                            + (" or docstring)" if rdg06_variant == "py" else ")"))
        elif not set(refs) & known:
            problems.append(f"{tid}: names issue {refs[0]}, which isn't in your Issues table (it has {sorted(known) or 'none'})")
    assert not problems, "Each test should name an issue from your table:\n  " + "\n  ".join(problems)


def test_each_test_fails_on_the_generated_code_and_passes_when_fixed(rdg06_variant):
    _new_file(rdg06_variant)
    shipped = suite.run(rdg06_variant, [suite.NEW[rdg06_variant]])
    assert shipped.passed, f"Your tests didn't run. Output:\n{shipped.output[-1500:]}"
    with tempfile.TemporaryDirectory() as tmp:
        fixed = suite.run(rdg06_variant, [suite.NEW[rdg06_variant]], suite.corrected(rdg06_variant, Path(tmp)))
    problems = []
    for tid, ok in shipped.passed.items():
        ok_fixed = fixed.passed.get(tid)
        if ok and ok_fixed:
            problems.append(f"{tid}: passes against the generated code, so it doesn't expose anything.")
        elif not ok and ok_fixed is False:
            problems.append(f"{tid}: fails against the corrected build too, so it's probably wrong: it may test something "
                            "the ticket doesn't ask for, or have a bug of its own. Run it and read the failure.")
        elif ok and ok_fixed is False:
            problems.append(f"{tid}: passes against the generated code and fails against the corrected build. Check its assertion.")
        elif ok_fixed is None:
            problems.append(f"{tid}: didn't run against the corrected build.")
    assert not problems, (
        "Each of your tests should fail against the generated code and pass against a corrected build:\n  "
        + "\n  ".join(problems)
        + "\nIf you're sure a test exposes a real issue that the corrected build doesn't fix, say so in your pull request."
    )
