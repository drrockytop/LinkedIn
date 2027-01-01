"""Command line: `streak-break LOG.csv [--html out.html] [--json] [--ai]`.

`streak-break sample` runs the bundled synthetic log (four habits, eight weeks).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import LONG_BREAK, analyze, format_report, load_log

SAMPLE = Path(__file__).parent / "sample_data" / "habits.csv"


def to_json(r) -> dict:
    return {"start": r.start.isoformat(), "end": r.end.isoformat(), "checkins": r.checkins, "done": r.done,
            "back_after_1": r.back_after(1), "back_after_2": r.back_after(2), "long_break_days": LONG_BREAK,
            "long_breaks": [{"habit": x.habit, "start": x.start.isoformat(), "days": x.length, "reason": x.first_reason}
                            for x in r.long_runs],
            "habits": [vars(h) for h in r.habits], "reasons": dict(r.reasons),
            "weekday_miss_pct": [round(v, 1) for v in r.weekday_miss]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="streak-break", description="Find where your habits actually break.")
    ap.add_argument("log", help="CSV with date, habit, done, note columns, or 'sample'")
    ap.add_argument("--html", metavar="PATH", help="also write the self-contained dashboard here")
    ap.add_argument("--json", action="store_true", help="print JSON instead of text")
    ap.add_argument("--ai", action="store_true", help="use Claude to sort skip notes into reasons (needs ANTHROPIC_API_KEY)")
    a = ap.parse_args(argv)

    sample = a.log == "sample"
    path = SAMPLE if sample else Path(a.log)
    if not path.is_file():
        ap.error(f"log file not found: {path}")
    try:
        log, skipped = load_log(path)
    except ValueError as e:
        ap.error(str(e))
    if not log:
        ap.error("no readable rows in the log")
    classifier = None
    if a.ai:
        from .ai import make_classifier
        classifier = make_classifier([d.note for days in log.values() for d in days if not d.done])
    report = analyze(log, skipped, classifier)

    print(json.dumps(to_json(report), indent=2) if a.json else format_report(report))
    if a.html:
        from .dashboard import render_html
        src = "sample habits.csv" if sample else path.name
        Path(a.html).write_text(render_html(report, f"{src} · {report.checkins} check-ins"), encoding="utf-8")
        print(f"\nDashboard written to {a.html}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
