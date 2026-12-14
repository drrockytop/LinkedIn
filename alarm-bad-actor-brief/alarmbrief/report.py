"""Plain-text and JSON rendering of a Brief."""
from __future__ import annotations

import json
from datetime import timedelta

from .core import FLOOD_MIN, PRIORITY_TARGET, Brief


def _dur(d: timedelta | None) -> str:
    if d is None:
        return "-"
    s = int(d.total_seconds())
    if s < 120:
        return f"{s}s"
    if s < 7200:
        return f"{s // 60}m"
    return f"{s / 3600:.1f}h"


def render_text(b: Brief, source: str = "") -> str:
    days = (b.end - b.start).total_seconds() / 86400
    rate_note = "ok" if b.avg_per_10min <= 1 else ("manageable" if b.avg_per_10min <= 2 else "high")
    out = [
        f"ALARM BAD-ACTOR BRIEF  {source}".rstrip(),
        f"{b.start:%Y-%m-%d} to {b.end:%Y-%m-%d} ({days:.1f} days), {b.total} alarms, {b.tags} tags",
        f"Avg {b.avg_per_10min:.2f} per 10 min ({rate_note})   peak {b.peak_10min} in one 10 min",
        f"Top {len(b.bad_actors)} tags = {b.top_share:.1f}% of all alarms",
        "",
        "BAD ACTORS",
        f"  {'#':>2} {'Tag':<9}{'Count':>6}{'Share':>7}{'Cum':>7}  {'MedOn':>6}  First look",
    ]
    for i, s in enumerate(b.bad_actors, 1):
        out.append(f"  {i:>2} {s.tag:<9}{s.count:>6}{s.share:>6.1f}%{s.cum_share:>6.1f}%  "
                   f"{_dur(s.median_on):>6}  {s.notes[0]}")
        out += [f"  {'':>2} {'':<9}{'':>6}{'':>7}{'':>7}  {'':>6}  {n}" for n in s.notes[1:]]
    out += ["", f"FLOODS (>= {FLOOD_MIN} alarms per 10 min)"]
    out += [f"  {s:%a %m-%d %H:%M}-{e:%H:%M}  {n} alarms  led by {', '.join(top)}"
            for s, e, n, top in b.floods] or ["  none"]
    out += ["", "CHATTERING"]
    out += [f"  {tag:<9} {n} burst{'s' if n != 1 else ''}" for tag, n in b.chattering] or ["  none"]
    out += ["", "STANDING (>= 24 h in alarm)"]
    out += [f"  {tag:<9} {_dur(d):>7}  {desc}" + ("  (still active)" if since else "")
            for tag, desc, since, d in b.standing] or ["  none"]
    out += ["", "CONSEQUENTIAL PAIRS"]
    out += [f"  {a} -> {c}  {r:.0%} of {n} within 10 s" for a, c, r, n in b.consequential] or ["  none"]
    out += ["", "PRIORITY MIX (actual vs ~target)"]
    out += ["  " + "   ".join(f"{p} {b.priority_mix[p]:.0f}% vs {t}%" for p, t in PRIORITY_TARGET.items())]
    out += ["", "Advisory only. Review every change through operations and MOC."]
    return "\n".join(out) + "\n"


def to_dict(b: Brief) -> dict:
    return {
        "start": b.start.isoformat(), "end": b.end.isoformat(), "total_alarms": b.total, "tags": b.tags,
        "avg_per_10min": round(b.avg_per_10min, 3), "peak_10min": b.peak_10min,
        "pct_windows_in_flood": round(b.pct_windows_over_flood, 2),
        "bad_actors": [{"tag": s.tag, "description": s.description, "priority": s.priority,
                        "count": s.count, "share_pct": round(s.share, 1), "cum_share_pct": round(s.cum_share, 1),
                        "chatter_bursts": s.chatter_bursts,
                        "median_seconds_in_alarm": s.median_on.total_seconds() if s.median_on else None,
                        "alarms_during_floods": s.flood_alarms, "first_look": s.notes}
                       for s in b.bad_actors],
        "floods": [{"start": s.isoformat(), "end": e.isoformat(), "alarms": n, "leading_tags": top}
                   for s, e, n, top in b.floods],
        "chattering": [{"tag": t, "bursts": n} for t, n in b.chattering],
        "standing": [{"tag": t, "description": d, "hours": round(dur.total_seconds() / 3600, 1),
                      "still_active": since is not None} for t, d, since, dur in b.standing],
        "consequential": [{"lead": a, "follow": c, "ratio": round(r, 2), "lead_alarms": n}
                          for a, c, r, n in b.consequential],
        "priority_mix_pct": {p: round(v, 1) for p, v in b.priority_mix.items()},
    }


def render_json(b: Brief) -> str:
    return json.dumps(to_dict(b), indent=2)
