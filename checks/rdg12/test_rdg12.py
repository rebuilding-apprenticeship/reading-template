"""RDG-12 ★ · Live explain-back on an unseen codebase (gate).

What these checks verify (only that your notes will be useful to you in the session):
  1. NOTES.md has your own words under at least four of its headings.
  2. Its "I don't understand yet" list is not empty.
  3. Once the codebase is in RDG-12/codebase/, every file:line in the notes exists in it.

What they cannot judge: everything the gate is about. Two seniors rate the live session.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from harness import markdown as md
from harness.repo import REPO

NOTES = REPO / "RDG-12" / "NOTES.md"
TEMPLATE = (REPO / "RDG-12" / "NOTES-template.md").read_text(encoding="utf-8")
CODEBASE = REPO / "RDG-12" / "codebase"
MIN_SECTIONS = 4
CODE_REF = re.compile(r"`?([\w./-]+\.(?:py|ts|js|go|java|sql|json)):(\d+)")


def _secs() -> list[md.Section]:
    if not NOTES.exists():
        pytest.fail("RDG-12/NOTES.md doesn't exist yet.\nFix: python run.py start RDG-12 --variant py (or ts) creates it from the template.", pytrace=False)
    return [s for s in md.sections(NOTES.read_text(encoding="utf-8")) if s.level >= 2]


def _dont_understand(secs):
    return md.find(secs, "dont understand", "understand", "open questions", "unknown")


def test_notes_have_your_words():
    secs = _secs()
    tmpl = md.sections(TEMPLATE)
    skip = _dont_understand(secs)
    filled = []
    for s in secs:
        if s is skip:
            continue
        t = md.find(tmpl, s.title)
        if md.own_words(s, t.text if t else ""):
            filled.append(s.title)
    assert len(filled) >= MIN_SECTIONS, (
        f"RDG-12/NOTES.md has your own words under {len(filled)} heading(s) ({', '.join(filled) or 'none'}); "
        f"expected at least {MIN_SECTIONS}.\n"
        "Notes that cover what it is, its structure, one request's flow, its state and its failure points "
        "are what you'll reach for when the seniors point at the code."
    )


def test_dont_understand_list_is_not_empty():
    sec = _dont_understand(_secs())
    assert sec is not None, "RDG-12/NOTES.md has no 'I don't understand yet' heading. Expected the one from the template."
    items = md.list_items(sec)
    assert items, (
        "'I don't understand yet' is empty. After 90 minutes on an unfamiliar codebase there is always something.\n"
        "Expected at least one item, each a few words: what you don't understand, and how you'd find out."
    )


def test_code_references_exist():
    if not CODEBASE.is_dir():
        pytest.skip("No RDG-12/codebase/ yet: it appears in your sandbox when the session starts.")
    text = md.strip_comments(NOTES.read_text(encoding="utf-8")) if NOTES.exists() else ""
    bad = []
    for path, line in sorted(set(CODE_REF.findall(text))):
        candidates = [CODEBASE / path] + list(CODEBASE.rglob(Path(path).name))
        found = next((c for c in candidates if c.is_file()), None)
        if found is None:
            bad.append(f"{path}:{line} (no such file in RDG-12/codebase/)")
        elif not 1 <= int(line) <= len(found.read_text(encoding="utf-8", errors="replace").splitlines()):
            bad.append(f"{path}:{line} (that file is shorter)")
    assert not bad, "These references in RDG-12/NOTES.md don't point at the codebase:\n  " + "\n  ".join(bad)
