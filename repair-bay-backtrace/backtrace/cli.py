"""Command line: `backtrace sample` or `backtrace run LOG.csv`."""

import argparse
import sys
from importlib import resources

from . import ai, core, report


def sample_path():
    return str(resources.files("backtrace") / "data" / "repair_log_sample.csv")


def main(argv=None):
    p = argparse.ArgumentParser(prog="backtrace", description=(
        "Map end-of-line repair notes back to the responsible station and "
        "flag repeat defects. Advisory only."))
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("sample", "run"):
        sp = sub.add_parser(name, help="run on the bundled synthetic log" if name == "sample"
                            else "run on your own repair log CSV")
        if name == "run":
            sp.add_argument("log", help="CSV with columns seq, shift, found_at, note")
        sp.add_argument("--ai", action="store_true",
                        help="ask Claude to place review-queue notes (needs ANTHROPIC_API_KEY)")
        sp.add_argument("--csv", metavar="OUT", help="write every classified note to a CSV")
        sp.add_argument("--html", metavar="OUT", help="write a self-contained dashboard page")
    args = p.parse_args(argv)

    path = sample_path() if args.cmd == "sample" else args.log
    title = "Line A synthetic sample" if args.cmd == "sample" else path
    try:
        rows = core.classify_rows(core.read_log(path))
    except (OSError, ValueError) as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    if args.ai:
        try:
            n = ai.resolve(rows)
            print("AI mode: Claude placed %d review-queue note(s).\n" % n)
        except ai.AIError as e:
            print("AI mode skipped: %s\n" % e, file=sys.stderr)
    print(report.render(rows, title))
    if args.csv:
        report.write_csv(rows, args.csv)
        print("\nWrote %s" % args.csv)
    if args.html:
        from . import dashboard
        cmd = "backtrace %s --html %s" % ("sample" if args.cmd == "sample" else "run " + path, args.html)
        with open(args.html, "w", encoding="utf-8") as f:
            f.write(dashboard.render_html(rows, title, cmd))
        print("\nWrote %s" % args.html)
    return 0


if __name__ == "__main__":
    sys.exit(main())
