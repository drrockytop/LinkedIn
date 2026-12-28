"""Command line: fix-hold sample | fix-hold run CAS.csv DEFECTS.csv [options]"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from importlib import resources
from pathlib import Path

from . import core


def _sample_paths() -> tuple[Path, Path]:
    d = resources.files("fixhold") / "data"
    return Path(str(d / "sample_cas.csv")), Path(str(d / "sample_defects.csv"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="fix-hold", description=(
        "Sort corrective actions by fix strength and check whether the defect came back. "
        "Advisory only: reads two CSV files and prints a report."))
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sample", help="run on the bundled synthetic sample")
    r = sub.add_parser("run", help="run on your own files")
    r.add_argument("cas", help="corrective actions CSV: ca_id,opened,closed,station,defect,root_cause,action")
    r.add_argument("defects", help="defect log CSV: date,station,defect[,qty]")
    for p in (sub.choices["sample"], r):
        p.add_argument("--window", type=int, default=core.WINDOW_DAYS, help="days before/after to compare (default 90)")
        p.add_argument("--html", metavar="PATH", help="write the animated dashboard")
        p.add_argument("--csv", metavar="PATH", help="write every CA with its level and status")
        p.add_argument("--json", action="store_true", help="print the summary as JSON")
        p.add_argument("--ai", action="store_true", help=(
            "ask Claude (ANTHROPIC_API_KEY) for review questions; sends the text of up to 12 CAs to the API"))
    a = ap.parse_args(argv)

    cas_path, def_path = _sample_paths() if a.cmd == "sample" else (Path(a.cas), Path(a.defects))
    source = "sample (synthetic)" if a.cmd == "sample" else cas_path.name
    try:
        cas, defects = core.load_cas(cas_path), core.load_defects(def_path)
        rep = core.check(cas, defects, window=a.window)
    except (OSError, ValueError) as e:
        print(f"fix-hold: {e}", file=sys.stderr)
        return 2

    ai_notes: dict[str, dict] = {}
    if a.ai:
        from . import ai
        try:
            ai_notes = ai.review(rep.cas)
        except Exception as e:  # network, key, or reply problems: report and carry on offline
            print(f"fix-hold: AI step failed ({e}); showing the offline report", file=sys.stderr)
        overrides = {k: v["level"] for k, v in ai_notes.items() if v.get("level")}
        unclear = {c.ca_id for c in rep.cas if c.level == "Unclear"}
        if overrides.keys() & unclear:
            rep = core.check(cas, defects, window=a.window, overrides={k: overrides[k] for k in unclear & overrides.keys()})

    if a.json:
        print(json.dumps(core.summary(rep), indent=2))
    else:
        print(core.report_text(rep, source))
        if ai_notes:
            print("\nAI REVIEW QUESTIONS (Claude; check before using)")
            for cid, v in ai_notes.items():
                print(f"  {cid}: {v['question']}")
    if a.csv:
        with open(a.csv, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["ca_id", "closed", "station", "defect", "level", "status", "before_90d", "after_90d",
                        "first_repeat_days", "first_look"])
            for c in rep.cas:
                w.writerow([c.ca_id, c.closed, c.station, c.defect, c.level, c.status, c.before_count,
                            c.back_count, c.back_days if c.back_days is not None else "", core.first_look(c)])
    if a.html:
        from .dashboard import render_html
        cmd = "fix-hold sample" if a.cmd == "sample" else f"fix-hold run {cas_path.name} {def_path.name}"
        Path(a.html).write_text(render_html(rep, source, cmd + f" --html {Path(a.html).name}"), encoding="utf-8")
        print(f"\ndashboard: {a.html}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
