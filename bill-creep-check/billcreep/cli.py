"""bill-creep: find recurring charges that quietly went up.

    bill-creep sample                      # run on the bundled synthetic data
    bill-creep my_export.csv --html out.html
    bill-creep my_export.csv --ai          # add a Claude-written action plan
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import detect, read_csv, text_report

SAMPLE = Path(__file__).parent / "sample_data" / "transactions.csv"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="bill-creep", description="Find recurring charges that quietly went up.")
    ap.add_argument("csv", help="bank export CSV, or 'sample' for the bundled synthetic data")
    ap.add_argument("--html", metavar="PATH", help="write the animated dashboard to PATH")
    ap.add_argument("--json", action="store_true", help="print machine-readable results")
    ap.add_argument("--ai", action="store_true", help="add a Claude-written action plan (needs ANTHROPIC_API_KEY)")
    a = ap.parse_args(argv)

    path = SAMPLE if a.csv == "sample" else Path(a.csv)
    label = "transactions.csv (synthetic)" if a.csv == "sample" else path.name
    try:
        rep = detect(read_csv(path))
    except (OSError, ValueError) as e:
        print(f"bill-creep: {e}", file=sys.stderr)
        return 2

    if a.json:
        from .ai import payload
        print(json.dumps(payload(rep, top=50), indent=2))
    else:
        print(text_report(rep))
    if a.html:
        from .dashboard import render_html
        Path(a.html).write_text(render_html(rep, label), encoding="utf-8")
        print(f"\nDashboard written to {a.html}")
    if a.ai:
        from .ai import explain
        try:
            print("\nAI action plan\n" + explain(rep))
        except Exception as e:  # network or key problems should not hide the offline report
            print(f"\nAI mode failed: {e}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
