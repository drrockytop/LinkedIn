"""Core analysis for Streak Break Finder. Plain Python, no dependencies.

Input is a habit log: one row per habit per day with `date`, `habit`, `done`
and an optional `note` saying why it was skipped. A day with no row for a
habit (between its first and last logged day) counts as a miss with no note.

The central question: after you miss once, how often are you back the next
day? And after you miss twice in a row?
"""
from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

LONG_BREAK = 3  # a run of this many missed days or more is a "long break"
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
YES = {"1", "y", "yes", "x", "true", "done", "✓"}
NO = {"0", "n", "no", "false", "", "-", "skip", "skipped", "missed"}

# Offline reason rules: first matching reason wins. AI mode replaces these.
REASONS: list[tuple[str, tuple[str, ...]]] = [
    ("Travel", ("travel", "trip", "flight", "hotel", "airport", "on the road", "driving all day")),
    ("Work ran late", ("work", "office", "meeting", "deadline", "late shift", "overtime", "worked late")),
    ("Social plans", ("friends", "party", "dinner with", "guests", "neighbors", "came by", "over for")),
    ("Too tired", ("tired", "exhausted", "wiped", "no energy", "slept badly", "sleepy")),
    ("Weather", ("rain", "snow", "icy", "cold", "storm", "heat")),
    ("Forgot", ("forgot", "slipped my mind", "didn't remember")),
]
NO_NOTE, UNCLEAR = "No note", "Unclear"


@dataclass
class Day:
    day: date
    done: bool
    note: str = ""
    reason: str = ""


@dataclass
class Run:
    habit: str
    start: date
    length: int
    back_after: bool  # True if a logged day follows the run (so we know it ended)
    first_reason: str


@dataclass
class HabitStat:
    name: str
    days: int
    done: int
    longest: int
    current: int
    misses: int
    long_breaks: int

    @property
    def rate(self) -> float:
        return 100 * self.done / self.days if self.days else 0.0


@dataclass
class Report:
    start: date
    end: date
    log: dict[str, list[Day]]
    habits: list[HabitStat]
    runs: list[Run]
    reasons: list[tuple[str, int]]
    weekday_miss: list[float]
    long_starters: list[tuple[str, int]]
    skipped: list[str] = field(default_factory=list)

    @property
    def checkins(self) -> int:
        return sum(h.days for h in self.habits)

    @property
    def done(self) -> int:
        return sum(h.done for h in self.habits)

    @property
    def misses(self) -> int:
        return self.checkins - self.done

    @property
    def done_rate(self) -> float:
        return 100 * self.done / self.checkins if self.checkins else 0.0

    def back_after(self, k: int) -> tuple[int, int]:
        """(back the next day, chances) after exactly k misses in a row.

        A chance counts only when the day after the k-th miss was logged:
        the run is longer than k, or it ended with a logged day."""
        chances = [r for r in self.runs if r.length > k or (r.length == k and r.back_after)]
        back = [r for r in chances if r.length == k]
        return len(back), len(chances)

    def back_rate(self, k: int) -> float:
        b, n = self.back_after(k)
        return 100 * b / n if n else 0.0

    @property
    def long_runs(self) -> list[Run]:
        return [r for r in self.runs if r.length >= LONG_BREAK]

    @property
    def long_days(self) -> int:
        return sum(r.length for r in self.long_runs)

    @property
    def long_share(self) -> float:
        return 100 * self.long_days / self.misses if self.misses else 0.0

    @property
    def worst_weekday(self) -> int:
        return max(range(7), key=lambda i: self.weekday_miss[i])


def parse_date(s: str) -> date | None:
    s = s.strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d.%m.%Y", "%b %d %Y", "%B %d, %Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def parse_done(s: str) -> bool | None:
    v = s.strip().lower()
    if v in YES:
        return True
    if v in NO:
        return False
    return None


def classify(note: str) -> str:
    text = " " + re.sub(r"\s+", " ", note.lower()) + " "
    if not note.strip():
        return NO_NOTE
    for reason, words in REASONS:
        if any(w in text for w in words):
            return reason
    return UNCLEAR


def load_log(path: Path) -> tuple[dict[str, list[Day]], list[str]]:
    """Read the CSV into {habit: [Day, ...]} with gaps filled as misses."""
    raw: dict[str, dict[date, Day]] = defaultdict(dict)
    skipped: list[str] = []
    with Path(path).open(newline="", encoding="utf-8-sig") as f:
        rdr = csv.DictReader(f)
        cols = {c.lower().strip(): c for c in (rdr.fieldnames or [])}
        for need in ("date", "habit", "done"):
            if need not in cols:
                raise ValueError(f"CSV needs a '{need}' column (found: {', '.join(cols) or 'none'})")
        for n, row in enumerate(rdr, start=2):
            d = parse_date(row.get(cols["date"], "") or "")
            h = (row.get(cols["habit"], "") or "").strip()
            ok = parse_done(row.get(cols["done"], "") or "")
            if d is None or not h or ok is None:
                skipped.append(f"line {n}: {dict(row)}")
                continue
            note = (row.get(cols["note"], "") if "note" in cols else "") or ""
            raw[h][d] = Day(d, ok, note.strip())
    log: dict[str, list[Day]] = {}
    for h, days in raw.items():
        lo, hi = min(days), max(days)
        log[h] = [days.get(lo + timedelta(i), Day(lo + timedelta(i), False)) for i in range((hi - lo).days + 1)]
    return log, skipped


