"""Core logic: read a repair log, map each note to a responsible station,
build a Pareto, and find repeat defects. Offline and deterministic."""

import csv
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from . import rules as R

REQUIRED_COLUMNS = ("seq", "shift", "found_at", "note")


@dataclass
class Match:
    station: str = ""          # station code, "" when unassigned
    part: str = ""
    defect: str = ""
    confidence: str = "none"   # high | medium | low | none | ai
    reason: str = ""


@dataclass
class Row:
    seq: int
    shift: str
    found_at: str
    note: str
    timestamp: str = ""
    match: Match = field(default_factory=Match)


def normalize(text):
    """Lowercase, tidy punctuation, expand shop shorthand."""
    t = text.lower().strip()
    # protect slash abbreviations before punctuation cleanup
    for short, full in R.ABBREVIATIONS.items():
        if "/" in short:
            t = re.sub(r"(?<![a-z0-9])" + re.escape(short) + r"(?![a-z0-9])", full, t)
    t = re.sub(r"[^a-z0-9\s-]", " ", t)
    t = re.sub(r"-", " ", t)
    words = [R.ABBREVIATIONS.get(w, w) for w in t.split()]
    return " ".join(words)


def _find(phrases, text):
    """Longest phrase from `phrases` found on word boundaries, or ''."""
    best = ""
    for p in phrases:
        if len(p) > len(best) and re.search(r"\b" + re.escape(p) + r"\b", text):
            best = p
    return best


def classify(note, rules=R.RULES):
    """Map one free-text repair note to a station. Returns a Match."""
    text = normalize(note)
    scored = []
    for rule in rules:
        part = _find(rule.parts, text)
        defect = _find(rule.defects, text)
        if not part and not defect:
            continue
        weight = 100 if rule.defect_led else 10
        score = (100 + len(part) if part else 0) + (weight + len(defect) if defect else 0)
        scored.append((score, rule, part, defect))
    if not scored:
        return Match(reason="no part or defect words matched")
    scored.sort(key=lambda s: s[0], reverse=True)
    top = scored[0]
    if len(scored) > 1 and scored[1][0] == top[0] and scored[1][1].station != top[1].station:
        return Match(reason="tie between %s and %s" % (top[1].station, scored[1][1].station))
    _, rule, part, defect = top
    if part and defect:
        conf = "high"
    elif part or rule.defect_led:
        conf = "medium"
    else:
        conf = "low"
    return Match(rule.station, part, defect, conf, "rule")


def read_log(path):
    """Read a repair log CSV into Rows. Raises ValueError on bad input."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        cols = [c.strip().lower() for c in (reader.fieldnames or [])]
        missing = [c for c in REQUIRED_COLUMNS if c not in cols]
        if missing:
            raise ValueError("missing column(s): " + ", ".join(missing))
        rows = []
        for i, raw in enumerate(reader, start=2):
            r = {k.strip().lower(): (v or "").strip() for k, v in raw.items() if k}
            if not r.get("note"):
                continue
            try:
                seq = int(r["seq"])
            except ValueError:
                raise ValueError("line %d: seq must be a whole number, got %r" % (i, r["seq"]))
            rows.append(Row(seq, r["shift"], r["found_at"], r["note"], r.get("timestamp", "")))
    if not rows:
        raise ValueError("no repair notes found")
    return rows


def classify_rows(rows):
    for row in rows:
        row.match = classify(row.note)
    return rows


def pareto(rows):
    """[(station, count, share, cumulative share)] over assigned rows."""
    counts = Counter(r.match.station for r in rows if r.match.station)
    total = sum(counts.values())
    out, cum = [], 0
    for station, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        cum += n
        out.append((station, n, n / total, cum / total))
    return out


@dataclass
class Repeat:
    station: str
    part: str
    defect: str
    total: int
    peak: int          # most hits inside any window of REPEAT_WINDOW_UNITS
    first_seq: int
    last_seq: int
    last_shift: str
    active: bool


def find_repeats(rows, min_count=R.REPEAT_MIN_COUNT, window=R.REPEAT_WINDOW_UNITS,
                 active_last=R.ACTIVE_LAST_UNITS):
    """Same station + part seen min_count times within `window` units.

    The defect shown is the most common one in the group, so "loose" and
    "no torque mark" on the same wheel nut count as one repeat."""
    groups = defaultdict(list)
    for r in rows:
        m = r.match
        if m.station and (m.part or m.defect) and m.confidence in ("high", "medium", "ai"):
            groups[(m.station, m.part or m.defect)].append(r)
    if not rows:
        return []
    max_seq = max(r.seq for r in rows)
    out = []
    for (station, part), hits in groups.items():
        hits.sort(key=lambda r: r.seq)
        defects = Counter(h.match.defect for h in hits if h.match.defect)
        defect = defects.most_common(1)[0][0] if defects else ""
        seqs = [h.seq for h in hits]
        peak, j = 0, 0
        for i in range(len(seqs)):
            while seqs[i] - seqs[j] >= window:
                j += 1
            peak = max(peak, i - j + 1)
        if peak >= min_count:
            out.append(Repeat(station, part, defect, len(hits), peak, seqs[0], seqs[-1],
                              hits[-1].shift, seqs[-1] > max_seq - active_last))
    out.sort(key=lambda x: (not x.active, -x.peak, -x.last_seq))
    return out


def review_queue(rows):
    """Notes a person should look at: unassigned or defect-only matches."""
    return [r for r in rows if r.match.confidence in ("none", "low")]


def summary(rows):
    conf = Counter(r.match.confidence for r in rows)
    seqs = [r.seq for r in rows]
    return {
        "notes": len(rows),
        "first_seq": min(seqs),
        "last_seq": max(seqs),
        "units": max(seqs) - min(seqs) + 1,
        "assigned": sum(1 for r in rows if r.match.station),
        "by_confidence": dict(conf),
    }
