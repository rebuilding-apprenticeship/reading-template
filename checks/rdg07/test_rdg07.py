"""RDG-07 · Reading a concurrency-heavy module.

What these checks verify (structure, plus your demonstration if you wrote one):
  1. READING.md has every section (the protocol passes, Invariants, The race), in your own words.
  2. The shared-state table has at least five rows, each with the state, who writes it, who reads it,
     and what protects it.
  3. At least three invariants, as a numbered or bulleted list.
  4. The race's interleaving has at least three numbered steps, names at least two actors, and gives
     at least one file:line. Every file:line in READING.md exists in the code you were given.
  5. If RDG-07/<variant>/demo/race_demo.(py|ts) exists: it shows the bug (exit 1) on this code within
     ten runs, and never fails (exit 0, five runs) on a fixed build of the pool.

What they cannot judge (your reviewer will): whether the state table is complete and right, whether
the invariant arguments hold, whether the interleaving is the real race and is possible, and the fix.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from harness import markdown as md
from harness.repo import REPO, node
from rdg07 import fixed

READING = REPO / "RDG-07" / "READING.md"
TEMPLATE = (REPO / "RDG-07" / "READING-template.md").read_text(encoding="utf-8")
SECTIONS = {
    ("orient",): "1. Orient",
    ("data flow",): "2. Data flow",
    ("state",): "3. State",
    ("invariant",): "Invariants",
    ("the race", "race"): "The race",
    ("interleaving",): "Interleaving",
    ("goes wrong",): "What goes wrong",
    ("fix",): "How I'd fix it",
    ("failure point", "failure"): "4. Failure points & assumptions",
    ("what id test", "test"): "5. What I'd test",
    ("dont understand", "understand"): "I don't understand yet",
}
MIN_STATE_ROWS = 5
MIN_INVARIANTS = 3
MIN_STEPS = 3
CODE_REF = re.compile(r"`?([\w./-]+\.(?:py|ts)):(\d+)")
STEP = re.compile(r"^\s*\d+[.)]\s+(.*)$")
ACTOR = re.compile(
    r"\b(T\s?\d+|thread\s+[A-Z0-9]\w*|task\s+[A-Z0-9]\w*|worker\s+[A-Z0-9]\w*|caller\s+[A-Z0-9]\w*|"
    r"request\s+[A-Z0-9]\w*|the\s+reaper|reaper|releaser|acquirer|waiter|timer|main thread)\b",
    re.I,
)
DEMO_RUNS_ORIGINAL = 10
DEMO_RUNS_FIXED = 5
DEMO_TIMEOUT = 30


def _secs() -> list[md.Section]:
    if not READING.exists():
        pytest.fail("RDG-07/READING.md doesn't exist yet.\nFix: python run.py start RDG-07 --variant py (or ts) creates it from the template.", pytrace=False)
    return md.sections(READING.read_text(encoding="utf-8"))


def _section(keys: tuple[str, ...], name: str) -> md.Section:
    sec = md.find(_secs(), *keys)
    if sec is None:
        pytest.fail(f"RDG-07/READING.md has no '{name}' heading. Expected the headings from RDG-07/READING-template.md.", pytrace=False)
    return sec


def test_reading_has_every_section():
    secs = _secs()
    tmpl = md.sections(TEMPLATE)
    missing = [name for keys, name in SECTIONS.items() if md.find(secs, *keys) is None]
    assert not missing, (
        f"RDG-07/READING.md has no heading for: {', '.join(missing)}.\n"
        "Expected the headings from RDG-07/READING-template.md (wording can vary a little)."
    )
    empty = []
    for keys, name in SECTIONS.items():
        t = md.find(tmpl, *keys)
        if not md.own_words(md.find(secs, *keys), t.text if t else ""):
            empty.append(name)
    assert not empty, (
        f"RDG-07/READING.md still has nothing of yours under: {', '.join(empty)}.\n"
        "Expected your own words under each heading, not the template's … placeholders."
    )


def test_state_table_has_every_piece_of_state():
    rows = md.table(_section(("state",), "3. State"))
    cols = ["state", "written by", "read by", "protected by"]
    full = [r for r in rows if all(md.filled(r.get(c, "")) for c in cols)]
    partial = [r.get("state", "?") or "?" for r in rows if r not in full and any(md.filled(v) for v in r.values())]
    assert len(full) >= MIN_STATE_ROWS, (
        f"The shared-state table in '3. State' has {len(full)} complete row(s); expected at least {MIN_STATE_ROWS}.\n"
        "A complete row names the state and fills Written by, Read by and Protected by (with file:line where you can)."
        + (f"\nThese rows are missing a column: {', '.join(partial)}." if partial else "")
    )


def test_invariants_listed():
    items = md.list_items(_section(("invariant",), "Invariants"))
    assert len(items) >= MIN_INVARIANTS, (
        f"'Invariants' lists {len(items)} invariant(s); expected at least {MIN_INVARIANTS}.\n"
        "Expected one numbered (or bulleted) item per invariant, with your argument or counter-interleaving under it."
    )


def test_race_has_an_interleaving():
    sec = _section(("interleaving",), "Interleaving")
    steps = [m.group(1) for l in sec.lines if (m := STEP.match(l)) and not md.PLACEHOLDER.match(m.group(1))]
    assert len(steps) >= MIN_STEPS, (
        f"The race's 'Interleaving' has {len(steps)} numbered step(s); expected at least {MIN_STEPS}.\n"
        "Expected: 1. T1 … 2. T2 … — one step per line, in the order they happen."
    )
    actors = set()
    for s in steps:
        actors |= {re.sub(r"\s+", "", a.lower()).removeprefix("the") for a in ACTOR.findall(s)}
        if m := re.match(r"^\W*([A-Z])\W*[:—–-]", s):
            actors.add(m.group(1).lower())
    assert len(actors) >= 2, (
        f"The interleaving names {len(actors)} actor(s) ({', '.join(sorted(actors)) or 'none found'}); a race needs at least two.\n"
        "Expected each step to say who acts: T1, T2, thread A, task B, the reaper, the timer…"
    )
    assert CODE_REF.search(_section(("the race", "race"), "The race").text), (
        "The race section has no file:line reference. Expected the line each step runs, for example pool/pool.py:120."
    )


def test_code_references_exist(rdg07_variant):
    text = md.strip_comments(READING.read_text(encoding="utf-8")) if READING.exists() else ""
    root = REPO / "RDG-07" / rdg07_variant
    bad = []
    for path, line in sorted(set(CODE_REF.findall(text))):
        candidates = [root / path] + list(root.rglob(Path(path).name))
        found = next((c for c in candidates if c.is_file()), None)
        if found is None:
            bad.append(f"{path}:{line} (no such file in RDG-07/{rdg07_variant}/)")
        elif not 1 <= int(line) <= len(found.read_text(encoding="utf-8").splitlines()):
            bad.append(f"{path}:{line} (that file has {len(found.read_text(encoding='utf-8').splitlines())} lines)")
    assert not bad, "These references in RDG-07/READING.md don't point at code you were given:\n  " + "\n  ".join(bad)


# --- the optional demonstration -------------------------------------------------------------------


def _demo(variant: str) -> Path:
    ext = "py" if variant == "py" else "ts"
    path = REPO / "RDG-07" / variant / "demo" / f"race_demo.{ext}"
    if not path.exists():
        pytest.skip(f"No demonstration (RDG-07/{variant}/demo/race_demo.{ext}). It's optional.")
    return path


def _copy(variant: str, into: Path, use_fixed: bool) -> Path:
    root = into / variant
    shutil.copytree(REPO / "RDG-07" / variant, root, ignore=shutil.ignore_patterns("__pycache__", "node_modules"))
    if use_fixed:
        fixed.install(variant, root)
    return root


def _run(variant: str, root: Path) -> tuple[int | None, str]:
    script = root / "demo" / _demo(variant).name
    if variant == "py":
        cmd = [sys.executable, str(script)]
    else:
        cmd = [node(), "--experimental-strip-types", "--no-warnings", str(script)]
    env = {**os.environ, "PYTHONPATH": str(root), "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        p = subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True, timeout=DEMO_TIMEOUT)
    except subprocess.TimeoutExpired:
        return None, f"(didn't finish within {DEMO_TIMEOUT}s)"
    return p.returncode, (p.stdout + p.stderr).strip()


def _tail(out: str) -> str:
    return "\n      ".join(out.splitlines()[-8:]) or "(no output)"


def test_demo_shows_the_race(rdg07_variant):
    _demo(rdg07_variant)
    with tempfile.TemporaryDirectory() as tmp:
        root = _copy(rdg07_variant, Path(tmp), use_fixed=False)
        for _ in range(DEMO_RUNS_ORIGINAL):
            code, out = _run(rdg07_variant, root)
            if code == 1:
                return
            assert code == 0, (
                f"Your demo exited {code} instead of 1 (bug shown) or 0 (not shown). It may have crashed.\n"
                f"    End of its output:\n      {_tail(out)}"
            )
    pytest.fail(
        f"Your demo didn't show the bug in {DEMO_RUNS_ORIGINAL} runs (it exited 0 every time).\n"
        "Expected: exit 1 when the race shows. Set up the interleaving deliberately (latencies, timeouts) "
        "rather than hoping for it.\n"
        f"    End of the last run's output:\n      {_tail(out)}",
        pytrace=False,
    )


def test_demo_passes_on_a_fixed_build(rdg07_variant):
    _demo(rdg07_variant)
    with tempfile.TemporaryDirectory() as tmp:
        root = _copy(rdg07_variant, Path(tmp), use_fixed=True)
        for i in range(DEMO_RUNS_FIXED):
            code, out = _run(rdg07_variant, root)
            assert code == 0, (
                f"Your demo exited {code} on run {i + 1} against a fixed build of the pool; expected 0 every time.\n"
                "A demo that also fails on the fixed build is showing something other than the race "
                "(or checks something the fix doesn't change).\n"
                f"    End of its output:\n      {_tail(out)}"
            )
