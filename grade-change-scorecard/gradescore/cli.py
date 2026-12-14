"""Command line: `grade-scorecard sample` or `grade-scorecard run LOG.csv --grades GRADES.csv`."""
from __future__ import annotations

import argparse
import sys
from importlib import resources

from . import ai, core, report


def data_path(name: str) -> str:
    return str(resources.files("gradescore") / "data" / name)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="grade-scorecard", description=(
        "Score every paper machine grade change against the best run of the same change. Advisory only."))
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("sample", "run"):
        sp = sub.add_parser(name, help="run on the bundled synthetic week" if name == "sample"
                            else "run on your own scanner log CSV")
        if name == "run":
            sp.add_argument("log", help="CSV: timestamp, grade, basis_weight_gsm, moisture_pct [, machine, crew]")
            sp.add_argument("--grades", required=True,
                            help="CSV: grade, bw_target, bw_tol, moisture_target, moisture_tol, tons_per_hour")
        sp.add_argument("--ai", action="store_true", help="add a Claude-written meeting brief (needs ANTHROPIC_API_KEY)")
        sp.add_argument("--csv", metavar="OUT", help="write every scored change to a CSV")
        sp.add_argument("--html", metavar="OUT", help="write a self-contained dashboard page")
    args = p.parse_args(argv)

    if args.cmd == "sample":
        log, grades, title, chip = (data_path("pm3_scanner_sample.csv"), data_path("grades_sample.csv"),
                                    "synthetic sample", "pm3_scanner_sample.csv")
    else:
        log, grades, title, chip = args.log, args.grades, args.log, args.log.replace("\\", "/").split("/")[-1]
    try:
        machine, samples = core.read_log(log)
        sc = core.analyze(machine, samples, core.read_grades(grades))
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(report.render(sc, title))
    if args.ai:
        try:
            print("\nAI BRIEF (Claude, advisory)\n" + ai.brief(sc))
        except ai.AIError as e:
            print(f"\nAI mode skipped: {e}", file=sys.stderr)
    if args.csv:
        report.write_csv(sc, args.csv)
        print(f"\nWrote {args.csv}")
    if args.html:
        from . import dashboard
        cmd = "grade-scorecard " + ("sample" if args.cmd == "sample" else f"run {chip} --grades ...") + f" --html {args.html.split('/')[-1]}"
        with open(args.html, "w", encoding="utf-8") as f:
            f.write(dashboard.render_html(sc, samples, chip, cmd))
        print(f"\nWrote {args.html}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