def analyze(log: dict[str, list[Day]], skipped: list[str] | None = None, classifier=None) -> Report:
    classifier = classifier or classify
    for days in log.values():
        for d in days:
            if not d.done and not d.reason:
                d.reason = classifier(d.note)
    runs: list[Run] = []
    stats: list[HabitStat] = []
    wk_n, wk_miss = [0] * 7, [0] * 7
    for h, days in log.items():
        longest = cur = 0
        i = 0
        while i < len(days):
            wk_n[days[i].day.weekday()] += 1
            if days[i].done:
                cur += 1
                longest = max(longest, cur)
                i += 1
                continue
            cur = 0
            j = i
            while j < len(days) and not days[j].done:
                wk_miss[days[j].day.weekday()] += 1
                if j > i:
                    wk_n[days[j].day.weekday()] += 1
                j += 1
            runs.append(Run(h, days[i].day, j - i, j < len(days), days[i].reason))
            i = j
        current = 0
        for d in reversed(days):
            if not d.done:
                break
            current += 1
        mine = [r for r in runs if r.habit == h]
        stats.append(HabitStat(h, len(days), sum(d.done for d in days), longest, current,
                               sum(not d.done for d in days), sum(r.length >= LONG_BREAK for r in mine)))
    reasons = Counter(d.reason for days in log.values() for d in days if not d.done)
    starters = Counter(r.first_reason for r in runs if r.length >= LONG_BREAK)
    starts = [d.day for days in log.values() for d in days]
    return Report(
        start=min(starts), end=max(starts), log=log,
        habits=sorted(stats, key=lambda s: -s.rate), runs=runs,
        reasons=sorted(reasons.items(), key=lambda kv: (kv[0] in (NO_NOTE, UNCLEAR), -kv[1], kv[0])),
        weekday_miss=[100 * m / n if n else 0.0 for m, n in zip(wk_miss, wk_n)],
        long_starters=starters.most_common(), skipped=skipped or [],
    )


def _d(x: date) -> str:
    return f"{WEEKDAYS[x.weekday()]} {x:%b} {x.day}"


def format_report(r: Report) -> str:
    b1, n1 = r.back_after(1)
    b2, n2 = r.back_after(2)
    b3, n3 = r.back_after(3)
    span = (r.end - r.start).days + 1
    avg_miss = 100 - r.done_rate
    wd = r.worst_weekday
    out = [
        f"Streak Break Finder  ({_d(r.start)} to {_d(r.end)}, {r.end.year} · {span} days · {len(r.habits)} habits)",
        f"{r.checkins} check-ins, {r.done} done ({r.done_rate:.0f}%), {r.misses} missed.",
        "",
        f"AFTER ONE MISS:      back the next day {r.back_rate(1):.0f}% of the time ({b1} of {n1}).",
        f"AFTER TWO IN A ROW:  back the next day {r.back_rate(2):.0f}% of the time ({b2} of {n2}).",
        f"AFTER THREE IN A ROW: back the next day {r.back_rate(3):.0f}% of the time ({b3} of {n3}).",
        f"LONG BREAKS ({LONG_BREAK}+ days): {len(r.long_runs)} breaks, {r.long_days} missed days, "
        f"{r.long_share:.0f}% of all misses.",
        "",
        f"{'habit':<22}{'done':>6}{'longest':>9}{'current':>9}{'missed':>8}{'breaks':>8}",
    ]
    for h in r.habits:
        out.append(f"{h.name[:21]:<22}{h.rate:>5.0f}%{h.longest:>8}d{h.current:>8}d{h.misses:>8}{h.long_breaks:>8}")
    out += ["", f"Worst weekday: {WEEKDAYS[wd]}, missed {r.weekday_miss[wd]:.0f}% of check-ins (average {avg_miss:.0f}%).",
            "", "Why you missed (from your notes):"]
    for reason, n in r.reasons:
        out.append(f"  {n:>3}  {reason}")
    if r.long_starters:
        top, k = r.long_starters[0]
        out += ["", f"What started the long breaks: {top} started {k} of {len(r.long_runs)}."]
        for run in sorted(r.long_runs, key=lambda x: -x.length)[:5]:
            out.append(f"  {run.length:>2} days  {run.habit:<20} from {_d(run.start)}  ({run.first_reason})")
    if r.skipped:
        out += ["", f"Skipped {len(r.skipped)} unreadable rows (first: {r.skipped[0]})."]
    return "\n".join(out)
