"""Plain-text report and CSV export."""
from __future__ import annotations

import csv

from .core import Result, last_sentence


def n(count: int, word: str) -> str:
    return f"{count} {word}" + ("" if count == 1 else "s")


def render(r: Result, title: str, top: int = 5) -> str:
    q, total = r.by("quiet"), len(r.threads)
    out = [f"LOOSE END FINDER  ({title})",
           f"{r.start:%Y-%m-%d %H:%M}, {r.shifts} shifts of {r.shift_hours:g} h, {r.entries} entries "
           f"({r.tagged} name equipment)", ""]
    if not total:
        return "\n".join(out + ["No problems found on tagged equipment."])
    out += [f"Problems written up      {total}",
            f"Closed in writing        {len(r.by('closed'))}" +
            (f"  (typically {r.median_close:g} shifts after the first write-up)" if r.median_close is not None else ""),
            f"Still being talked about {len(r.by('active'))}",
            f"NEVER CLOSED, GONE QUIET {len(q)}  ({r.share:.0f}%)  no mention for {r.quiet_shifts}+ shifts", ""]
    if q:
        out.append("LOOSE ENDS (most written up first, not a risk ranking)")
        for t in r.loose:
            out.append(f"  {t.tag:<9}{t.kind:<12}{n(t.writeups, 'write-up'):>12}, silent {n(t.silent, 'shift'):<10}"
                       f' last: "{last_sentence(t.mentions[-1].text)}"')
        out += ["", "LAST WORDS BEFORE SILENCE"] + [f"  {c:>3}  {w}" for w, c in r.endings]
    if r.came_back:
        out += ["", "WENT QUIET, THEN CAME BACK"]
        out += [f"  {t.tag:<9}{t.kind:<12}silent {n(t.longest_gap, 'shift')}, then written up again" for t in r.came_back]
    if q:
        out += ["", "ASK AT THE NEXT HANDOVER"]
        out += [f"  [ ] {t.tag} {t.kind}: last written up {t.mentions[-1].ts:%a %b %d %H:%M}. Fixed, or forgotten?"
                for t in r.loose[:top]]
    out += ["", "Advisory only. Silence in the log does not prove the problem is still there, or that it is gone. Go and look."]
    return "\n".join(out)


def write_csv(r: Result, path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["tag", "problem", "status", "writeups", "first_seen", "last_seen", "shifts_silent", "last_words", "last_entry"])
        for t in r.threads:
            a, b = t.mentions[0], t.mentions[-1]
            text = b.text if b.text[:1] not in "=+-@" else "'" + b.text     # no spreadsheet formulas
            w.writerow([t.tag, t.kind, t.status, t.writeups, a.ts, b.ts, t.silent, "" if t.status == "closed" else t.last_words, text])
