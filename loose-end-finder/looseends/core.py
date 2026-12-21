"""Follow each problem through a shift log and see how it ends.

An entry is split into sentences. A sentence that names an equipment tag and
describes trouble opens a thread (tag + kind of trouble). Later entries add to
the thread. It ends when an entry says the trouble is over. A thread nobody
closed and nobody has mentioned for QUIET_SHIFTS shifts is a loose end.

When the wording is ambiguous the thread stays open: a false loose end costs a
question at handover, a false closure hides one.
"""
from __future__ import annotations

import csv
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from statistics import median

QUIET_SHIFTS = 6      # shifts with no mention before an open thread counts as gone quiet
SHIFT_HOURS = 12.0
DAY_START = 6.0       # hour the first shift of the day starts

TAG = re.compile(r"\b([A-Z]{1,4})(?:-(\d{2,5})|(\d{3,5}))([A-Z]{0,2})\b", re.I)
NOT_TAGS = {"WO", "SOP", "MOC", "PTW", "PO", "PSI", "PSIG", "API", "EXT", "RM", "UNIT", "HR", "HRS", "NO", "AT0", "DEG"}

# Kind of trouble -> words that name it. First match wins.
SYMPTOMS = [
    ("leak", r"\b(?:leak\w*|weep\w*|drip(?!\s+pan)\w*|seep\w*)"),
    ("vibration", r"\b(?:vibrat\w*|rattl\w*|nois[ey]\w*|knocking|grinding)"),
    ("plugging", r"\b(?:plug(?:ged|ging|s)?|foul\w*|choked|dp\s+(?:is\s+|up|high|at|now|still)|high\s+dp)"),
    ("sticking", r"\b(?:stick(?:ing|s|y)|hunting|won't\s+(?:open|close|seat))"),
    ("passing", r"\b(?:passing|blowing\s+through)\b"),
    ("bad reading", r"\b(?:erratic|drift\w*|frozen|stuck\s+at|bad\s+pv|reading\s+(?:low|high|off|zero)|reads\s+(?:low|high|off|zero))"),
    ("high amps", r"\b(?:amps?\s+(?:are\s+)?(?:high|up|swinging)|high\s+amps?|tripp\w*|trips)"),
    ("running hot", r"\b(?:running\s+hot|overheat\w*|hot\s+bearing)"),
    ("fault", r"\b(?:broken|failed|cracked|loose|not\s+working|inop\w*|issue|problem|out\s+of\s+service)"),
]
SYMPTOMS = [(name, re.compile(rx, re.I)) for name, rx in SYMPTOMS]

FIXED = re.compile(
    r"\b(?:fixed|repaired|replaced|repacked|recalibrated|rebuilt|cleaned|unplugged|cleared|resolved|complete[d]?"
    r"|closed\s+out|(?:back|returned|put\s+back)\s+(?:in|to|into)\s+(?:service|normal)|back\s+to\s+normal"
    r"|(?:reads?|reading|running|stroking|working)\s+(?:normal\w*|good|fine|ok|smooth\w*)|tested\s+good|checks?\s+out)\b", re.I)
SERVICE = re.compile(r"\b(?:back|returned|put\s+back)\s+(?:in|to|into)\s+service\b", re.I)
NO_TROUBLE = re.compile(r"\bno\s+(?:more\s+|further\s+|sign\s+of\s+|visible\s+)?(?:leak\w*|drip\w*|weep\w*|vibration|noise|issues?|problems?)\b", re.I)
# Any of these in the same sentence means "do not trust the closing word".
UNSURE = re.compile(r"\b(?:not|n't|isn't|wasn't|hasn't|still|needs?|to\s+be|waiting|awaiting|will|until|when|once|if|should"
                    r"|partial\w*|temporar\w*|again|pending|scheduled|planned|request\w*|asked)\b", re.I)
FOLLOW_UP = re.compile(r"\b(?:still|no\s+change|same|worse|monitor\w*|watch\w*|keep\s+an\s+eye|w/?o\b|work\s+order|waiting|awaiting"
                       r"|parts?|on\s+order|passed\s+to|turned\s+over|told|called)\b", re.I)

# How an entry leaves things. The label matching latest in the text wins.
LAST_WORDS = [
    ("will monitor", r"\b(?:monitor\w*|watch\w*|keep(?:ing)?\s+an\s+eye)"),
    ("work order written", r"\b(?:w/?o|work\s+order)\b"),
    ("waiting on parts", r"\b(?:parts?|on\s+order|waiting|awaiting)\b"),
    ("passed to someone else", r"\b(?:passed\s+to|turned\s+over|told|called|(?:next|oncoming)\s+shift|days\s+to)\b"),
]
LAST_WORDS = [(name, re.compile(rx, re.I)) for name, rx in LAST_WORDS]


@dataclass
class Entry:
    ts: datetime
    text: str
    shift: int = 0


@dataclass
class Mention:
    shift: int
    ts: datetime
    text: str
    closes: bool


@dataclass
class Thread:
    tag: str
    kind: str
    mentions: list[Mention] = field(default_factory=list)
    status: str = "active"      # closed | active | quiet
    silent: int = 0             # shifts since last mention, for open threads

    @property
    def first(self) -> int:
        return self.mentions[0].shift

    @property
    def last(self) -> int:
        return self.mentions[-1].shift

    @property
    def writeups(self) -> int:
        return len(self.mentions)

    @property
    def longest_gap(self) -> int:
        s = [m.shift for m in self.mentions]
        return max((b - a - 1 for a, b in zip(s, s[1:])), default=0)

    @property
    def last_words(self) -> str:
        return last_words(self.mentions[-1].text)


