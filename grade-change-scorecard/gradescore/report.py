"""Plain-text scorecard and per-change CSV."""
from __future__ import annotations

import csv

from .core import Scorecard, first_look

DAY = "%a %H:%M"


def render(sc: Scorecard, title: str) -> str:
    out = [f"GRADE CHANGE SCORECARD  {sc.machine}  ({title})",
           f"{sc.start:%Y-%m-%d %H:%M} to {sc.end:%Y-%m-%d %H:%M}  ({sc.days:.1f} days, {sc.step:g}-min samples)",
           "",
           f"Grade changes            {len(sc.changes)}",
           f"Time to on spec          {sc.change_minutes / 60:.1f} h  (avg {sc.change_minutes / max(1, len(sc.changes)):.0f} min per change)",
           f"Off-spec paper           {sc.change_tons:.0f} t during changes, {sc.other_offspec_tons:.0f} t outside them",
           f"Avoidable                {sc.avoidable_tons:.0f} t ({sc.avoidable_share:.0f}% of change off-spec)"
           f"  = each change matched to its own best run",
           ""]
    out.append("CHANGE PAIRS (ranked by avoidable tons)")
    out.append(f"  {'pair':<19}{'runs':>4}{'avg':>7}{'best':>7}{'worst':>7}{'avoid t':>9}")
    for p in sc.pairs:
        out.append(f"  {p.pair:<19}{len(p.runs):>4}{p.avg:>6.0f}m{p.best.minutes:>6.0f}m{p.worst.minutes:>6.0f}m"
                   f"{p.avoidable_tons:>9.1f}")
    out.append("")
    out.append("FIRST LOOK (top pairs)")
    for p in sc.pairs[:3]:
        if p.avoidable_tons <= 0:
            continue
        b, w = p.best, p.worst
        out.append(f"  {p.pair}: best {b.minutes:.0f} min ({b.start:{DAY}}, crew {b.crew or '-'}), "
                   f"slowest {w.minutes:.0f} min ({w.start:{DAY}}, crew {w.crew or '-'})")
        out.append(f"    {first_look(p)}")
    out.append("")
    out.append("EVERY CHANGE")
    for c in sc.changes:
        flags = ", ".join(x for x in (c.limiting + " last", "overshoot" if c.overshoot else "",
                                      "" if c.settled else "NOT SETTLED") if x)
        out.append(f"  {c.start:{DAY}}  {c.pair:<19}{c.minutes:>5.0f} min  {c.tons:>5.1f} t  ({flags})")
    out.append("")
    out.append("Advisory only: a starting point for the production meeting, not a control setting.")
    return "\n".join(out)


def write_csv(sc: Scorecard, path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["start", "from_grade", "to_grade", "crew", "minutes_to_on_spec", "settled",
                    "limiting", "overshoot", "offspec_tons", "pair_best_minutes", "avoidable_tons"])
        for c in sc.changes:
            w.writerow([c.start.isoformat(sep=" "), c.src, c.dst, c.crew, f"{c.minutes:.0f}", c.settled,
                        c.limiting, c.overshoot, f"{c.tons:.1f}", f"{c.best:.0f}", f"{c.avoidable_tons:.1f}"])
