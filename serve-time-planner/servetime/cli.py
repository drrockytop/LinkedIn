"""Command line: serve-time plan | parse."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .model import PlanError, load_csv, load_text, parse_clock, to_csv
from .report import render_json, render_text
from .scheduler import Kitchen, schedule


def _sample(name: str) -> str:
    local = Path(__file__).resolve().parent.parent / "samples" / name
    if not local.exists():
        raise PlanError(f"sample file not found at {local}; run from the tool folder")
    return local.read_text(encoding="utf-8")


def cmd_plan(args) -> int:
    dishes = load_text(_sample("dinner.csv")) if args.csv == "sample" else load_csv(args.csv)
    kitchen = Kitchen(racks=args.racks, burners=args.burners, cooks=args.cooks,
                      temp_tolerance=args.tolerance)
    plan = schedule(dishes, parse_clock(args.serve), parse_clock(args.start), kitchen)
    print(render_json(plan) if args.json else render_text(plan, kitchen))
    if args.strict and any(f.level == "ISSUE" for f in plan.findings):
        return 1
    return 0


def cmd_parse(args) -> int:
    text = _sample("recipes.txt") if args.file == "sample" else Path(args.file).read_text(encoding="utf-8")
    if args.ai:
        from .ai import parse_with_claude
        rows, skipped = parse_with_claude(text), []
    else:
        from .parse import parse_recipes
        rows, skipped = parse_recipes(text)
    out = to_csv(rows)
    if args.output:
        Path(args.output).write_text(out, encoding="utf-8")
        print(f"wrote {len(rows)} steps to {args.output}")
    else:
        sys.stdout.write(out)
    for line in skipped:
        print(f"skipped (no time found): {line}", file=sys.stderr)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="serve-time",
                                description="Back-schedule a meal from serving time.")
    sub = p.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("plan", help="schedule a CSV of cooking steps")
    pl.add_argument("csv", help="path to a steps CSV, or 'sample'")
    pl.add_argument("--serve", default="17:00", help="serving time HH:MM (default 17:00)")
    pl.add_argument("--start", default="09:00", help="kitchen opens HH:MM (default 09:00)")
    pl.add_argument("--racks", type=int, default=2, help="oven racks (default 2)")
    pl.add_argument("--burners", type=int, default=4, help="stovetop burners (default 4)")
    pl.add_argument("--cooks", type=int, default=1, help="people doing active work (default 1)")
    pl.add_argument("--tolerance", type=int, default=25,
                    help="oven items within this many F can share (default 25)")
    pl.add_argument("--json", action="store_true", help="JSON output")
    pl.add_argument("--strict", action="store_true", help="exit 1 if any ISSUE")
    pl.set_defaults(func=cmd_plan)
    pa = sub.add_parser("parse", help="turn recipe text into a steps CSV")
    pa.add_argument("file", help="recipe text file, or 'sample'")
    pa.add_argument("-o", "--output", help="write CSV here instead of stdout")
    pa.add_argument("--ai", action="store_true", help="use Claude (needs ANTHROPIC_API_KEY)")
    pa.set_defaults(func=cmd_parse)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (PlanError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
