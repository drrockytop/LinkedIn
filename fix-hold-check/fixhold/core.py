"""Core logic: sort each corrective action by fix strength, then check the
defect log for the same defect at the same station after the fix closed.

Advisory only. It reads two CSV files and reports. It changes nothing.
"""
from __future__ import annotations

import csv
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from statistics import median

WINDOW_DAYS = 90  # days compared before the CA opened and after it closed
BACK_RATIO = 0.5  # after-window count >= this share of the before-window count = the fix did not hold

# Strongest first. Adapted from the CAPA effectiveness hierarchy
# (eliminate > replace/automate > simplify > detect), with people-only fixes
# kept as their own level because the hierarchy does not count them.
LEVELS = ["Error-proof", "Automate", "Simplify", "Inspect", "Retrain only", "Unclear"]
STRONG = {"Error-proof", "Automate"}

RULES = [  # (level, pattern), checked strongest first
    ("Error-proof", r"poka.?yoke|error.?proof|cannot (?:be )?(?:skip|load|release|half|start|install|sit|be placed)"
                    r"|design change|redesign|keyed|locator tab|locating tab|hard stop|one part number|only loads"),
    ("Automate", r"\bdc (?:nut|screw)|torque (?:and angle )?monitor|vision|plc limit|robot|automat|scanner|interlock"
                 r"|force monitor|pull test"),
    ("Simplify", r"colou?r.?cod|kitting|shadow board|\b5s\b|visual aid|point of use|dedicated rack|one slot"),
    ("Inspect", r"\binspect|\baudit|gauge check|100% check|\bcheck(?:ed)? every|checklist"),
    ("Retrain only", r"retrain|re-?train|toolbox talk|remind|coach|re-?certif|awareness|re-?instruct|training"
                     r"|work instruction|discussed with operator"),
]
BLAME = re.compile(r"operator error|human error|did not follow|operator missed|not following", re.I)


@dataclass
class CA:
    ca_id: str
    opened: date
    closed: date
    station: str
    defect: str
    root_cause: str
    action: str
    level: str = "Unclear"
    matched: str = ""
    blame: bool = False
    status: str = ""          # HELD, CAME BACK, TOO NEW
    back_on: date | None = None
    back_days: int | None = None
    back_count: int = 0       # defects in the window after closure
    before_count: int = 0     # defects in the window before the CA opened
    fail_on: date | None = None  # day the after-window count reached the came-back line


@dataclass
class DefectRow:
    day: date
    station: str
    defect: str
    qty: int


@dataclass
class Report:
    cas: list[CA]
    defects: list[DefectRow]
    window: int
    start: date
    end: date
    by_level: dict[str, dict] = field(default_factory=dict)
    hotspots: list[dict] = field(default_factory=list)

    @property
    def scored(self) -> list[CA]:
        return [c for c in self.cas if c.status != "TOO NEW"]

    @property
    def came_back(self) -> list[CA]:
        return [c for c in self.cas if c.status == "CAME BACK"]

    def rate(self, levels: set[str]) -> tuple[int, int]:
        s = [c for c in self.scored if c.level in levels]
        return sum(c.status == "CAME BACK" for c in s), len(s)


def classify(action: str) -> tuple[str, str]:
    """Return (level, matched words) for the strongest fix named in the text."""
    text = action.lower()
    for level, pat in RULES:
        m = re.search(pat, text)
        if m:
            return level, m.group(0)
    return "Unclear", ""


def _date(s: str, what: str) -> date:
    try:
        return date.fromisoformat(s.strip())
    except ValueError as e:
        raise ValueError(f"{what}: bad date {s!r} (use YYYY-MM-DD)") from e


def _rows(path: str | Path, need: list[str]) -> list[dict]:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"no such file: {p}")
    with open(p, newline="", encoding="utf-8-sig") as f:
        r = csv.DictReader(f)
        missing = [c for c in need if c not in (r.fieldnames or [])]
        if missing:
            raise ValueError(f"{p.name}: missing column(s) {', '.join(missing)}; need {', '.join(need)}")
        return list(r)


