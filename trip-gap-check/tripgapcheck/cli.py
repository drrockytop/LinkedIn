"""Command line entry point: trip-gap-check."""
from __future__ import annotations

import argparse
import sys
from importlib import resources

from . import __version__
from .checks import Settings, Trip
from .model import ItineraryError, load, parse_rows
from .report import render_json, render_text


def _sample_text() -> str:
    return resources.files("tripgapcheck").joinpath("sample_trip.csv").read_text(encoding="utf-8")


def cmd_check(args: argparse.Namespace) -> int:
    if args.itinerary == "sample":
        bookings, source = parse_rows(_sample_text()), "sample_trip.csv (synthetic)"
    else:
        bookings, source = load(args.itinerary), args.itinerary
    settings = Settings(args.min_connection, args.min_airport_change)
    trip = Trip(bookings, settings)
    findings = trip.run()
    print(render_json(trip, findings) if args.json else render_text(trip, findings, source), end="")
    return 1 if args.strict and any(f.severity == "ISSUE" for f in findings) else 0


def cmd_parse(args: argparse.Namespace) -> int:
    from .ai import extract_csv  # imported here so offline use never touches it

    with open(args.confirmations, encoding="utf-8") as fh:
        csv_text = extract_csv(fh.read())
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(csv_text)
        print(f"Wrote {args.output}. Review it, then run: trip-gap-check check {args.output}")
    else:
        print(csv_text, end="")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="trip-gap-check",
                                description="Find gaps and booking mistakes in a trip itinerary.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command", required=True)

    c = sub.add_parser("check", help="check an itinerary CSV (offline)")
    c.add_argument("itinerary", help="path to itinerary CSV, or 'sample'")
    c.add_argument("--json", action="store_true", help="JSON output")
    c.add_argument("--strict", action="store_true", help="exit 1 if any ISSUE is found")
    c.add_argument("--min-connection", type=int, default=60, metavar="MIN",
                   help="minutes needed at the same airport/station (default 60)")
    c.add_argument("--min-airport-change", type=int, default=180, metavar="MIN",
                   help="minutes needed to change airports in one city (default 180)")
    c.set_defaults(func=cmd_check)

    a = sub.add_parser("parse", help="AI mode: confirmation emails -> itinerary CSV")
    a.add_argument("confirmations", help="text file of pasted confirmation emails")
    a.add_argument("-o", "--output", help="write CSV here instead of stdout")
    a.set_defaults(func=cmd_parse)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (ItineraryError, RuntimeError, OSError) as exc:
        print(f"trip-gap-check: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
