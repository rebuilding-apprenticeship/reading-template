"""RDG-08 · Legacy and obfuscated code.

What these checks verify:
  1. READING.md has every section (Rules, Near-duplicates, Magic numbers, The most dangerous comment,
     Refactoring plan, I don't understand yet), with your own words in each.
  2. The rule table has at least 12 rules, each with a When and a Then.
  3. The near-duplicates table has at least three rows, each with a file:line, how it differs, why,
     and bug or intended.
  4. The magic-number glossary has at least 10 rows, each with the number, a file:line and a name.
  5. The most dangerous comment is located with a file:line. The refactoring plan has at least three steps.
  6. Every file:line in READING.md exists in the variant you chose.
  7. The material is unchanged.
  8. Your characterisation cases (RDG-08/cases.json) are all recorded and pass on the code as shipped.
  9. They fail against at least 6 of 10 curator mutants: copies of the code, each with one rule changed.

What they cannot judge (your reviewer will): whether your rules are right and complete, the "why"
behind each duplicate, whether your names for the numbers are good, whether you found the most
dangerous comment, and whether the refactoring plan is ordered well.
"""

from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path

import pytest

from harness import markdown as md
from harness.repo import REPO
from rdg08 import mutants as mu

READING = REPO / "RDG-08" / "READING.md"
CASES = REPO / "RDG-08" / "cases.json"
TEMPLATE = (REPO / "RDG-08" / "READING-template.md").read_text(encoding="utf-8")
SECTIONS = {
    ("rule",): "Rules",
    ("near dup", "duplicate"): "Near-duplicates",
    ("magic",): "Magic numbers",
    ("dangerous",): "The most dangerous comment",
    ("refactor",): "Refactoring plan",
    ("dont understand", "understand"): "I don't understand yet",
}
MIN_RULES = 12
MIN_DUPLICATES = 3
MIN_NUMBERS = 10
MIN_STEPS = 3
MIN_KILLED = 6
CODE_REF = re.compile(r"`?([\w./-]+\.(?:py|ts)):(\d+)")


def _secs() -> list[md.Section]:
    if not READING.exists():
        pytest.fail("RDG-08/READING.md doesn't exist yet.\nFix: python run.py start RDG-08 --variant py (or ts) creates it from the template.", pytrace=False)
    return md.sections(READING.read_text(encoding="utf-8"))


def _section(keys: tuple[str, ...], name: str) -> md.Section:
    sec = md.find(_secs(), *keys)
    if sec is None:
        pytest.fail(f"RDG-08/READING.md has no '{name}' heading. Expected the headings from RDG-08/READING-template.md.", pytrace=False)
    return sec


def _rows(sec: md.Section) -> list[dict[str, str]]:
    return [r for r in md.table(sec) if any(md.filled(v) for v in r.values())]


def _col(row: dict[str, str], *starts: str) -> str:
    for k, v in row.items():
        if any(k.startswith(s) for s in starts):
            return v
    return ""


def test_reading_has_every_section():
    secs = _secs()
    tmpl = md.sections(TEMPLATE)
    missing = [name for keys, name in SECTIONS.items() if md.find(secs, *keys) is None]
    assert not missing, (
        f"RDG-08/READING.md has no heading for: {', '.join(missing)}.\n"
        "Expected the headings from RDG-08/READING-template.md (wording can vary a little)."
    )
    empty = []
    for keys, name in SECTIONS.items():
        t = md.find(tmpl, *keys)
        if not md.own_words(md.find(secs, *keys), t.text if t else ""):
            empty.append(name)
    assert not empty, (
        f"RDG-08/READING.md still has nothing of yours under: {', '.join(empty)}.\n"
        "Expected your own words under each heading, not the template's … placeholders."
    )


def test_rule_table():
    rows = _rows(_section(("rule",), "Rules"))
    full = [r for r in rows if md.filled(_col(r, "when")) and md.filled(_col(r, "then"))]
    assert len(full) >= MIN_RULES, (
        f"The rule table under 'Rules' has {len(full)} complete rule(s); expected at least {MIN_RULES}.\n"
        "A complete row fills When (the condition) and Then (what happens to the invoice). "
        "billing_calc has many more rules than that: plans, cycles, usage, add-ons, discounts, tax, runs."
    )


def test_near_duplicates_explained():
    rows = _rows(_section(("near dup", "duplicate"), "Near-duplicates"))
    problems = []
    for i, r in enumerate(rows, 1):
        for col, label in (("how", "How it differs"), ("why", "Why I think it exists"), ("bug", "Bug or intended?")):
            if not md.filled(_col(r, col)):
                problems.append(f"row {i}: '{label}' is empty")
        if not CODE_REF.search(" ".join(r.values())):
            problems.append(f"row {i}: no file:line for the function")
    assert len(rows) >= MIN_DUPLICATES, (
        f"The near-duplicates table has {len(rows)} row(s); expected {MIN_DUPLICATES}, one per near-duplicate function."
    )
    assert not problems, "The near-duplicates table isn't complete yet:\n  " + "\n  ".join(problems)


