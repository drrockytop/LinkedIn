"""Plain-text report and CSV export."""

import csv
import textwrap

from . import core
from . import rules as R

WIDTH = 78


def _short(text, n):
    return text if len(text) <= n else text[: n - 3].rstrip() + "..."


def render(rows, title="repair log"):
    s = core.summary(rows)
    bc = s["by_confidence"]
    lines = []
    lines.append("REPAIR BAY BACKTRACE | %s" % title)
    lines.append("%d repair notes across units %d-%d (%d units)"
                 % (s["notes"], s["first_seq"], s["last_seq"], s["units"]))
    lines.append("Mapped to a station: %d of %d (high %d, medium %d, low %d%s)"
                 % (s["assigned"], s["notes"], bc.get("high", 0), bc.get("medium", 0),
                    bc.get("low", 0), ", ai %d" % bc["ai"] if bc.get("ai") else ""))
    lines.append("")

    lines.append("RESPONSIBLE STATION PARETO")
    lines.append("  %-4s %-33s %5s %6s %5s" % ("code", "station", "notes", "share", "cum"))
    for station, n, share, cum in core.pareto(rows):
        bar = "#" * max(1, round(share * 40))
        lines.append("  %-4s %-33s %5d %5.0f%% %4.0f%%  %s"
                     % (station, _short(R.STATIONS.get(station, station), 33), n,
                        share * 100, cum * 100, bar))
    lines.append("")

    reps = core.find_repeats(rows)
    lines.append("REPEAT DEFECTS (%d+ hits inside %d units)"
                 % (R.REPEAT_MIN_COUNT, R.REPEAT_WINDOW_UNITS))
    if not reps:
        lines.append("  none")
    for rp in reps:
        status = "ACTIVE" if rp.active else "quiet "
        what = "%s / %s" % (rp.part, rp.defect or "?")
        lines.append("  %s %-3s %-30s %2dx  units %d-%d  last %s shift"
                     % (status, rp.station, _short(what, 30), rp.total,
                        rp.first_seq, rp.last_seq, rp.last_shift))
    active = [rp for rp in reps if rp.active]
    if active:
        lines.append("  -> Feed back now: " + ", ".join(
            "%s (%s)" % (rp.station, rp.part) for rp in active))
    lines.append("")

    queue = core.review_queue(rows)
    lines.append("REVIEW QUEUE (%d notes the rules could not place with confidence)"
                 % len(queue))
    for r in queue[:12]:
        tag = r.match.station + "?" if r.match.station else "--"
        lines.append("  %d  %-4s %s" % (r.seq, tag, _short(r.note, 60)))
    if len(queue) > 12:
        lines.append("  ... %d more in the CSV export" % (len(queue) - 12))
    lines.append("")
    lines.extend(textwrap.wrap(
        "Advisory only. Station mapping is a starting point for the quality "
        "feedback conversation. It does not replace containment, root cause "
        "work, or your plant's quality procedures.", WIDTH))
    return "\n".join(lines)


def write_csv(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["seq", "timestamp", "shift", "found_at", "note", "station",
                    "station_name", "part", "defect", "confidence", "reason"])
        for r in rows:
            m = r.match
            w.writerow([r.seq, r.timestamp, r.shift, r.found_at, r.note, m.station,
                        R.STATIONS.get(m.station, ""), m.part, m.defect,
                        m.confidence, m.reason])
