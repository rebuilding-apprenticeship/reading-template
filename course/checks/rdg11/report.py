"""Write RDG-11/REVIEW-REPORT.md for your reviewer: when the plan and the review were committed, and
which of your comments land on a curator issue.

python run.py submit runs this. Run it yourself with: uv run --project course/checks python course/checks/rdg11/report.py
It isn't a score. Issue numbers refer to the curator's list, which you see after submitting.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from harness import markdown as md  # noqa: E402
from harness.repo import REPO, variant_of  # noqa: E402
from rdg11 import common as c  # noqa: E402


def main() -> int:
    try:
        variant = variant_of("RDG-11")
    except LookupError as e:
        print(e)
        return 1
    if not c.REVIEW.exists():
        print("No RDG-11/REVIEW.md yet.")
        return 1
    out = [f"# RDG-11 review report ({variant})", "", "## Commits", ""]
    order = c.history()
    if order is None:
        out.append("Not a git repository: no commit history to show.")
    else:
        plan = f"`{order.plan[0][:8]}` at {order.plan[1]}" if order.plan else "not committed"
        review = f"`{order.review[0][:8]}` at {order.review[1]}" if order.review else "not committed"
        out += [f"- Plan first committed: {plan}", f"- First commit with review comments: {review}"]
        if order.plan and order.review and order.plan[0] == order.review[0]:
            out.append("- **The plan and the first comments are in the same commit**: the history can't show the plan came first.")
    out += ["", "## Comments and curator issues", "", "| # | Location | Label | Curator issue(s) |", "|---|---|---|---|"]
    hit: set[int] = set()
    for r in c.comments(c.REVIEW.read_text(encoding="utf-8")):
        loc_text = c.col(r, "location")
        if not md.filled(loc_text):
            continue
        loc = c.resolve(variant, loc_text)
        ids = c.issues_at(variant, loc)
        hit |= ids
        mark = ", ".join(map(str, sorted(ids))) if ids else ("location doesn't resolve" if loc.problem else "none (may still be a real finding)")
        out.append(f"| {c.col(r, '#') or '?'} | {loc_text.replace('|', '/')} | {c.col(r, 'label')} | {mark} |")
    total = c.issue_count(variant)
    missed = sorted(set(range(1, total + 1)) - hit)
    out += ["", f"**Located:** {len(hit)} of {total} curator issues have a comment on one of their lines.",
            f"**Not located:** {', '.join(map(str, missed)) or 'none'}.", "",
            "Matching is by location only: a comment on the right line can still miss the point, and a good comment on a "
            "nearby line counts as none. Read the comments. Issue numbers refer to `_reference/reading/answers/RDG-11-model-answer.md`."]
    target = REPO / "RDG-11" / "REVIEW-REPORT.md"
    target.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"Wrote {target.relative_to(REPO)}: {len(hit)} of {total} curator issues located.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
