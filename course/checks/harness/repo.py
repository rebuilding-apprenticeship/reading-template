"""Where things are, and how to run the material."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]  # course/checks/harness/ -> the repository


# Most exercises ship py and ts material. RDG-09 is read in a language you don't use: go or java.
VARIANTS = {"RDG-09": ("go", "java")}


def variant_of(ex: str) -> str:
    allowed = VARIANTS.get(ex, ("py", "ts"))
    one, other = allowed
    path = REPO / ex / "VARIANT"
    if not path.exists():
        raise LookupError(
            f"{ex} hasn't been started, so the checks don't know which variant you're reading.\n"
            f"Expected: a file {ex}/VARIANT containing {one} or {other}.\n"
            f"Fix: run  python run.py start {ex} --variant {one}  (or VARIANT={other})."
        )
    value = path.read_text(encoding="utf-8").strip()
    if value not in allowed:
        raise LookupError(f"{ex}/VARIANT says '{value}'. It should say {one} or {other}. Run python run.py start {ex} --variant {one} (or {other}).")
    return value


def node() -> str:
    """The Node binary to use for TypeScript material. Needs Node 22+ for --experimental-strip-types."""
    exe = os.environ.get("NODE") or "node"
    found = shutil.which(exe)
    if not found:
        raise RuntimeError(f"Can't find Node ('{exe}'). The TypeScript variant needs Node 22 or newer on your PATH.")
    out = subprocess.run([found, "--version"], capture_output=True, text=True).stdout.strip()
    m = re.match(r"v(\d+)", out)
    if not m or int(m.group(1)) < 22:
        raise RuntimeError(
            f"Node {out or '(unknown version)'} is too old. The TypeScript variant needs Node 22 or newer "
            "(it runs .ts files with --experimental-strip-types). Install it, or set NODE=/path/to/node."
        )
    return found


def git(*args: str, cwd: Path = REPO) -> str | None:
    """git output, or None if git fails (not a repository, unknown revision…)."""
    try:
        r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    except OSError:
        return None
    return r.stdout if r.returncode == 0 else None
