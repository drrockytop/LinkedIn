"""Plain-text and JSON rendering of a trip check."""
from __future__ import annotations

import json
import textwrap

from .checks import Finding, Trip, _fmt_day

WIDTH = 64


def nights_table(trip: Trip) -> list[str]:
    rows = []
    for night in trip.nights():
        if not night.covered_by:
            where, what = (night.where or "?").title(), "NO BOOKING"
        elif any(b.kind == "hotel" for b in night.covered_by):
            hotel = next(b for b in night.covered_by if b.kind == "hotel")
            where, what = hotel.city.title(), hotel.ref or "hotel"
            if sum(b.kind == "hotel" for b in night.covered_by) > 1:
                what += " +1 more"
        else:
            where, what = "In transit", night.covered_by[0].label()
        rows.append(f"  {_fmt_day(night.day)}  {where:<11} {what}")
    return rows


def finding_lines(f: Finding) -> list[str]:
    head = f"{f.severity:<6}{f.title}"
    body = textwrap.wrap(f.detail, WIDTH - 6) if f.detail else []
    return [head] + ["      " + line for line in body]


def render_text(trip: Trip, findings: list[Finding], source: str = "") -> str:
    first, last = trip.window()
    counts = {s: sum(f.severity == s for f in findings) for s in ("ISSUE", "CHECK", "INFO")}
    out = [
        f"TRIP GAP CHECK  {source}".rstrip(),
        f"{len(trip.bookings)} bookings, {_fmt_day(first)} to {_fmt_day(last)}, {len(trip.nights())} nights",
        f"{counts['ISSUE']} issues, {counts['CHECK']} to check, {counts['INFO']} info",
        "",
        "NIGHTS",
        *nights_table(trip),
        "",
        "FINDINGS",
    ]
    if not findings:
        out.append("  No gaps found.")
    for f in findings:
        out.extend(finding_lines(f))
    return "\n".join(out) + "\n"


def render_json(trip: Trip, findings: list[Finding]) -> str:
    data = {
        "nights": [
            {"date": n.day.isoformat(), "where": n.where,
             "covered_by": [b.label() for b in n.covered_by]}
            for n in trip.nights()
        ],
        "findings": [
            {"severity": f.severity, "when": f.when.isoformat(), "title": f.title,
             "detail": f.detail, "csv_lines": f.lines}
            for f in findings
        ],
    }
    return json.dumps(data, indent=2)
