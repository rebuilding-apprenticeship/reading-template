"""Run RDG-06 test files against the generated code or the corrected build, and read the results."""

from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zlib
from dataclasses import dataclass
from pathlib import Path

from harness.repo import REPO, node

HERE = Path(__file__).resolve().parent
GIVEN_TESTS = {"py": "tests/test_sync.py", "ts": "tests/sync.test.ts"}
NEW = {"py": "tests/test_issues.py", "ts": "tests/issues.test.ts"}
ISSUE_REF = re.compile(r"issue[\s_#-]*(\d+)", re.I)


def material(variant: str) -> Path:
    return REPO / "RDG-06" / variant


@dataclass
class Result:
    passed: dict[str, bool]  # test id → passed
    output: str


def run(variant: str, test_files: list[str], impl_dir: Path | None = None) -> Result:
    """Run test files (relative to RDG-06/<variant>) against impl_dir (default: the generated code)."""
    cwd = material(variant)
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    env.pop("RDG06_IMPL", None)
    if impl_dir is not None:
        env["RDG06_IMPL"] = str(impl_dir)
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "report.xml"
        if variant == "py":
            cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={report}", *test_files]
        else:
            cmd = [node(), "--experimental-strip-types", "--no-warnings", "--test", "--test-reporter=junit",
                   f"--test-reporter-destination={report}", *test_files]
        try:
            proc = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired:
            return Result({}, "the tests didn't finish within 120 s")
        output = proc.stdout + proc.stderr
        if not report.exists():
            return Result({}, output)
        root = ET.parse(report).getroot()
    passed = {}
    for case in root.iter("testcase"):
        if case.find("skipped") is not None:
            continue
        name, cls = case.get("name", ""), case.get("classname", "")
        tid = name if variant == "py" else (f"{cls} > {name}" if cls and cls != "test" else name)
        passed[tid] = case.find("failure") is None and case.find("error") is None
    return Result(passed, output)


def corrected(variant: str, into: Path) -> Path:
    """Unpack the corrected build into `into`/crmsync and return `into` (the RDG06_IMPL directory).

    The corrected build ships encoded so it isn't read by accident. Please don't decode it
    before you've submitted: reading the fixes first turns this into a different exercise.
    """
    builds = json.loads(zlib.decompress(base64.b64decode((HERE / "corrected.b64").read_text())))
    pkg = into / "crmsync"
    pkg.mkdir(parents=True, exist_ok=True)
    for name, text in builds[variant].items():
        (pkg / name).write_text(text, encoding="utf-8")
    return into


def issue_refs(variant: str, tid: str) -> list[int]:
    """Issue numbers a test says it exposes: from its name (and, in Python, its docstring)."""
    found = [int(n) for n in ISSUE_REF.findall(tid)]
    if variant == "py":
        import ast

        base = tid.split("[")[0]
        try:
            tree = ast.parse((material(variant) / NEW[variant]).read_text(encoding="utf-8"))
        except (OSError, SyntaxError):
            return found
        for fn in ast.walk(tree):
            if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and fn.name == base:
                found += [int(n) for n in ISSUE_REF.findall(ast.get_docstring(fn) or "")]
    return found
