"""Reading RDG-04's READING.md: the endpoint, the call chain, and file:line references."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from harness import markdown as md
from harness.repo import REPO

READING = REPO / "RDG-04" / "READING.md"
TEMPLATE_PATH = REPO / "RDG-04" / "READING-template.md"
PATHS = Path(__file__).with_name("paths.json")
CODE_REF = re.compile(r"((?:[\w.-]+/)*[\w.-]+\.(?:py|ts|sql)):(\d+)(?:\s*[-–]\s*(\d+))?")
ENDPOINTS = {
    "comment": "POST /projects/{key}/issues/{number}/comments",
    "close": "PATCH /projects/{key}/issues/{number}",
    "list": "GET /projects/{key}/issues",
}


def template() -> str:
    return TEMPLATE_PATH.read_text(encoding="utf-8")


def endpoint_of(text: str) -> list[str]:
    """Which endpoint(s) the Endpoint section names."""
    sec = md.find(md.sections(text), "endpoint")
    if sec is None:
        return []
    body = " ".join(md.own_words(sec, md.find(md.sections(template()), "endpoint").text))
    found = []
    if re.search(r"\bPOST\b[^\n]*comments", body, re.I):
        found.append("comment")
    if re.search(r"\bPATCH\b", body, re.I):
        found.append("close")
    if re.search(r"\bGET\b[^\n]*issues(?!/\S*comments)", body, re.I):
        found.append("list")
    return found


@dataclass
class Ref:
    raw: str
    path: str | None  # relative to RDG-04/<variant>/, when it resolves to one file
    lines: list[int]
    problem: str | None


def resolve(variant: str, raw_path: str, first: int, last: int | None) -> Ref:
    root = REPO / "RDG-04" / variant
    rel = raw_path
    for prefix in ("RDG-04/", f"{variant}/"):
        rel = rel.removeprefix(prefix)
    raw = f"{raw_path}:{first}" + (f"-{last}" if last else "")
    candidates = [root / rel] if (root / rel).is_file() else []
    if not candidates:
        candidates = [p for p in root.rglob(Path(rel).name) if p.is_file() and str(p.relative_to(root)).endswith(rel)]
        candidates = [p for p in candidates if "node_modules" not in p.parts and "__pycache__" not in p.parts]
    if not candidates:
        return Ref(raw, None, [], f"{raw} (no such file in RDG-04/{variant}/)")
    if len(candidates) > 1:
        names = ", ".join(sorted(str(c.relative_to(root)) for c in candidates))
        return Ref(raw, None, [], f"{raw} (more than one file matches: {names}; give more of the path)")
    path = candidates[0]
    n = len(path.read_text(encoding="utf-8").splitlines())
    last = last or first
    if first < 1 or last > n or last < first:
        return Ref(raw, str(path.relative_to(root)), [], f"{raw} ({path.relative_to(root)} has {n} lines)")
    return Ref(raw, str(path.relative_to(root)), list(range(first, last + 1)), None)


def refs_in(variant: str, text: str) -> list[Ref]:
    return [resolve(variant, p, int(a), int(b) if b else None) for p, a, b in CODE_REF.findall(text)]


def chain_items(text: str) -> list[str]:
    """The numbered items of the Data flow section, minus the template's example line."""
    sec = md.find(md.sections(text), "data flow")
    if sec is None:
        return []
    tmpl = {l.strip() for l in template().splitlines()}
    items, current = [], None
    for line in sec.lines:
        if line.strip() in tmpl:
            current = None
            continue
        m = re.match(r"^\s{0,3}\d+[.)]\s+(.*)$", line)
        if m:
            current = [m.group(1)]
            items.append(current)
        elif current is not None and line.strip() and not line.lstrip().startswith("#"):
            current.append(line.strip())
        elif not line.strip():
            current = None
    return [" ".join(i) for i in items if not md.PLACEHOLDER.match(" ".join(i))]


def _key(variant: str, endpoint: str, path: str, line: int) -> str:
    return hashlib.sha256(f"rdg04|{variant}|{endpoint}|{path}|{line}".encode()).hexdigest()[:12]


def reference(variant: str, endpoint: str) -> tuple[int, dict[str, list[int]]]:
    data = json.loads(PATHS.read_text(encoding="utf-8"))[variant][endpoint]
    return data["hops"], data["lines"]


def hops_hit(variant: str, endpoint: str, ref: Ref) -> set[int]:
    _, lines = reference(variant, endpoint)
    hit: set[int] = set()
    if ref.path:
        for n in ref.lines:
            hit.update(lines.get(_key(variant, endpoint, ref.path, n), []))
    return hit


@dataclass
class Coverage:
    items: int  # numbered items with at least one file:line
    on_path: int  # of those, items with a reference on the curator's path
    hit: set[int]  # reference hops covered
    total: int  # reference hops


def coverage(variant: str, endpoint: str, text: str) -> Coverage:
    total, _ = reference(variant, endpoint)
    items = on_path = 0
    hit: set[int] = set()
    for item in chain_items(text):
        refs = [r for r in refs_in(variant, item) if r.problem is None]
        if not refs:
            continue
        items += 1
        got = set().union(*(hops_hit(variant, endpoint, r) for r in refs))
        if got:
            on_path += 1
        hit |= got
    return Coverage(items, on_path, hit, total)
