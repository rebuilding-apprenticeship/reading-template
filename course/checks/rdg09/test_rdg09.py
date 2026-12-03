"""RDG-09 checks: the shape of READING.md. See __init__.py and README.md."""

from __future__ import annotations

import re

import pytest

from harness import markdown as md
from harness.repo import REPO

READING = REPO / "RDG-09" / "READING.md"
TEMPLATE = (REPO / "RDG-09" / "READING-template.md").read_text(encoding="utf-8")
SECTIONS = {
    ("mapping",): "Mapping to my FND-04",
    ("design difference",): "Design differences",
    ("difference 1",): "Difference 1",
    ("difference 2",): "Difference 2",
    ("durability bug", "the bug"): "The durability bug",
    ("where",): "Where",
    ("scenario",): "Scenario",
    ("fix",): "Fix",
    ("looked up", "lookup"): "Looked up",
    ("dont understand", "understand"): "I don't understand yet",
}
MIN_MAPPING_ROWS = 6
MIN_LOOKED_UP = 3
CODE_REF = re.compile(r"`?([\w./-]+\.(?:go|java)):(\d+)")


def _text() -> str:
    if not READING.exists():
        pytest.fail(
            "RDG-09/READING.md doesn't exist yet.\n"
            "Fix: python run.py start RDG-09 --variant go (or java) creates it from the template.",
            pytrace=False,
        )
    return READING.read_text(encoding="utf-8")


def _section(keys: tuple[str, ...], name: str) -> md.Section:
    sec = md.find(md.sections(_text()), *keys)
    if sec is None:
        pytest.fail(f"RDG-09/READING.md has no '{name}' heading. Expected the headings from RDG-09/READING-template.md.", pytrace=False)
    return sec


def _col(row: dict[str, str], *starts: str) -> str:
    """The cell whose header starts with any of the given words ("their part (file:line)" -> "their")."""
    for header, value in row.items():
        if any(header.startswith(s) for s in starts):
            return value
    return ""


def test_reading_has_every_section():
    secs = md.sections(_text())
    tmpl = md.sections(TEMPLATE)
    missing = [name for keys, name in SECTIONS.items() if md.find(secs, *keys) is None]
    assert not missing, (
        f"RDG-09/READING.md has no heading for: {', '.join(missing)}.\n"
        "Expected the headings from RDG-09/READING-template.md (wording can vary a little)."
    )
    empty = []
    for keys, name in SECTIONS.items():
        t = md.find(tmpl, *keys)
        if not md.own_words(md.find(secs, *keys), t.text if t else ""):
            empty.append(name)
    assert not empty, (
        f"RDG-09/READING.md still has nothing of yours under: {', '.join(empty)}.\n"
        "Expected your own words under each heading, not the template's … placeholders."
    )


def test_mapping_table_has_six_rows():
    rows = md.table(_section(("mapping",), "Mapping to my FND-04"))
    full = [r for r in rows if md.filled(_col(r, "job")) and CODE_REF.search(_col(r, "their")) and md.filled(_col(r, "my"))]
    partial = [_col(r, "job") or "?" for r in rows if r not in full and any(md.filled(v) for v in r.values())]
    assert len(full) >= MIN_MAPPING_ROWS, (
        f"The mapping table has {len(full)} complete row(s); expected at least {MIN_MAPPING_ROWS}.\n"
        "A complete row names the job, gives a file:line in this code under 'Their part' "
        "(e.g. walkv/store.go:120 or src/walkv/Store.java:120), and says where your FND-04 does it."
        + (f"\nThese rows are missing something: {', '.join(partial)}." if partial else "")
    )


def test_bug_points_at_code():
    sec = _section(("durability bug", "the bug"), "The durability bug")
    assert CODE_REF.search(sec.text), (
        "'The durability bug' has no file:line reference.\n"
        "Expected the line where the bug is, as a path inside RDG-09/<variant>/, e.g. walkv/store.go:120 "
        "or src/walkv/Store.java:120."
    )


def test_code_references_exist(rdg09_variant):
    text = md.strip_comments(_text())
    root = REPO / "RDG-09" / rdg09_variant
    other = "java" if rdg09_variant == "go" else "go"
    bad = []
    for path, line in sorted(set(CODE_REF.findall(text))):
        if path.endswith("." + other):
            bad.append(f"{path}:{line} (a .{other} file, but you started RDG-09 with VARIANT={rdg09_variant})")
            continue
        candidates = [root / path] + list(root.rglob(path.rsplit("/", 1)[-1]))
        found = next((c for c in candidates if c.is_file()), None)
        if found is None:
            bad.append(f"{path}:{line} (no such file in RDG-09/{rdg09_variant}/)")
            continue
        count = len(found.read_text(encoding="utf-8").splitlines())
        if not 1 <= int(line) <= count:
            bad.append(f"{path}:{line} (that file has {count} lines)")
    assert not bad, (
        "These references in RDG-09/READING.md don't point at code you were given:\n  " + "\n  ".join(bad)
        + "\nGive the path inside RDG-09/" + rdg09_variant + "/ and a line that exists."
    )


def test_looked_up_list():
    rows = md.table(_section(("looked up", "lookup"), "Looked up"))
    full = [r for r in rows if all(md.filled(_col(r, c)) for c in ("feature", "what i assumed", "whats true", "wrong"))]
    assert len(full) >= MIN_LOOKED_UP, (
        f"The 'Looked up' table has {len(full)} complete row(s); expected at least {MIN_LOOKED_UP}.\n"
        "A complete row names the feature, what you assumed before looking, what's true, and whether you were wrong."
    )