def load_cas(path: str | Path) -> list[CA]:
    out = []
    for i, r in enumerate(_rows(path, ["ca_id", "opened", "closed", "station", "defect", "root_cause", "action"]), 2):
        out.append(CA(r["ca_id"].strip(), _date(r["opened"], f"row {i}"), _date(r["closed"], f"row {i}"),
                      r["station"].strip(), r["defect"].strip(), r["root_cause"].strip(), r["action"].strip()))
    return out


def load_defects(path: str | Path) -> list[DefectRow]:
    out = []
    for i, r in enumerate(_rows(path, ["date", "station", "defect"]), 2):
        out.append(DefectRow(_date(r["date"], f"row {i}"), r["station"].strip(), r["defect"].strip(),
                             int(r.get("qty") or 1)))
    return out


def check(cas: list[CA], defects: list[DefectRow], window: int = WINDOW_DAYS,
          overrides: dict[str, str] | None = None) -> Report:
    """Classify every CA and decide HELD / CAME BACK / TOO NEW against the defect log."""
    if not cas:
        raise ValueError("no corrective actions in the file")
    overrides = overrides or {}
    days = [d.day for d in defects] + [c.closed for c in cas] + [c.opened for c in cas]
    start, end = min(days), max(days)
    by_pair: dict[tuple[str, str], list[DefectRow]] = defaultdict(list)
    for d in sorted(defects, key=lambda d: d.day):
        by_pair[(d.station.lower(), d.defect.lower())].append(d)
    for c in sorted(cas, key=lambda c: c.closed):
        c.level, c.matched = classify(c.action)
        if c.ca_id in overrides and overrides[c.ca_id] in LEVELS:
            c.level, c.matched = overrides[c.ca_id], "AI"
        c.blame = bool(BLAME.search(c.root_cause))
        limit, lead = c.closed + timedelta(days=window), c.opened - timedelta(days=window)
        rows = by_pair[(c.station.lower(), c.defect.lower())]
        after = [d for d in rows if c.closed < d.day <= limit]
        c.before_count = sum(d.qty for d in rows if lead <= d.day < c.opened)
        c.back_count = sum(d.qty for d in after)
        if after:
            c.back_on, c.back_days = after[0].day, (after[0].day - c.closed).days
        if limit > end:
            c.status = "TOO NEW"
        elif c.back_count and c.back_count >= BACK_RATIO * max(1, c.before_count):
            c.status, run = "CAME BACK", 0
            for d in after:
                run += d.qty
                if run >= BACK_RATIO * max(1, c.before_count):
                    c.fail_on = d.day
                    break
        else:
            c.status = "HELD"
    rep = Report(cas=sorted(cas, key=lambda c: c.closed), defects=defects, window=window, start=start, end=end)
    for lv in LEVELS:
        back, n = rep.rate({lv})
        if n or any(c.level == lv for c in cas):
            rep.by_level[lv] = {"n": n, "back": back, "rate": round(100 * back / n) if n else None,
                                "too_new": sum(c.level == lv and c.status == "TOO NEW" for c in cas)}
    hot: dict[tuple[str, str], list[CA]] = defaultdict(list)
    for c in rep.cas:
        hot[(c.station, c.defect)].append(c)
    rep.hotspots = sorted(
        ({"station": s, "defect": d, "cas": len(v), "back": sum(c.status == "CAME BACK" for c in v),
          "levels": [c.level for c in v],
          "defects": sum(x.qty for x in by_pair[(s.lower(), d.lower())])} for (s, d), v in hot.items()),
        key=lambda h: (-h["back"], -h["cas"], h["station"]))
    return rep


