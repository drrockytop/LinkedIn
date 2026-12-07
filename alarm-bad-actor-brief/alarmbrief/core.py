"""Alarm journal analysis. Deterministic, standard library only.

Thresholds follow commonly cited alarm-management practice (ISA-18.2 /
EEMUA 191 style). They are review defaults, not limits from any standard
clause. Change them here.
"""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from statistics import median

WINDOW = timedelta(minutes=10)
FLOOD_MIN = 10  # alarms in one 10-minute window
CHATTER_COUNT = 3  # alarms on one tag ...
CHATTER_SPAN = timedelta(seconds=60)  # ... inside this span
STANDING = timedelta(hours=24)
FLEETING = timedelta(seconds=10)  # median time in alarm below this -> short-lived
CONSEQ_LAG = timedelta(seconds=10)
CONSEQ_RATIO = 0.8
CONSEQ_MIN_EVENTS = 5
TOP_N = 10
PRIORITY_TARGET = {"Low": 80, "Medium": 15, "High": 5}
TS_FORMAT = "%Y-%m-%d %H:%M:%S"


class JournalError(ValueError):
    pass


@dataclass
class Event:
    ts: datetime
    tag: str
    state: str  # ALM or RTN (ACK and others ignored)
    priority: str
    description: str


@dataclass
class TagStats:
    tag: str
    description: str
    priority: str
    count: int
    share: float
    cum_share: float
    chatter_bursts: int = 0
    median_on: timedelta | None = None
    flood_alarms: int = 0
    notes: list[str] = field(default_factory=list)


@dataclass
class Brief:
    start: datetime
    end: datetime
    total: int
    tags: int
    avg_per_10min: float
    peak_10min: int
    pct_windows_over_flood: float
    floods: list[tuple[datetime, datetime, int, list[str]]]
    bad_actors: list[TagStats]
    top_share: float
    chattering: list[tuple[str, int]]
    standing: list[tuple[str, str, datetime, timedelta]]
    consequential: list[tuple[str, str, float, int]]
    priority_mix: dict[str, float]


def load(path: str) -> list[Event]:
    with open(path, encoding="utf-8", newline="") as fh:
        return parse(fh.read().splitlines())


def parse(lines) -> list[Event]:
    reader = csv.DictReader(line for line in lines if not line.startswith("#"))
    need = {"timestamp", "tag", "state", "priority"}
    if not reader.fieldnames or not need.issubset(reader.fieldnames):
        raise JournalError(f"journal needs columns: {', '.join(sorted(need))}")
    events = []
    for n, row in enumerate(reader, start=2):
        state = (row["state"] or "").strip().upper()
        if state not in ("ALM", "RTN"):
            continue
        try:
            ts = datetime.strptime(row["timestamp"].strip(), TS_FORMAT)
        except ValueError as exc:
            raise JournalError(f"row {n}: bad timestamp {row['timestamp']!r}") from exc
        events.append(Event(ts, row["tag"].strip(), state, (row["priority"] or "").strip().title(),
                            (row.get("description") or "").strip()))
    if not any(e.state == "ALM" for e in events):
        raise JournalError("no ALM events found")
    events.sort(key=lambda e: e.ts)
    return events


def _windows(alarms: list[Event], start: datetime) -> Counter:
    return Counter(int((a.ts - start) / WINDOW) for a in alarms)


def _floods(alarms, start):
    counts = _windows(alarms, start)
    flooded = sorted(i for i, c in counts.items() if c >= FLOOD_MIN)
    episodes, run = [], []
    for i in flooded:
        if run and i != run[-1] + 1:
            episodes.append(run)
            run = []
        run.append(i)
    if run:
        episodes.append(run)
    out = []
    for ep in episodes:
        s, e = start + ep[0] * WINDOW, start + (ep[-1] + 1) * WINDOW
        inside = [a for a in alarms if s <= a.ts < e]
        top = [t for t, _ in Counter(a.tag for a in inside).most_common(3)]
        out.append((s, e, len(inside), top))
    return out, counts


