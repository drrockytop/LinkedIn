"""buried-ask: how many words does a reader get through before your email asks for anything?

    buried-ask sample --html dashboard.html    # bundled synthetic emails
    buried-ask draft.txt                       # one draft: verdict plus an ask-first version
    pbpaste | buried-ask -                     # whatever is on the clipboard (macOS)
    buried-ask Sent.mbox --html sent.html      # your sent mail, e.g. from Google Takeout
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .core import LIMIT, analyze_all
from .load import load
from .report import batch_text, single_text

SAMPLE = Path(__file__).parent / "data" / "sent_sample.mbox"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="buried-ask", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", help="'sample', '-', or a .mbox, .eml, .txt file or a folder of them")
    ap.add_argument("--html", metavar="PATH", help="write the animated dashboard to PATH")
    ap.add_argument("--limit", type=int, default=LIMIT, help=f"words before an ask counts as buried (default {LIMIT})")
    ap.add_argument("--from", dest="sender", default="", metavar="TEXT", help="only mail whose From contains TEXT")
    ap.add_argument("--ai", action="store_true", help="Claude rewrites the 3 deepest (sends their text; needs ANTHROPIC_API_KEY)")
    a = ap.parse_args(argv)
    sample = a.source == "sample"
    try:
        rep = analyze_all(load(str(SAMPLE) if sample else a.source, a.sender), a.limit)
    except (OSError, ValueError) as e:
        print(f"buried-ask: {e}", file=sys.stderr)
        return 2

    print(single_text(rep.results[0], a.limit) if len(rep.results) == 1 else batch_text(rep))
    if a.html:
        from .dashboard import render_html
        if not rep.asking:
            print("buried-ask: no asks found, so there is nothing to chart", file=sys.stderr)
            return 1
        Path(a.html).write_text(render_html(rep, "sample" if sample else Path(a.source).name, sample), encoding="utf-8")
        print(f"\nDashboard written to {a.html}")
    if a.ai:
        from .ai import rewrite
        try:
            print("\nClaude rewrites\n\n" + rewrite(rep))
        except Exception as e:  # a key or network problem should not hide the offline report
            print(f"\nburied-ask: AI mode failed: {e}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
