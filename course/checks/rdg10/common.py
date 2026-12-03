"""Reading MEMO.md: its sections, its words, its sentences."""

from __future__ import annotations

import re
from pathlib import Path

from harness import markdown as md
from harness.repo import REPO

MEMO = REPO / "RDG-10" / "MEMO.md"
TEMPLATE = REPO / "RDG-10" / "MEMO-template.md"
SECTIONS = {
    ("decision", "recommend"): "Decision and recommendation",
    ("risk",): "The risks",
    ("confiden",): "How confident I am",
    ("next step", "next"): "Next step",
}
MAX_WORDS = 400
MIN_WORDS = 150
WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’$%.,-]*")


def body(text: str) -> str:
    """The memo without HTML comments and without the headings."""
    lines = [
        l for l in md.strip_comments(text).splitlines()
        if not md.HEADING.match(l) and not re.match(r"^\s*(to|from|date|subject)\s*:", l, re.I)
    ]
    return "\n".join(lines)


def words(text: str) -> list[str]:
    return WORD.findall(body(text))


def sentences(text: str) -> list[str]:
    flat = re.sub(r"\s+", " ", body(text)).strip()
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"“(])", flat)
    return [p for p in parts if len(WORD.findall(p)) >= 2]


def syllables(word: str) -> int:
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    groups = re.findall(r"[aeiouy]+", w)
    n = len(groups)
    if w.endswith("e") and n > 1 and not w.endswith(("le", "ee")):
        n -= 1
    return max(1, n)


def reading_ease(text: str) -> float:
    """Flesch reading ease: 60-70 is plain English; under 40 is hard going for a busy reader."""
    ws = [w for w in words(text) if re.search(r"[A-Za-z]", w)]
    ss = sentences(text)
    if not ws or not ss:
        return 0.0
    return 206.835 - 1.015 * (len(ws) / len(ss)) - 84.6 * (sum(syllables(w) for w in ws) / len(ws))


def jargon(text: str) -> list[str]:
    terms = [t.strip() for t in (Path(__file__).parent / "jargon.txt").read_text(encoding="utf-8").splitlines()]
    terms = [t for t in terms if t and not t.startswith("#")]
    flat = " " + re.sub(r"\s+", " ", body(text).lower()) + " "
    found = []
    for t in terms:
        stem = t.rstrip("*")
        pattern = r"\b" + re.escape(stem) + (r"\w*" if t.endswith("*") else r"\b")
        for m in re.finditer(pattern, flat):
            found.append(m.group(0))
    return sorted(set(found))
