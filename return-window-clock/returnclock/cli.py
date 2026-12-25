"""Command line: `return-clock INBOX --policies policies.csv [--today YYYY-MM-DD] [--html out.html]`.

`return-clock sample` runs the bundled synthetic inbox as of Sat Dec 26, 2026.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import analyze, format_report, load_orders, load_policies, parse_date, today_default

SAMPLE = Path(__file__).parent / "sample_data"
SAMPLE_TODAY = "2026-12-26"


def to_json(r) -> dict:
    return {"today": r.today.isoformat(), "items": [
        {"item": ln.item.name, "store": ln.store, "price": ln.item.price, "category": ln.item.category,
         "ordered": ln.order.ordered.isoformat(), "deadline": ln.deadline.isoformat() if ln.deadline else None,
         "days_left": ln.days_left, "status": ln.status, "why": ln.reasons} for ln in r.lines]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="return-clock", description="See which return deadlines close first.")
    ap.add_argument("inbox", help="folder of saved order and delivery emails (.txt/.eml), or 'sample'")
    ap.add_argument("--policies", help="CSV of store return rules (default: policies.csv inside the inbox's parent)")
    ap.add_argument("--today", help="pretend today is YYYY-MM-DD (default: real today; sample: 2026-12-26)")
    ap.add_argument("--html", metavar="PATH", help="also write the self-contained dashboard here")
    ap.add_argument("--json", action="store_true", help="print JSON instead of text")
    ap.add_argument("--ai", action="store_true", help="use Claude for emails the rules cannot read (needs ANTHROPIC_API_KEY)")
    ap.add_argument("--ai-all", action="store_true", help="use Claude for every email")
    a = ap.parse_args(argv)

    sample = a.inbox == "sample"
    inbox = SAMPLE / "inbox" if sample else Path(a.inbox)
    if not inbox.is_dir():
        ap.error(f"inbox folder not found: {inbox}")
    pol = Path(a.policies) if a.policies else (SAMPLE / "policies.csv" if sample else inbox.parent / "policies.csv")
    if not pol.is_file():
        ap.error(f"policies file not found: {pol} (pass --policies)")
    rules = load_policies(pol)
    today = parse_date(a.today) if a.today else (parse_date(SAMPLE_TODAY) if sample else today_default())

    parser = None
    if a.ai or a.ai_all:
        from .ai import make_parser
        parser = make_parser([r.category for r in rules if r.category != "*"], everything=a.ai_all)
    orders, skipped = load_orders(inbox, parser) if parser else load_orders(inbox)
    report = analyze(orders, rules, today, skipped)

    print(json.dumps(to_json(report), indent=2) if a.json else format_report(report))
    if a.html:
        from .dashboard import render_html
        src = "sample inbox" if sample else inbox.name
        Path(a.html).write_text(render_html(report, f"{src} · {len(list(inbox.glob('*')))} emails"), encoding="utf-8")
        print(f"\nDashboard written to {a.html}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
