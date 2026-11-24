"""Run billing_calc on one JSON input and print the result as JSON.

    python3 run.py input.json      (or - to read stdin)

The input is one invoice (a JSON object), or an invoice run (a JSON list of invoices, calculated
in order in one run). The output is the invoice, or the list of invoices. An invoice the code
rejects comes out as {"error": "..."}.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import billing_calc  # noqa: E402


def compute(data):
    """The output for one input: an invoice, or a list of them for an invoice run."""
    if isinstance(data, list):
        return billing_calc.run(data)
    return billing_calc.run([data])[0]


def dump(obj) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False)


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: python3 run.py <input.json | ->", file=sys.stderr)
        return 2
    try:
        text = sys.stdin.read() if argv[0] == "-" else Path(argv[0]).read_text(encoding="utf-8")
    except OSError as e:
        print(f"can't read {argv[0]}: {e.strerror}", file=sys.stderr)
        return 2
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        print(f"{argv[0]} isn't valid JSON: {e}", file=sys.stderr)
        return 2
    try:
        out = compute(data)
    except Exception as e:  # the code under test crashed: say so, without a traceback
        print(f"billing_calc crashed: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    print(dump(out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
