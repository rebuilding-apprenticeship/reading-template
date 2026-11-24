"""Run RDG-02 test files against the implementation or an alternative build, and read the results."""

from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from harness.repo import REPO, node

GIVEN = {
    "py": ["tests/conftest.py", "tests/test_ratelimit.py"],
    "ts": ["tests/rateLimiter.test.ts", "tests/helpers.ts", "tests/subject.ts"],
}
GIVEN_TESTS = {"py": "tests/test_ratelimit.py", "ts": "tests/rateLimiter.test.ts"}
NEW = {"py": "tests/test_gaps.py", "ts": "tests/gaps.test.ts"}
IMPL_FILE = {"py": "ratelimit.py", "ts": "rateLimiter.ts"}
GAP_REF = re.compile(r"gap\s*#?\s*(\d+)", re.I)


def material(variant: str) -> Path:
    return REPO / "RDG-02" / variant


@dataclass
class Result:
    passed: dict[str, bool]  # test id → passed
    output: str


def run(variant: str, test_files: list[str], impl_dir: Path | None = None) -> Result:
    """Run the given test files (relative to RDG-02/<variant>) against impl_dir (default: impl/)."""
    cwd = material(variant)
    env = {**os.environ}
    if impl_dir is not None:
        env["RDG02_IMPL"] = str(impl_dir)
    else:
        env.pop("RDG02_IMPL", None)
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "report.xml"
        if variant == "py":
            cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={report}", *test_files]
        else:
            cmd = [node(), "--experimental-strip-types", "--no-warnings", "--test", "--test-reporter=junit",
                   f"--test-reporter-destination={report}", *test_files]
        proc = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=120)
        output = proc.stdout + proc.stderr
        if not report.exists():
            return Result({}, output)
        root = ET.parse(report).getroot()
    passed = {}
    for case in root.iter("testcase"):
        name = case.get("name", "")
        cls = case.get("classname", "")
        tid = name if variant == "py" else (f"{cls} > {name}" if cls and cls != "test" else name)
        bad = case.find("failure") is not None or case.find("error") is not None or case.get("failure")
        if case.find("skipped") is not None:
            continue
        passed[tid] = not bad
    return Result(passed, output)


def build_alternatives(variant: str, into: Path) -> list[tuple[str, Path]]:
    """Make each alternative build in its own directory under `into`."""
    impl = material(variant) / "impl"
    spec = json.loads((impl / "alternatives.json").read_text(encoding="utf-8"))
    source = (impl / IMPL_FILE[variant]).read_text(encoding="utf-8")
    out = []
    for alt in spec["alternatives"]:
        text = source
        for find, repl in alt["replace"]:
            if find not in text:
                raise RuntimeError(f"alternative {alt['name']} no longer applies to impl/{IMPL_FILE[variant]}")
            text = text.replace(find, repl)
        d = into / alt["name"]
        d.mkdir(parents=True)
        (d / IMPL_FILE[variant]).write_text(text, encoding="utf-8")
        out.append((alt["name"], d))
    return out


def gap_refs(variant: str, tid: str) -> list[int]:
    """Gap numbers a new test says it closes: from its name (and, in Python, its docstring and comments)."""
    found = [int(n) for n in GAP_REF.findall(tid)]
    if variant == "py":
        base = tid.split("[")[0]
        path = material(variant) / NEW[variant]
        try:
            source = path.read_text(encoding="utf-8")
            tree = ast.parse(source)
        except (OSError, SyntaxError):
            return found
        lines = source.splitlines()
        for node_ in ast.walk(tree):
            if isinstance(node_, (ast.FunctionDef, ast.AsyncFunctionDef)) and node_.name == base:
                doc = ast.get_docstring(node_) or ""
                start = min([d.lineno for d in node_.decorator_list] + [node_.lineno]) - 1
                above = []
                i = start - 1
                while i >= 0 and lines[i].strip().startswith("#"):
                    above.append(lines[i])
                    i -= 1
                body = "\n".join(lines[node_.lineno - 1 : node_.end_lineno])
                comments = "\n".join(l for l in body.splitlines() if l.strip().startswith("#"))
                found += [int(n) for n in GAP_REF.findall(doc + "\n" + "\n".join(above) + "\n" + comments)]
    return found