@dataclass
class Result:
    entries: int
    tagged: int
    start: datetime             # start of shift 0
    shifts: int
    quiet_shifts: int
    shift_hours: float
    threads: list[Thread]

    def by(self, status: str) -> list[Thread]:
        return [t for t in self.threads if t.status == status]

    @property
    def loose(self) -> list[Thread]:
        """Loose ends, most written-up first, then longest silent."""
        return sorted(self.by("quiet"), key=lambda t: (-t.writeups, -t.silent, t.tag))

    @property
    def share(self) -> float:
        return 100 * len(self.by("quiet")) / len(self.threads) if self.threads else 0.0

    @property
    def endings(self) -> list[tuple[str, int]]:
        return Counter(t.last_words for t in self.loose).most_common()

    @property
    def came_back(self) -> list[Thread]:
        """Threads that went quiet for QUIET_SHIFTS or more and then turned up again."""
        return sorted((t for t in self.threads if t.longest_gap >= self.quiet_shifts), key=lambda t: -t.longest_gap)

    @property
    def median_close(self) -> float | None:
        spans = [t.last - t.first for t in self.by("closed")]
        return median(spans) if spans else None


def tags_in(text: str) -> list[str]:
    out = []
    for m in TAG.finditer(text):
        prefix = m.group(1).upper()
        if prefix not in NOT_TAGS:
            tag = f"{prefix}-{m.group(2) or m.group(3)}{m.group(4).upper()}"
            if tag not in out:
                out.append(tag)
    return out


def symptom(text: str) -> str | None:
    return next((name for name, rx in SYMPTOMS if rx.search(text)), None)


def closes(text: str) -> bool:
    if UNSURE.search(text):
        return False
    return bool(FIXED.search(text) or NO_TROUBLE.search(text))


def last_words(text: str) -> str:
    best, pos = "nothing, just the problem", -1
    for name, rx in LAST_WORDS:
        for m in rx.finditer(text):
            if m.start() > pos:
                best, pos = name, m.start()
    return best


def last_sentence(text: str) -> str:
    return split(text)[-1]


def split(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.;!?])\s+|\n+", text) if s.strip()]


def read_log(path: str) -> list[Entry]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = csv.DictReader(f)
        cols = {(c or "").strip().lower(): c for c in rows.fieldnames or []}
        if "timestamp" not in cols or "entry" not in cols:
            raise ValueError("log needs the columns: timestamp, entry")
        out = []
        for n, r in enumerate(rows, 2):
            text = (r[cols["entry"]] or "").strip()
            if not text:
                continue
            try:
                ts = datetime.fromisoformat((r[cols["timestamp"]] or "").strip()).replace(tzinfo=None)
            except ValueError:
                raise ValueError(f"line {n}: timestamp must look like 2026-11-16 06:40")
            out.append(Entry(ts, text))
    if not out:
        raise ValueError("log has no entries")
    return sorted(out, key=lambda e: e.ts)


def analyze(entries: list[Entry], quiet_shifts: int = QUIET_SHIFTS, shift_hours: float = SHIFT_HOURS,
            day_start: float = DAY_START) -> Result:
    if quiet_shifts < 1 or shift_hours <= 0:
        raise ValueError("--quiet and --shift-hours must be above zero")
    day = entries[0].ts.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(hours=day_start - 24)
    first = int((entries[0].ts - day).total_seconds() // (shift_hours * 3600))
    start = day + timedelta(hours=first * shift_hours)
    threads: list[Thread] = []
    open_on: dict[str, list[Thread]] = {}   # open threads per tag, most recently mentioned last
    tagged = 0

    def add(thread: Thread, e: Entry, closing: bool) -> None:
        m = thread.mentions
        if m and m[-1].ts == e.ts and m[-1].text == e.text:
            m[-1].closes = closing          # same entry, later sentence decides
        else:
            m.append(Mention(e.shift, e.ts, e.text, closing))

    for e in entries:
        e.shift = int((e.ts - start).total_seconds() // (shift_hours * 3600))
        current: list[str] = []
        seen: list[Thread] = []
        for sentence in split(e.text):
            named = tags_in(sentence)
            current = named or current       # "Will monitor." belongs to the tag before it
            for tag in current:
                live = open_on.setdefault(tag, [])
                clear = NO_TROUBLE.search(sentence)
                kind, done = symptom(sentence), closes(sentence)
                match = next((t for t in live if t.kind == kind), None)
                if done:
                    hit = list(live) if SERVICE.search(sentence) else [match or live[-1]] if live else []
                    for t in hit:
                        add(t, e, True)
                    seen += hit
                elif kind and not clear:
                    if match is None:
                        match = Thread(tag, kind)
                        threads.append(match)
                    else:
                        live.remove(match)
                    live.append(match)
                    add(match, e, False)
                    seen.append(match)
                elif live and FOLLOW_UP.search(sentence):
                    if not (seen and seen[-1].tag == tag):     # already counted for this entry
                        add(live[-1], e, False)
                        seen.append(live[-1])
        for t in seen:
            if t.mentions[-1].closes and t in open_on[t.tag]:
                t.status = "closed"
                open_on[t.tag].remove(t)
        tagged += bool(current)

    last = entries[-1].shift
    for t in threads:
        if t.status != "closed":
            t.silent = last - t.last
            t.status = "quiet" if t.silent >= quiet_shifts else "active"
    return Result(len(entries), tagged, start, last + 1, quiet_shifts, shift_hours, threads)
