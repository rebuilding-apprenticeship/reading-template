"""RDG-02 · Reading tests to infer intended behaviour.

What these checks verify (structure, plus what can be run):
  1. SPEC.md has API, Behaviour, Gaps (at least five), New tests and Spec vs reality, in your words.
  2. The given test suite is unchanged and still passes.
  3. Your new test file has at least two tests, and they pass against the real implementation.
  4. Each new test says which gap it closes ("gap 3" in its name, docstring or a comment above it).
  5. Each new test fails against at least one alternative build: an implementation that passes the
     whole given suite but decides an untested behaviour differently. That's what "closes a gap" means.

What they cannot judge (your reviewer will): whether your spec is accurate, whether your gaps are the
important ones, whether your two-implementation examples are right, and your spec-vs-reality notes.
"""

from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path

import pytest

from harness import markdown as md
from harness.repo import REPO
from rdg02 import suite

SPEC = REPO / "RDG-02" / "SPEC.md"
TEMPLATE = (REPO / "RDG-02" / "SPEC-template.md").read_text(encoding="utf-8")
PARTS = {("api",): "API", ("behaviour", "behavior"): "Behaviour", ("gap",): "Gaps",
         ("new test",): "New tests", ("vs reality", "versus reality", "reality"): "Spec vs reality"}
MIN_GAPS = 5
MIN_NEW_TESTS = 2


def _spec_sections():
    if not SPEC.exists():
        pytest.fail("RDG-02/SPEC.md doesn't exist yet.\nFix: python run.py start RDG-02 --variant py (or ts) creates it from the template.", pytrace=False)
    return md.sections(SPEC.read_text(encoding="utf-8"))


def _new_file(variant: str) -> Path:
    path = suite.material(variant) / suite.NEW[variant]
    if not path.exists():
        pytest.fail(
            f"Your new tests aren't there yet. Expected them in RDG-02/{variant}/{suite.NEW[variant]}.\n"
            "Write your two tests in that file (it's yours; the given tests stay as they are).",
            pytrace=False,
        )
    return path


def _new_results(variant: str, impl_dir: Path | None = None) -> suite.Result:
    return suite.run(variant, [suite.NEW[variant]], impl_dir)


def test_spec_has_every_part():
    secs = _spec_sections()
    tmpl = md.sections(TEMPLATE)
    missing = [name for keys, name in PARTS.items() if md.find(secs, *keys) is None]
    assert not missing, f"RDG-02/SPEC.md has no heading for: {', '.join(missing)}. Expected the headings from RDG-02/SPEC-template.md."
    empty = []
    for keys, name in PARTS.items():
        t = md.find(tmpl, *keys)
        if not md.own_words(md.find(secs, *keys), t.text if t else ""):
            empty.append(name)
    assert not empty, f"RDG-02/SPEC.md has nothing of yours yet under: {', '.join(empty)}."


def test_gap_list_has_five():
    gaps = md.find(_spec_sections(), "gap")
    items = md.list_items(gaps) if gaps else []
    assert len(items) >= MIN_GAPS, (
        f"The Gaps section of RDG-02/SPEC.md has {len(items)} list item(s) with content; the brief asks for {MIN_GAPS}.\n"
        "Expected a numbered list, one gap per item (a few words at least)."
    )


def test_given_suite_unchanged_and_passing(rdg02_variant):
    expected = json.loads((Path(__file__).parent / "given.json").read_text())[rdg02_variant]
    changed = [f for f, digest in expected.items()
               if hashlib.sha256((suite.material(rdg02_variant) / f).read_bytes()).hexdigest() != digest]
    assert not changed, (
        f"These given files in RDG-02/{rdg02_variant}/ have been changed: {', '.join(changed)}.\n"
        f"Expected: they stay exactly as shipped. Put your tests in {suite.NEW[rdg02_variant]}. (git diff shows what changed.)"
    )
    result = suite.run(rdg02_variant, [suite.GIVEN_TESTS[rdg02_variant]])
    failed = [t for t, ok in result.passed.items() if not ok]
    assert result.passed and not failed, f"The given suite doesn't pass against impl/. Failing: {failed or '(nothing ran)'}\n{result.output[-1500:]}"


def test_new_tests_pass_against_the_implementation(rdg02_variant):
    _new_file(rdg02_variant)
    result = _new_results(rdg02_variant)
    if not result.passed:
        pytest.fail(f"Your new test file didn't run. Here's the end of the output:\n{result.output[-2000:]}", pytrace=False)
    assert len(result.passed) >= MIN_NEW_TESTS, (
        f"{suite.NEW[rdg02_variant]} has {len(result.passed)} test(s); the brief asks for {MIN_NEW_TESTS}."
    )
    failed = [t for t, ok in result.passed.items() if not ok]
    assert not failed, (
        "These new tests fail against the real implementation (impl/):\n  " + "\n  ".join(failed) + "\n"
        "Expected: your tests pin down what the implementation actually does. If you've now read impl/ and think\n"
        "it's wrong, keep the test that matches impl/ and say so in Spec vs reality.\n" + result.output[-1500:]
    )


def test_new_tests_say_which_gap(rdg02_variant):
    _new_file(rdg02_variant)
    result = _new_results(rdg02_variant)
    gaps = md.find(_spec_sections(), "gap")
    n_gaps = len(md.list_items(gaps)) if gaps else 0
    unlabelled = []
    for tid in result.passed:
        refs = suite.gap_refs(rdg02_variant, tid)
        if not refs or not all(1 <= r <= max(n_gaps, 1) for r in refs):
            unlabelled.append(tid)
    assert result.passed and not unlabelled, (
        "Each new test should say which gap from SPEC.md it closes, like 'gap 2'.\n"
        "These don't (or name a gap number your list doesn't have):\n  " + "\n  ".join(unlabelled or ["(no tests ran)"]) + "\n"
        + ("Python: put it in the test's name (test_gap2_…), its docstring, or a comment just above it."
           if rdg02_variant == "py" else "TypeScript: put it in the test's name or its describe(): it(\"gap 2: …\").")
    )


def test_each_new_test_closes_a_gap(rdg02_variant):
    _new_file(rdg02_variant)
    on_impl = _new_results(rdg02_variant)
    if not on_impl.passed or not all(on_impl.passed.values()):
        pytest.fail("Your new tests need to pass against impl/ first (see test_new_tests_pass_against_the_implementation).", pytrace=False)
    killed: dict[str, list[str]] = {t: [] for t in on_impl.passed}
    with tempfile.TemporaryDirectory() as tmp:
        for name, impl_dir in suite.build_alternatives(rdg02_variant, Path(tmp)):
            res = _new_results(rdg02_variant, impl_dir)
            for t in killed:
                if not res.passed.get(t, False):
                    killed[t].append(name)
    closes_nothing = [t for t, alts in killed.items() if not alts]
    summary = "\n  ".join(f"{t}: fails on {', '.join(a) if a else 'none of them'}" for t, a in killed.items())
    assert not closes_nothing, (
        "Each new test should fail against at least one alternative build (one that passes the whole given suite\n"
        "but decides an untested behaviour differently). These pass against all of them, so the checks can't\n"
        "see a gap they close:\n  " + "\n  ".join(closes_nothing) + "\n\nPer test:\n  " + summary + "\n"
        "If you're sure your test closes a real gap that no alternative covers, say so in your pull request;\n"
        "your reviewer decides."
    )
