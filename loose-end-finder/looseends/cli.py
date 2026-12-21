"""Command line: `loose-ends sample` or `loose-ends run LOG.csv`."""
from __future__ import annotations

import argparse
import os
import sys
from importlib import resources

from . import ai, core, report


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="loose-ends", description=(
        "Find the problems a shift log wrote up and then never mentioned again. Advisory only."))
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("sample", "run"):
        sp = sub.add_parser(name, help="run on the bundled synthetic log" if name == "sample" else "run on your own log")
        if name == "run":
            sp.add_argument("log", help="CSV with the columns timestamp, entry (others are ignored)")
        sp.add_argument("--quiet", type=int, default=core.QUIET_SHIFTS, metavar="N",
                        help="shifts without a mention before an open problem counts as gone quiet (default %(default)s)")
        sp.add_argument("--shift-hours", type=float, default=core.SHIFT_HOURS, metavar="H", help="default %(default)s")
        sp.add_argument("--day-start", type=float, default=core.DAY_START, metavar="H",
                        help="hour the first shift of the day starts (default %(default)s)")
        sp.add_argument("--ai", action="store_true",
                        help="Claude re-reads each loose end; sends those log lines to the API (needs ANTHROPIC_API_KEY)")
        sp.add_argument("--csv", metavar="OUT", help="write every problem and how it ended to a CSV")
        sp.add_argument("--html", metavar="OUT", help="write a self-contained dashboard page")
    a = p.parse_args(argv)

    sample = a.cmd == "sample"
    path = str(resources.files("looseends") / "data" / "shift_log_sample.csv") if sample else a.log
    chip = os.path.basename(path)
    try:
        r = core.analyze(core.read_log(path), a.quiet, a.shift_hours, a.day_start)
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(report.render(r, "synthetic sample" if sample else chip))
    if a.ai:
        try:
            print("\nSECOND READ (Claude, advisory)\n" + ai.second_read(r))
        except ai.AIError as e:
            print(f"\nAI mode skipped: {e}", file=sys.stderr)
    if a.csv:
        report.write_csv(r, a.csv)
        print(f"\nWrote {a.csv}")
    if a.html:
        from . import dashboard
        cmd = f"loose-ends {'sample' if sample else 'run ' + chip} --html {os.path.basename(a.html)}"
        with open(a.html, "w", encoding="utf-8") as f:
            f.write(dashboard.render_html(r, chip, cmd, sample))
        print(f"\nWrote {a.html}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