def test_magic_number_glossary():
    rows = _rows(_section(("magic",), "Magic numbers"))
    full = [r for r in rows if re.search(r"\d", _col(r, "number")) and CODE_REF.search(_col(r, "where"))
            and md.filled(_col(r, "name"))]
    assert len(full) >= MIN_NUMBERS, (
        f"The magic-number glossary has {len(full)} complete row(s); expected at least {MIN_NUMBERS}.\n"
        "A complete row has the number, Where (a file:line) and the Name you'd give it."
    )


def test_dangerous_comment_located():
    sec = _section(("dangerous",), "The most dangerous comment")
    assert CODE_REF.search(sec.text), (
        "'The most dangerous comment' has no file:line. Expected Where: <file>:<line> of the comment."
    )


def test_refactoring_plan_has_steps():
    items = md.list_items(_section(("refactor",), "Refactoring plan"))
    assert len(items) >= MIN_STEPS, (
        f"The refactoring plan has {len(items)} step(s); expected at least {MIN_STEPS}, numbered in the order you'd do them."
    )


def test_code_references_exist(rdg08_variant):
    text = md.strip_comments(READING.read_text(encoding="utf-8")) if READING.exists() else ""
    root = mu.material(rdg08_variant)
    bad = []
    for path, line in sorted(set(CODE_REF.findall(text))):
        found = next((c for c in [root / path, root / Path(path).name] if c.is_file()), None)
        if found is None:
            bad.append(f"{path}:{line} (no such file in RDG-08/{rdg08_variant}/)")
        elif not 1 <= int(line) <= len(found.read_text(encoding="utf-8").splitlines()):
            bad.append(f"{path}:{line} (that file has {len(found.read_text(encoding='utf-8').splitlines())} lines)")
    assert not bad, "These references in RDG-08/READING.md don't point at code you were given:\n  " + "\n  ".join(bad)


def test_material_unchanged(rdg08_variant):
    changed = mu.changed_files(rdg08_variant)
    assert not changed, (
        f"You changed the material: {', '.join(f'RDG-08/{rdg08_variant}/{f}' for f in changed)}.\n"
        "Characterisation pins down the code as it is, so these checks need it unchanged. "
        f"Restore it (git checkout main -- RDG-08/{rdg08_variant}/) and keep experiments in a copy."
    )


def _cases() -> list:
    if not CASES.exists():
        pytest.fail("RDG-08/cases.json doesn't exist yet.\nFix: python run.py start RDG-08 --variant py (or ts) creates it.", pytrace=False)
    try:
        cases = json.loads(CASES.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        pytest.fail(f"RDG-08/cases.json isn't valid JSON: {e}", pytrace=False)
    if not isinstance(cases, list) or not cases:
        pytest.fail("RDG-08/cases.json should be a non-empty JSON list of cases: {\"name\", \"input\", \"expected\"}.", pytrace=False)
    return cases


def _tail(out: str, n: int = 15) -> str:
    return "\n    ".join(out.splitlines()[-n:]) or "(no output)"


def test_cases_pass_on_the_code(rdg08_variant):
    cases = _cases()
    unrecorded = [str(c.get("name") or f"case {i}") for i, c in enumerate(cases, 1)
                  if not isinstance(c, dict) or c.get("expected") is None]
    assert not unrecorded, (
        f"{len(unrecorded)} case(s) in RDG-08/cases.json have no expected output yet: {', '.join(unrecorded[:5])}"
        + (" …" if len(unrecorded) > 5 else "")
        + "\nFix: python run.py run RDG-08 record, then read what it recorded."
    )
    with tempfile.TemporaryDirectory() as tmp:
        root = mu.copy_material(rdg08_variant, Path(tmp))
        code, out = mu.check(rdg08_variant, root, CASES)
    assert code == 0, (
        "Your characterisation cases don't all pass on the code as shipped. They should: they pin down what it does now.\n"
        "Run python run.py run RDG-08 check to see each difference. "
        "If you edited an expected output by hand, set it to null and record it again.\n"
        f"    End of the output:\n    {_tail(out)}"
    )


def test_cases_kill_the_mutants(rdg08_variant):
    _cases()
    if mu.changed_files(rdg08_variant):
        pytest.fail("The material has changed (see test_material_unchanged), so the mutants can't be applied.", pytrace=False)
    killed = 0
    ms = mu.mutants(rdg08_variant)
    with tempfile.TemporaryDirectory() as tmp:
        base = mu.copy_material(rdg08_variant, Path(tmp) / "base")
        code, out = mu.check(rdg08_variant, base, CASES)
        if code != 0:
            pytest.fail("Your cases don't pass on the code as shipped (see test_cases_pass_on_the_code), "
                        "so they can't be measured against the mutants yet.", pytrace=False)
        for m in ms:
            root = mu.copy_material(rdg08_variant, Path(tmp) / f"m{m['id']}")
            mu.apply(root, m)
            code, _ = mu.check(rdg08_variant, root, CASES)
            if code != 0:
                killed += 1
    assert killed >= MIN_KILLED, (
        f"Your cases fail against {killed} of {len(ms)} mutants; {len(ms) - killed} survived. Expected at least {MIN_KILLED} caught.\n"
        "Each mutant is a copy of billing_calc with one rule changed a little. A surviving mutant is a rule your cases "
        "don't pin down. Look at what your cases never exercise: boundaries (just below, at, just above a number), "
        "combinations, each cycle, each add-on, regions and VAT ids, and invoice runs of more than one invoice."
    )
