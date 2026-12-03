"""The curator mutants of billing_calc, and running your characterisation cases against them.

They ship encoded (mutants.b64) so you don't read them by accident. Each one is a small change to one
rule. The honour system applies: don't decode them before you've submitted.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import zlib
from pathlib import Path

from harness.repo import REPO, node

BLOB = Path(__file__).with_name("mutants.b64")
TIMEOUT = 60


def _data(variant: str) -> dict:
    return json.loads(zlib.decompress(base64.b64decode(BLOB.read_text(encoding="ascii"))))[variant]


def material(variant: str) -> Path:
    return REPO / "RDG-08" / variant


def changed_files(variant: str) -> list[str]:
    """Shipped source files whose content isn't what was shipped."""
    root = material(variant)
    out = []
    for f, digest in _data(variant)["hashes"].items():
        p = root / f
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != digest:
            out.append(f)
    return out


def mutants(variant: str) -> list[dict]:
    return _data(variant)["mutants"]


def copy_material(variant: str, into: Path) -> Path:
    root = into / variant
    shutil.copytree(material(variant), root, ignore=shutil.ignore_patterns("__pycache__", "node_modules", "scratch"))
    return root


def apply(root: Path, m: dict) -> None:
    p = root / m["file"]
    text = p.read_text(encoding="utf-8")
    if text.count(m["old"]) != 1:
        raise RuntimeError(f"mutant {m['id']} doesn't apply to {m['file']}: has the material changed?")
    p.write_text(text.replace(m["old"], m["new"]), encoding="utf-8")


def check(variant: str, root: Path, cases: Path) -> tuple[int | None, str]:
    """Run `characterise check` on the material at root. Returns (exit code or None on timeout, output)."""
    if variant == "py":
        cmd = [sys.executable, str(root / "characterise.py"), "check", str(cases)]
    else:
        cmd = [node(), "--experimental-strip-types", "--no-warnings", str(root / "characterise.ts"), "check", str(cases)]
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        p = subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return None, f"(didn't finish within {TIMEOUT}s)"
    return p.returncode, (p.stdout + p.stderr).strip()