def _chatter_bursts(times: list[datetime]) -> int:
    bursts, i = 0, 0
    while i + CHATTER_COUNT - 1 < len(times):
        if times[i + CHATTER_COUNT - 1] - times[i] <= CHATTER_SPAN:
            bursts += 1
            j = i
            while j + 1 < len(times) and times[j + 1] - times[i] <= CHATTER_SPAN:
                j += 1
            i = j + 1
        else:
            i += 1
    return bursts


def _durations(events: list[Event], end: datetime):
    """Per tag: list of time-in-alarm, plus alarms still active at end."""
    active: dict[str, datetime] = {}
    on: dict[str, list[timedelta]] = defaultdict(list)
    for e in events:
        if e.state == "ALM" and e.tag not in active:
            active[e.tag] = e.ts
        elif e.state == "RTN" and e.tag in active:
            on[e.tag].append(e.ts - active.pop(e.tag))
    return on, active


def _consequential(alarms: list[Event]):
    by_tag = defaultdict(list)
    for a in alarms:
        by_tag[a.tag].append(a.ts)
    pairs = []
    for a, a_times in by_tag.items():
        if len(a_times) < CONSEQ_MIN_EVENTS:
            continue
        for b, b_times in by_tag.items():
            if a == b:
                continue
            hits = sum(any(t < u <= t + CONSEQ_LAG for u in b_times) for t in a_times)
            ratio = hits / len(a_times)
            if ratio >= CONSEQ_RATIO:
                pairs.append((a, b, ratio, len(a_times)))
    return sorted(pairs, key=lambda p: (-p[2], -p[3]))


def first_look(s: TagStats) -> list[str]:
    """Rule-based review prompts. Questions for the meeting, never changes."""
    notes = []
    if s.chatter_bursts:
        notes.append("chattering: review deadband / off-delay")
    if s.median_on is not None and s.median_on < FLEETING:
        notes.append("short-lived: review on-delay")
    if s.flood_alarms and s.flood_alarms >= s.count * 0.5:
        notes.append("mostly in floods: review state-based alarming")
    if not notes:
        notes.append("frequent: confirm it needs operator action")
    return notes


def analyze(events: list[Event], top_n: int = TOP_N) -> Brief:
    alarms = [e for e in events if e.state == "ALM"]
    start, end = events[0].ts, events[-1].ts
    total = len(alarms)
    grid = start.replace(hour=0, minute=0, second=0, microsecond=0)  # clock-aligned windows
    floods, windows = _floods(alarms, grid)
    n_windows = max(1, int((end - grid) / WINDOW) + 1)
    flood_tags = Counter(a.tag for a in alarms
                         for s, e, _, _ in floods if s <= a.ts < e)
    by_tag = defaultdict(list)
    for a in alarms:
        by_tag[a.tag].append(a)
    on, active = _durations(events, end)

    ranked = sorted(by_tag.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    actors, cum = [], 0
    chattering = []
    for tag, items in ranked:
        bursts = _chatter_bursts([a.ts for a in items])
        if bursts:
            chattering.append((tag, bursts))
    for tag, items in ranked[:top_n]:
        cum += len(items)
        s = TagStats(tag, items[0].description, items[0].priority, len(items),
                     100 * len(items) / total, 100 * cum / total,
                     dict(chattering).get(tag, 0),
                     median(on[tag]) if on.get(tag) else None, flood_tags.get(tag, 0))
        s.notes = first_look(s)
        actors.append(s)

    standing = []
    for tag, since in active.items():
        if end - since >= STANDING:
            standing.append((tag, by_tag[tag][0].description, since, end - since))
    for tag, spans in on.items():
        longest = max(spans)
        if longest >= STANDING and tag not in active:
            standing.append((tag, by_tag[tag][0].description, None, longest))
    standing.sort(key=lambda s: -s[3])

    pri = Counter(a.priority for a in alarms)
    mix = {p: 100 * pri.get(p, 0) / total for p in PRIORITY_TARGET}
    return Brief(start, end, total, len(by_tag), total / n_windows,
                 max(windows.values()), 100 * sum(c >= FLOOD_MIN for c in windows.values()) / n_windows,
                 floods, actors, actors[-1].cum_share if actors else 0.0,
                 sorted(chattering, key=lambda c: -c[1]), standing, _consequential(alarms), mix)
