"""Write RDG-04/TRACE-REPORT.md for your reviewer: how much of the reference path your trace covers.

python run.py submit runs this. Run it yourself with: uv run --project course/checks python course/checks/rdg04/report.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from harness.repo import REPO, variant_of  # noqa: E402
from rdg04 import common  # noqa: E402


def main() -> int:
    try:
        variant = variant_of("RDG-04")
    except LookupError as e:
        print(e)
        return 1
    if not common.READING.exists():
        print("No RDG-04/READING.md yet.")
        return 1
    text = common.READING.read_text(encoding="utf-8")
    found = common.endpoint_of(text)
    if len(found) != 1:
        print("READING.md doesn't name exactly one endpoint; no report written.")
        return 1
    endpoint = found[0]
    lines = [f"# RDG-04 trace report ({variant}, {common.ENDPOINTS[endpoint]})", ""]
    lines += ["| # | Hop (your words, shortened) | References | On the reference path |", "|---|---|---|---|"]
    hit_all: set[int] = set()
    for n, item in enumerate(common.chain_items(text), 1):
        refs = common.refs_in(variant, item)
        hops = set()
        for r in refs:
            if r.problem is None:
                hops |= common.hops_hit(variant, endpoint, r)
        hit_all |= hops
        short = item.replace("|", "\\|")
        short = short if len(short) <= 70 else short[:67] + "…"
        mark = ("yes: hop " + ", ".join(str(h) for h in sorted(hops))) if hops else ("no" if refs else "no reference")
        lines.append(f"| {n} | {short} | {', '.join(r.raw for r in refs) or '—'} | {mark} |")
    total, _ = common.reference(variant, endpoint)
    missed = sorted(set(range(1, total + 1)) - hit_all)
    lines += ["", f"**Coverage:** {len(hit_all)} of {total} reference hops ({len(hit_all) / total:.0%}).",
              f"**Reference hops not reached:** {', '.join(map(str, missed)) or 'none'}.",
              "", "Hop numbers refer to `_reference/reading/rdg04/path.json` (reviewers only)."]
    out = REPO / "RDG-04" / "TRACE-REPORT.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {out.relative_to(REPO)}: {len(hit_all)} of {total} hops.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