def summary(rep: Report) -> dict:
    """Headline numbers used by the text report, the dashboard and the tests."""
    rb, rn = rep.rate({"Retrain only"})
    sb, sn = rep.rate(STRONG)
    ab, an = rep.rate(set(LEVELS))
    days = [c.back_days for c in rep.came_back if c.back_days is not None]
    cut = [1 - c.back_count / c.before_count for c in rep.scored if c.before_count]
    retrain_all = [c for c in rep.cas if c.level == "Retrain only"]
    return {
        "cas": len(rep.cas), "scored": len(rep.scored), "too_new": len(rep.cas) - len(rep.scored),
        "back": ab, "rate": round(100 * ab / an) if an else 0,
        "retrain_back": rb, "retrain_n": rn, "retrain_rate": round(100 * rb / rn) if rn else 0,
        "strong_back": sb, "strong_n": sn, "strong_rate": round(100 * sb / sn) if sn else 0,
        "retrain_share": round(100 * len(retrain_all) / len(rep.cas)),
        "median_back_days": int(median(days)) if days else None,
        "blame": sum(c.blame for c in rep.cas),
        "blame_retrain": sum(c.blame and c.level in ("Retrain only", "Unclear") for c in rep.cas),
        "defects": sum(d.qty for d in rep.defects),
        "unclear": sum(c.level == "Unclear" for c in rep.cas),
        "median_cut": round(100 * median(cut)) if cut else None,
    }


def first_look(c: CA) -> str:
    """A review question for one CA. A question for the team, never an instruction."""
    if c.level == "Retrain only" and c.status == "CAME BACK":
        return "Training was the only change and it came back. What would make the miss impossible or visible?"
    if c.level == "Unclear":
        return "The action does not say what changed at the station. What physically changed?"
    if c.level == "Inspect" and c.status == "CAME BACK":
        return "Inspection finds it later. Can the station detect or block it where it happens?"
    if c.blame and c.level not in STRONG:
        return "Root cause names a person. What about the station let the miss happen?"
    if c.level == "Simplify" and c.status == "CAME BACK":
        return "The station got easier and the miss continued. Can it be made impossible?"
    if c.status == "CAME BACK":
        return "A strong fix and it still came back. Check whether it is working as designed or being bypassed."
    return "Held so far."


def report_text(rep: Report, source: str = "") -> str:
    s = summary(rep)
    w = rep.window
    lines = [
        f"FIX HOLD CHECK  {source}".rstrip(),
        f"{rep.start} to {rep.end} | {s['cas']} corrective actions | {s['defects']} defects logged | window {w} days",
        "",
        f"A fix 'came back' if, in the {w} days after closure, the defect ran at "
        f"{round(BACK_RATIO * 100)}% or more of its rate in the {w} days before the CA opened.",
        f"Came back: {s['back']} of {s['scored']} scored ({s['rate']}%). "
        f"{s['too_new']} closed too recently to score.",
        f"Retrain-only fixes: {s['retrain_back']} of {s['retrain_n']} came back ({s['retrain_rate']}%).",
        f"Error-proof and automate fixes: {s['strong_back']} of {s['strong_n']} came back ({s['strong_rate']}%).",
    ]
    if s["median_back_days"] is not None:
        lines.append(f"Median days from closure to the first repeat: {s['median_back_days']}.")
    lines.append(f"Root cause names a person in {s['blame']} CAs; {s['blame_retrain']} of those got only training "
                 f"or no clear change.")
    lines += ["", "BY FIX TYPE (strongest first)       scored  came back  rate  too new"]
    for lv, v in rep.by_level.items():
        rate = f"{v['rate']}%" if v["rate"] is not None else "-"
        lines.append(f"  {lv:<32}{v['n']:>6}{v['back']:>11}{rate:>6}{v['too_new']:>9}")
    lines += ["", "STATIONS WHERE FIXES DID NOT HOLD"]
    for h in [h for h in rep.hotspots if h["back"]][:5]:
        lines.append(f"  {h['station']:<20} {h['defect']:<36} {h['back']} of {h['cas']} CAs came back  "
                     f"[{' > '.join(h['levels'])}]")
    lines += ["", "CAME BACK (latest first)"]
    for c in sorted(rep.came_back, key=lambda c: c.closed, reverse=True)[:8]:
        lines.append(f"  {c.ca_id} {c.station:<20} {c.level:<13} {c.before_count:>2} before > {c.back_count:>2} after, "
                     f"first in {c.back_days:>2} d  \"{c.action[:44]}\"")
        lines.append(f"      first look: {first_look(c)}")
    lines += ["", "Advisory only: a review list for the quality team. It changes nothing on the line."]
    return "\n".join(lines)
