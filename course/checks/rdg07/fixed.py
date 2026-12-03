"""The fixed build of the pool, used only to run your demonstration against.

It ships encoded (fixed.b64) so you don't read the fix by accident before writing up the race.
The honour system applies: don't decode it before you've submitted.
"""

from __future__ import annotations

import base64
import json
import zlib
from pathlib import Path

BLOB = Path(__file__).with_name("fixed.b64")


def files(variant: str) -> dict[str, str]:
    data = json.loads(zlib.decompress(base64.b64decode(BLOB.read_text(encoding="ascii"))))
    return data[variant]


def install(variant: str, root: Path) -> None:
    """Overwrite the pool's files under `root` (a copy of RDG-07/<variant>) with the fixed build."""
    for rel, text in files(variant).items():
        (root / rel).write_text(text, encoding="utf-8")
