"""RDG-03 · Reading logs and stack traces.

What these checks verify (structure, plus your reproduction):
  1. INCIDENTS.md has a section for each incident (A, B, C), each with a timeline, the failing line and
     state, a root cause, and the log line that should have existed, in your own words.
  2. Each timeline has at least three timestamped events.
  3. Each root cause names a component of the system (spool, catalog, worker, payments, …).
  4. Each "failing line" gives at least one file:line that exists in the code you were given.
  5. At least one reproduction script (repro/incident_A|B|C) runs and produces that incident's failure
     signature in its output or logs.

What they cannot judge (your reviewer will): whether the root cause is right (not just a symptom),
whether your timeline accounts for the clocks, the cause-vs-trigger distinction, and your log line.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import pytest

from harness import markdown as md
from harness.repo import REPO, node

INCIDENTS = REPO / "RDG-03" / "INCIDENTS.md"
TEMPLATE = (REPO / "RDG-03" / "INCIDENTS-template.md").read_text(encoding="utf-8")
PARTS = {("timeline",): "Timeline", ("failing", "line and state"): "Failing line and state",
         ("root cause", "cause"): "Root cause", ("should have", "log line"): "The log line that should have existed"}
COMPONENTS = ["spool", "catalog", "api", "worker", "payment", "gateway", "store", "database", "config",
              "supervisor", "deploy", "queue", "app", "shutdown", "startup", "restore", "refresh", "visibility"]
TIMESTAMP = re.compile(r"\b\d{1,2}:\d{2}(:\d{2}(\.\d+)?)?\b")
CODE_REF = re.compile(r"`?([\w./-]+\.(?:py|ts)):(\d+)")
REPRO_TIMEOUT = 120


def _sections():
    if not INCIDENTS.exists():
        pytest.fail("RDG-03/INCIDENTS.md doesn't exist yet.\nFix: python run.py start RDG-03 --variant py (or ts) creates it from the template.", pytrace=False)
    return md.sections(INCIDENTS.read_text(encoding="utf-8"))


def _incident(letter: str) -> list[md.Section]:
    secs = _sections()
    top = next((s for s in secs if re.search(rf"\bincident\s+{letter}\b", s.title, re.I)), None)
    if top is None:
        pytest.fail(f"RDG-03/INCIDENTS.md has no heading for Incident {letter}. Expected '## Incident {letter} · …' as in the template.", pytrace=False)
    return md.sections("#" * top.level + " " + top.title + "\n" + top.text)[1:]


def _part(letter: str, keys: tuple[str, ...], name: str) -> md.Section:
    sub = md.find(_incident(letter), *keys)
    if sub is None:
        pytest.fail(f"Incident {letter} in RDG-03/INCIDENTS.md has no '{name}' heading. Expected the four headings from the template.", pytrace=False)
    return sub


@pytest.mark.parametrize("letter", "ABC")
def test_incident_has_every_part(letter):
    tmpl = md.sections(TEMPLATE)
    empty = []
    for keys, name in PARTS.items():
        sec = _part(letter, keys, name)
        t = md.find(tmpl, *keys)
        if not md.own_words(sec, t.text if t else ""):
            empty.append(name)
    assert not empty, f"Incident {letter} in RDG-03/INCIDENTS.md has nothing of yours yet under: {', '.join(empty)}."


@pytest.mark.parametrize("letter", "ABC")
def test_timeline_has_timestamps(letter):
    sec = _part(letter, ("timeline",), "Timeline")
    events = [l for l in sec.lines if TIMESTAMP.search(l)]
    assert len(events) >= 3, (
        f"The timeline for Incident {letter} has {len(events)} line(s) with a time in them; expected at least 3.\n"
        "Expected one event per line, starting with the time it happened (HH:MM:SS)."
    )


@pytest.mark.parametrize("letter", "ABC")
def test_root_cause_names_a_component(letter):
    text = md.norm(_part(letter, ("root cause", "cause"), "Root cause").text)
    named = [c for c in COMPONENTS if re.search(rf"\b{c}", text)]
    assert named, (
        f"The root cause for Incident {letter} doesn't name a part of the system.\n"
        f"Expected it to say which component the cause is in (for example one of: {', '.join(COMPONENTS[:9])})."
    )


@pytest.mark.parametrize("letter", "ABC")
def test_failing_line_points_at_code(letter, rdg03_variant):
    sec = _part(letter, ("failing", "line and state"), "Failing line and state")
    refs = CODE_REF.findall(sec.text)
    assert refs, (
        f"'Failing line and state' for Incident {letter} has no file:line reference.\n"
        "Expected something like orderd/api.py:58 (or orderd/api.ts:82): the line, then the state that made it fail."
    )
    root = REPO / "RDG-03" / rdg03_variant
    bad = []
    for path, line in refs:
        candidates = [root / path] + list(root.rglob(Path(path).name))
        found = next((c for c in candidates if c.is_file()), None)
        if found is None:
            bad.append(f"{path}:{line} (no such file in RDG-03/{rdg03_variant}/)")
        elif int(line) < 1 or int(line) > len(found.read_text(encoding="utf-8").splitlines()):
            bad.append(f"{path}:{line} (that file has {len(found.read_text(encoding='utf-8').splitlines())} lines)")
    assert not bad, f"These references in Incident {letter} don't point at code you were given:\n  " + "\n  ".join(bad)


# --- reproduction -------------------------------------------------------------------------------


def _signature(letter: str, text: str) -> bool:
    if letter == "A":
        return ("startup failed" in text and re.search(r"JSONDecodeError|SyntaxError: [^\n]*JSON", text) is not None
                and re.search(r"spool\.(py|ts)", text) is not None)
    if letter == "B":
        return re.search(r"AttributeError: 'NoneType' object has no attribute 'price_cents'|"
                         r"TypeError: Cannot read properties of undefined \(reading 'priceCents'\)", text) is not None
    charges = defaultdict(set)
    for order, charge in re.findall(r'msg="charge ok" order=(\S+) charge=(\S+)', text):
        charges[order].add(charge)
    return any(len(c) > 1 for c in charges.values())


SIGNATURES = {
    "A": "a 'startup failed' log line whose trace is a JSON parse error inside spool.restore",
    "B": "the 500's exception: AttributeError on price_cents (py) / TypeError reading 'priceCents' (ts)",
    "C": "two 'charge ok' log lines for the same order with different charge ids",
}


def test_reproduction_reproduces(rdg03_variant):
    root = REPO / "RDG-03" / rdg03_variant
    ext = "py" if rdg03_variant == "py" else "ts"
    scripts = {l: root / "repro" / f"incident_{l}.{ext}" for l in "ABC" if (root / "repro" / f"incident_{l}.{ext}").exists()}
    assert scripts, (
        f"No reproduction script yet. Expected at least one of RDG-03/{rdg03_variant}/repro/incident_A.{ext}, "
        f"incident_B.{ext}, incident_C.{ext}.\nSee RDG-03/{rdg03_variant}/README.md, 'Running orderd locally'."
    )
    failures = []
    for letter, script in scripts.items():
        with tempfile.TemporaryDirectory() as out:
            env = {**os.environ, "REPRO_OUT": out, "PYTHONPATH": str(root)}
            if ext == "py":
                cmd = [sys.executable, str(script)]
            else:
                cmd = [node(), "--experimental-strip-types", "--no-warnings", str(script)]
            try:
                proc = subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True, timeout=REPRO_TIMEOUT)
            except subprocess.TimeoutExpired:
                failures.append(f"repro/{script.name} didn't finish within {REPRO_TIMEOUT}s.")
                continue
            text = proc.stdout + "\n" + proc.stderr
            for f in Path(out).rglob("*"):
                if f.is_file():
                    try:
                        text += "\n" + f.read_text(encoding="utf-8", errors="replace")
                    except OSError:
                        pass
            if not _signature(letter, text):
                failures.append(
                    f"repro/{script.name} ran (exit {proc.returncode}) but its output and the logs it wrote to REPRO_OUT\n"
                    f"    don't show Incident {letter}'s signature: {SIGNATURES[letter]}.\n"
                    f"    End of its output:\n      " + "\n      ".join((proc.stdout + proc.stderr).strip().splitlines()[-8:])
                )
    assert not failures, "\n".join(failures) + (
        "\nExpected: write the devkit's logs into the directory in the REPRO_OUT environment variable "
        "(python run.py run RDG-03 X sets it), or print them."
    )
