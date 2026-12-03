"""Reading RDG-01's deliverables: READING files, prediction tables, harness logs."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from harness import markdown as md
from harness.repo import REPO, git

FUNCTIONS = {"lru": "the LRU cache", "retry": "the retry helper", "tokenizer": "the config tokenizer"}
TEMPLATE = (REPO / "RDG-01" / "READING-function-template.md").read_text(encoding="utf-8")

# heading keywords → what the section is called in the brief
SECTIONS = {
    ("one sentence",): "One sentence",
    ("contract",): "Contract",
    ("orient",): "1. Orient",
    ("state",): "3. State",
    ("failure", "assumption"): "4. Failure points & assumptions",
    ("prediction",): "Predictions",
    ("surprise",): "One surprise",
    ("dont understand", "do not understand", "not understand"): "I don't understand yet",
}


def reading_path(fn: str):
    return REPO / "RDG-01" / f"READING-{fn}.md"


def is_example(name: str) -> bool:
    return name.strip("` ").lower().startswith("example")


def predictions(text: str) -> list[dict[str, str]]:
    sec = md.find(md.sections(text), "prediction")
    if sec is None:
        return []
    rows = md.table(sec)
    out = []
    for r in rows:
        case = r.get("case", "").strip("` ")
        if not case or is_example(case) or not md.filled(case):
            continue
        out.append({"case": case, "input": r.get("input", ""), "predicted": r.get("predicted", ""),
                    "actual": r.get("actual", ""), "right": r.get("right", "")})
    return out


@dataclass
class Run:
    header: str
    commit: str
    uncommitted: bool
    results: dict[str, str] = field(default_factory=dict)


def runs(fn: str) -> list[Run]:
    path = REPO / "RDG-01" / "runs" / f"{fn}.txt"
    if not path.exists():
        return []
    out: list[Run] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# run "):
            commit = re.search(r"commit=(\S+)", line)
            dirty = re.search(r"uncommitted=(\S+)", line)
            out.append(Run(line, commit.group(1) if commit else "none", bool(dirty and dirty.group(1) == "yes")))
        elif line.startswith("case ") and out:
            _, name, rest = line.split(" ", 2)
            out[-1].results[name] = rest
    return out


def committed_reading(commit: str, fn: str) -> str | None:
    return git("show", f"{commit}:RDG-01/READING-{fn}.md")
