"""Reading RDG-11's REVIEW-PLAN.md and REVIEW.md, resolving file:line, and the commit history."""

from __future__ import annotations

import fnmatch
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from harness import markdown as md
from harness.repo import REPO, git

DIR = REPO / "RDG-11"
PLAN, REVIEW = DIR / "REVIEW-PLAN.md", DIR / "REVIEW.md"
PLAN_TEMPLATE, REVIEW_TEMPLATE = DIR / "REVIEW-PLAN-template.md", DIR / "REVIEW-template.md"
ISSUES = Path(__file__).with_name("issues.json")
DECISIONS = ("close", "skim", "skip")
LABELS = ("blocking", "should-fix", "nit")
LOCATION = re.compile(r"((?:[\w.-]+/)*[\w.-]+\.(?:py|ts|sql|md|json)):(\d+)(?:\s*[-–]\s*(\d+))?")
PATHLIKE = re.compile(r"[\w.*?\[\]/-]+")


def col(row: dict[str, str], name: str) -> str:
    for k, v in row.items():
        if md.norm(name) in k:
            return v.strip()
    return ""


# --- the plan ---------------------------------------------------------------------------------------

def plan_rows(text: str) -> list[dict[str, str]]:
    sec = md.find(md.sections(text), "plan")
    if sec is None:
        return []
    return [r for r in md.table(sec) if md.filled(col(r, "file")) or md.filled(col(r, "why"))]


def decision(row: dict[str, str]) -> str | None:
    found = [d for d in DECISIONS if re.search(rf"\b{d}", col(row, "decision").lower())]
    return found[0] if len(found) == 1 else None


def changed_files(variant: str) -> list[str]:
    patch = (DIR / variant / "pr.patch").read_text(encoding="utf-8")
    return sorted(set(re.findall(r"^diff --git a/(\S+) b/", patch, re.M)))


def covers(cell: str, path: str) -> bool:
    """Does a plan row's File-or-group cell name this changed file (path, folder, basename or glob)?"""
    name = path.rsplit("/", 1)[-1]
    for raw in PATHLIKE.findall(cell.replace("`", " ")):
        tok = raw.removeprefix("./").strip("/")
        for prefix in ("RDG-11/", "py/", "ts/", "head/", "base/"):
            tok = tok.removeprefix(prefix)
        if not tok or not re.search(r"[\w*]", tok):
            continue
        if tok in (path, name) or path.endswith("/" + tok) or path.startswith(tok.rstrip("/") + "/"):
            return True
        if any(c in tok for c in "*?[") and (fnmatch.fnmatch(path, tok) or fnmatch.fnmatch(name, tok)
                                             or fnmatch.fnmatch(path, tok.rstrip("/") + "/*")):
            return True
    return False


# --- the review -------------------------------------------------------------------------------------

def comments(text: str) -> list[dict[str, str]]:
    sec = md.find(md.sections(text), "comments")
    if sec is None:
        return []
    return [r for r in md.table(sec) if any(md.filled(v) for k, v in r.items() if k not in ("", "#"))]


def verdicts(text: str) -> list[str]:
    names = {"approve": "Approve", "request changes": "Request changes", "comment": "Comment"}
    line = next((l for l in md.strip_comments(text).splitlines() if re.match(r"\s*[*_]*verdict[*_]*\s*:", l, re.I)), "")
    value = md.norm(line.split(":", 1)[1]) if ":" in line else ""
    return [name for key, name in names.items() if re.search(rf"\b{key}\b", value)]


@dataclass
class Loc:
    raw: str
    side: str
    path: str | None
    lines: list[int]
    problem: str | None


def resolve(variant: str, location: str) -> Loc:
    m = LOCATION.search(location)
    if not m:
        return Loc(location, "head", None, [], f"'{location}' has no file:line")
    raw, first, last = m.group(1), int(m.group(2)), int(m.group(3) or m.group(2))
    rel = raw
    for prefix in ("RDG-11/", f"{variant}/"):
        rel = rel.removeprefix(prefix)
    side = "head"
    if rel.startswith(("base/", "head/")):
        side, rel = rel.split("/", 1)
    root = DIR / variant / side
    path = root / rel
    if not path.is_file():
        matches = [p for p in root.rglob(Path(rel).name)
                   if str(p.relative_to(root)).endswith(rel) and not ({"__pycache__", "node_modules"} & set(p.parts))]
        if len(matches) != 1:
            why = "no such file" if not matches else "more than one file matches; give more of the path"
            return Loc(raw, side, None, [], f"{raw}:{first} ({why} in {side}/)")
        path = matches[0]
    n = len(path.read_text(encoding="utf-8").splitlines())
    rel_path = str(path.relative_to(root))
    if first < 1 or last > n or last < first:
        return Loc(raw, side, rel_path, [], f"{raw}:{first} ({rel_path} in {side}/ has {n} lines)")
    return Loc(raw, side, rel_path, list(range(first, last + 1)), None)


# --- curator issues (salted hashes; the readable list is reviewer-only) -------------------------------

def _key(variant: str, path: str, line: int) -> str:
    return hashlib.sha256(f"rdg11|{variant}|{path}|{line}".encode()).hexdigest()[:12]


def issues_at(variant: str, loc: Loc) -> set[int]:
    if loc.problem or loc.side != "head" or not ISSUES.exists():
        return set()
    data = json.loads(ISSUES.read_text(encoding="utf-8"))[variant]
    found: set[int] = set()
    for n in loc.lines:
        found.update(data["lines"].get(_key(variant, loc.path, n), []))
    return found


def issue_count(variant: str) -> int:
    return json.loads(ISSUES.read_text(encoding="utf-8"))[variant]["issues"]


# --- commit order -----------------------------------------------------------------------------------

@dataclass
class Order:
    plan: tuple[str, str] | None  # (commit, date) where a filled plan first appears
    review: tuple[str, str] | None  # (commit, date) where a comment first appears
    position: dict[str, int]


def history() -> Order | None:
    """None if this isn't a git repository (or has no commits)."""
    if git("rev-parse", "--verify", "HEAD") is None:
        return None
    prefix = (git("rev-parse", "--show-prefix") or "").strip()
    log = git("log", "--reverse", "--format=%H %cI", "HEAD", "--", "RDG-11/REVIEW-PLAN.md", "RDG-11/REVIEW.md") or ""
    commits = [l.split(" ", 1) for l in log.splitlines() if l.strip()]
    position = {c: i for i, (c, _) in enumerate(commits)}
    plan = review = None
    for c, date in commits:
        if plan is None:
            text = git("show", f"{c}:{prefix}RDG-11/REVIEW-PLAN.md")
            if text and any(md.filled(col(r, "file")) and decision(r) for r in plan_rows(text)):
                plan = (c, date)
        if review is None:
            text = git("show", f"{c}:{prefix}RDG-11/REVIEW.md")
            if text and any(md.filled(col(r, "comment")) for r in comments(text)):
                review = (c, date)
    return Order(plan, review, position)
