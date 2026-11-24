"""Characterisation tests for billing_calc: pin down what the code does today, right or wrong.

    python3 characterise.py record [cases.json]   fill in "expected" for each case that has none
    python3 characterise.py check  [cases.json]   run every case and report any that differ

The cases file (default: RDG-08/cases.json) is a JSON list. Each case is
    {"name": "...", "input": <an invoice, or a list of invoices for a run>, "expected": <output>}
`record` writes the current output into "expected" for cases where it is missing or null, and
leaves the others alone. To re-record a case, set its "expected" to null.
Each case is calculated in a fresh invoice run.
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from run import compute, dump  # noqa: E402

DEFAULT = HERE.parent / "cases.json"
MAX_DIFFS = 8


def load(path: Path) -> list:
    try:
        cases = json.loads(path.read_text(encoding="utf-8"))
    except OSError:
        raise SystemExit(f"No cases file at {path}. Create it (python run.py start RDG-08 does).")
    except json.JSONDecodeError as e:
        raise SystemExit(f"{path} isn't valid JSON: {e}")
    if not isinstance(cases, list):
        raise SystemExit(f"{path} should hold a JSON list of cases, not a {type(cases).__name__}.")
    for i, c in enumerate(cases, 1):
        if not isinstance(c, dict) or "input" not in c:
            raise SystemExit(f"Case {i} in {path} has no \"input\". Each case is {{\"name\", \"input\", \"expected\"}}.")
    return cases


def name(c: dict, i: int) -> str:
    return str(c.get("name") or f"case {i}")


def diffs(want, got, path: str = "") -> list[str]:
    if isinstance(want, dict) and isinstance(got, dict):
        out = []
        for k in list(want) + [k for k in got if k not in want]:
            p = f"{path}.{k}" if path else k
            if k not in got:
                out.append(f"{p}: expected {short(want[k])}, but it's missing")
            elif k not in want:
                out.append(f"{p}: not expected, got {short(got[k])}")
            else:
                out += diffs(want[k], got[k], p)
        return out
    if isinstance(want, list) and isinstance(got, list):
        out = []
        for i in range(max(len(want), len(got))):
            p = f"{path}[{i}]"
            if i >= len(got):
                out.append(f"{p}: expected {short(want[i])}, but it's missing")
            elif i >= len(want):
                out.append(f"{p}: not expected, got {short(got[i])}")
            else:
                out += diffs(want[i], got[i], p)
        return out
    if want == got and type(want) is type(got):
        return []
    return [f"{path or '(output)'}: expected {short(want)}, got {short(got)}"]


def short(v) -> str:
    s = json.dumps(v, ensure_ascii=False)
    return s if len(s) <= 70 else s[:67] + "..."


def record(path: Path) -> int:
    cases = load(path)
    added = 0
    for c in cases:
        if c.get("expected") is None:
            c["expected"] = compute(c["input"])
            added += 1
    path.write_text(dump(cases) + "\n", encoding="utf-8")
    print(f"Recorded {added} case(s); {len(cases) - added} already had an expected output. Wrote {path}.")
    if added:
        print("Read what was recorded before you trust it: it is what the code does, not what it should do.")
    return 0


def check(path: Path) -> int:
    cases = load(path)
    failed = 0
    for i, c in enumerate(cases, 1):
        if c.get("expected") is None:
            failed += 1
            print(f"NOT RECORDED  {name(c, i)}: no expected output yet (run record)")
            continue
        found = diffs(c["expected"], compute(c["input"]))
        if found:
            failed += 1
            print(f"DIFFERS       {name(c, i)}")
            for line in found[:MAX_DIFFS]:
                print(f"                {line}")
            if len(found) > MAX_DIFFS:
                print(f"                ... and {len(found) - MAX_DIFFS} more")
    print(f"{len(cases)} case(s): {len(cases) - failed} pass, {failed} fail.")
    return 1 if failed else 0


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("record", "check") or len(argv) > 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    path = Path(argv[1]) if len(argv) == 2 else DEFAULT
    try:
        return record(path) if argv[0] == "record" else check(path)
    except SystemExit as e:
        print(e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
