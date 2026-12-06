"""Command line entry point: alarm-brief."""
from __future__ import annotations

import argparse
import sys
from importlib import resources

from . import __version__
from .core import TOP_N, JournalError, analyze, load, parse
from .report import render_json, render_text, to_dict


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="alarm-brief",
                                description="One-page bad-actor brief from an alarm journal CSV. Advisory only.")
    p.add_argument("journal", help="alarm journal CSV, or 'sample' for the bundled synthetic journal")
    p.add_argument("--top", type=int, default=TOP_N, help=f"bad actors to list (default {TOP_N})")
    p.add_argument("--json", action="store_true", help="JSON output")
    p.add_argument("--html", metavar="PATH", help="also write a self-contained dashboard page to PATH")
    p.add_argument("--ai", action="store_true", help="add a Claude-drafted meeting worklist (needs ANTHROPIC_API_KEY)")
    p.add_argument("--version", action="version", version=__version__)
    args = p.parse_args(argv)
    try:
        if args.journal == "sample":
            text = resources.files("alarmbrief").joinpath("sample_journal.csv").read_text(encoding="utf-8")
            events, source = parse(text.splitlines()), "sample_journal.csv (synthetic)"
        else:
            events, source = load(args.journal), args.journal
        brief = analyze(events, args.top)
        print(render_json(brief) if args.json else render_text(brief, source), end="")
        if args.html:
            from .dashboard import render_html

            with open(args.html, "w", encoding="utf-8") as fh:
                fh.write(render_html(brief, events, source))
            print(f"Dashboard written to {args.html}", file=sys.stderr)
        if args.ai:
            from .ai import worklist

            print("\nMEETING WORKLIST (drafted by Claude, review before use)\n")
            print(worklist(to_dict(brief)), end="")
    except (JournalError, RuntimeError, OSError) as exc:
        print(f"alarm-brief: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
