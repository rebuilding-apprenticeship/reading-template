"""RDG-10 · Explain it to a PM.

What these checks verify (structure only):
  1. MEMO.md has the four headings, in order, with your own words under each.
  2. It is between 150 and 400 words, not counting headings and the To/From/Date lines.
  3. It has no code: no code blocks, no `inline code`, no file names or file:line references,
     no function calls.
  4. The risks section names at least two risks; the next step gives an estimate of time.

What they cannot judge (your reviewer, and ideally a non-engineer, will): anything that matters.
Whether the recommendation is clear and right, whether the risks are the ones that matter to the
reader and are stated in customers and money, whether the confidence is honest, and whether a
product manager could act on it. `python run.py submit` also writes MEMO-REPORT.md for the reviewer:
readability, the first two sentences, and words a non-engineer may not know. None of it is scored.
"""

from __future__ import annotations

import re

import pytest

from harness import markdown as md
from rdg10.common import MAX_WORDS, MEMO, MIN_WORDS, SECTIONS, TEMPLATE, body, words

ESTIMATE = re.compile(
    r"\b(\d+(\.\d+)?|one|two|three|four|five|six|seven|eight|nine|ten|half an?|a few|a couple of|a)\s*-?\s*"
    r"(to\s+\w+\s+)?(working\s+|business\s+|engineer\s+|person\s+)?(hours?|days?|weeks?|sprints?)\b",
    re.I,
)


def _text() -> str:
    if not MEMO.exists():
        pytest.fail("RDG-10/MEMO.md doesn't exist yet.\nFix: python run.py start RDG-10 --variant py (or ts) creates it from the template.", pytrace=False)
    return MEMO.read_text(encoding="utf-8")


def _section(keys, name) -> md.Section:
    sec = md.find(md.sections(_text()), *keys)
    if sec is None:
        pytest.fail(f"RDG-10/MEMO.md has no '{name}' heading. Expected the four headings from RDG-10/MEMO-template.md.", pytrace=False)
    return sec


def test_memo_has_every_section_in_order():
    secs = [s for s in md.sections(_text()) if s.level == 2]
    tmpl = md.sections(TEMPLATE.read_text(encoding="utf-8"))
    missing = [name for keys, name in SECTIONS.items() if md.find(secs, *keys) is None]
    assert not missing, (
        f"MEMO.md has no '## …' heading for: {', '.join(missing)}.\n"
        "Expected the four headings from RDG-10/MEMO-template.md (wording can vary a little)."
    )
    empty = []
    for keys, name in SECTIONS.items():
        t = md.find(tmpl, *keys)
        if not md.own_words(md.find(secs, *keys), t.text if t else ""):
            empty.append(name)
    assert not empty, f"MEMO.md has nothing of yours under: {', '.join(empty)}. Expected your own words under each heading."
    first = md.norm(secs[0].title)
    assert "decision" in first or "recommend" in first, (
        f"The first section of MEMO.md is '{secs[0].title}'. Expected 'Decision and recommendation' first:\n"
        "the reader has to learn what to do before anything else."
    )


def test_memo_length():
    n = len(words(_text()))
    assert n <= MAX_WORDS, f"MEMO.md has {n} words; the limit is {MAX_WORDS} (headings and comments aren't counted). Cut until it fits."
    assert n >= MIN_WORDS, (
        f"MEMO.md has {n} words; expected at least {MIN_WORDS}. Four sections with a recommendation, two risks, "
        "your confidence and a next step don't fit in fewer."
    )


def test_memo_has_no_code():
    text = md.strip_comments(_text())
    problems = []
    if re.search(r"^\s*(```|~~~)", text, re.M):
        problems.append("a fenced code block (```)")
    indented = [l for l in text.splitlines() if re.match(r"^( {4,}|\t)\S", l) and not re.match(r"^\s*([-*+]|\d+[.)])\s", l)]
    if indented:
        problems.append(f"an indented line, which Markdown shows as code: '{indented[0].strip()[:50]}'")
    if m := re.search(r"`[^`\n]+`", body(text)):
        problems.append(f"inline code: {m.group(0)}")
    if m := re.search(r"\b[\w/-]+\.(py|ts|js|go|java|json|sql)\b(:\d+)?", body(text)):
        problems.append(f"a file name: {m.group(0)}")
    if m := re.search(r"\b[A-Za-z_]\w*\(\)", body(text)):
        problems.append(f"a function call: {m.group(0)}")
    if m := re.search(r"\b[a-z]+_[a-z_]+\b|\b[a-z]+[A-Z]\w*\b", body(text)):
        problems.append(f"a name from the code: {m.group(0)}")
    assert not problems, (
        "MEMO.md has code in it. The reader isn't an engineer: say what happens to customers and money instead.\n  Found "
        + "\n  Found ".join(problems)
    )


def test_risks_and_next_step():
    risks = _section(("risk",), "The risks")
    items = md.list_items(risks)
    paras = [p for p in "\n".join(md.own_words(risks)).split("\n") if len(re.findall(r"\w+", p)) >= 8]
    assert len(items) >= 2 or len(paras) >= 2, (
        "'The risks' doesn't name at least two risks. Expected two list items (or two paragraphs), "
        "each saying who is affected and what it costs them."
    )
    step = _section(("next step", "next"), "Next step")
    assert ESTIMATE.search(step.text), (
        "'Next step' has no estimate of time. Expected something like 'two days of work' or 'by Wednesday, about 4 hours'."
    )
