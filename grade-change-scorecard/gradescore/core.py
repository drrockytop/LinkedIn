"""Core analysis: find grade changes in a scanner log and score each one.

A grade change starts at the first sample tagged with the new grade. It ends
when basis weight and moisture have both stayed inside the new grade's
tolerance for SETTLE_MIN minutes. Everything between is change off-spec.
Each change is then compared with the best run of the same from -> to pair
in the same log: the gap is time and paper the machine has already shown it
can avoid.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from datetime import datetime

SETTLE_MIN = 10  # minutes both variables must hold in tolerance to count as on spec
REQUIRED = ("timestamp", "grade", "basis_weight_gsm", "moisture_pct")
GRADE_COLS = ("grade", "bw_target", "bw_tol", "moisture_target", "moisture_tol", "tons_per_hour")


@dataclass
class Spec:
    grade: str
    bw: float
    bw_tol: float
    moist: float
    moist_tol: float
    tph: float

    def bw_ok(self, v: float) -> bool:
        return abs(v - self.bw) <= self.bw_tol

    def moist_ok(self, v: float) -> bool:
        return abs(v - self.moist) <= self.moist_tol


@dataclass
class Sample:
    ts: datetime
    grade: str
    bw: float
    moist: float
    crew: str = ""


@dataclass
class Change:
    i: int  # index of the first sample on the new grade
    start: datetime
    src: str
    dst: str
    crew: str
    minutes: float  # minutes from the change to settled on spec
    settled: bool
    limiting: str  # "basis weight" or "moisture": the one that settled last
    overshoot: bool
    tons: float = 0.0  # off-spec tons during the change
    best: float = 0.0  # best minutes for this pair in the log
    avoidable_tons: float = 0.0
    heavier: bool = False  # True when the new grade has a higher basis weight target

    @property
    def pair(self) -> str:
        return f"{self.src} > {self.dst}"


@dataclass
class Pair:
    pair: str
    runs: list[Change] = field(default_factory=list)

    @property
    def avg(self) -> float:
        return sum(c.minutes for c in self.runs) / len(self.runs)

    @property
    def best(self) -> Change:
        return min(self.runs, key=lambda c: c.minutes)

    @property
    def worst(self) -> Change:
        return max(self.runs, key=lambda c: c.minutes)

    @property
    def avoidable_tons(self) -> float:
        return sum(c.avoidable_tons for c in self.runs)

    @property
    def tons(self) -> float:
        return sum(c.tons for c in self.runs)


@dataclass
class Scorecard:
    machine: str
    start: datetime
    end: datetime
    step: float
    changes: list[Change]
    pairs: list[Pair]
    other_offspec_min: float
    other_offspec_tons: float

    @property
    def days(self) -> float:
        return max((self.end - self.start).total_seconds() / 86400, 1e-9)

    @property
    def change_minutes(self) -> float:
        return sum(c.minutes for c in self.changes)

    @property
    def change_tons(self) -> float:
        return sum(c.tons for c in self.changes)

    @property
    def avoidable_tons(self) -> float:
        return sum(c.avoidable_tons for c in self.changes)

    @property
    def avoidable_share(self) -> float:
        return 100 * self.avoidable_tons / self.change_tons if self.change_tons else 0.0

    def per_week(self, x: float) -> float:
        return x * 7 / self.days


def _num(row: dict, key: str, line: int) -> float:
    try:
        return float(row[key])
    except (TypeError, ValueError):
        raise ValueError(f"line {line}: {key} is not a number: {row.get(key)!r}")


def read_grades(path: str) -> dict[str, Spec]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        rd = csv.DictReader(f)
        missing = [c for c in GRADE_COLS if c not in (rd.fieldnames or [])]
        if missing:
            raise ValueError(f"{path}: missing columns {', '.join(missing)}")
        out = {}
        for n, r in enumerate(rd, start=2):
            g = r["grade"].strip()
            out[g] = Spec(g, _num(r, "bw_target", n), _num(r, "bw_tol", n), _num(r, "moisture_target", n),
                          _num(r, "moisture_tol", n), _num(r, "tons_per_hour", n))
    if not out:
        raise ValueError(f"{path}: no grades")
    return out


def read_log(path: str) -> tuple[str, list[Sample]]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        rd = csv.DictReader(f)
        missing = [c for c in REQUIRED if c not in (rd.fieldnames or [])]
        if missing:
            raise ValueError(f"{path}: missing columns {', '.join(missing)}")
        machine, rows = "", []
        for n, r in enumerate(rd, start=2):
            try:
                ts = datetime.fromisoformat(r["timestamp"].strip())
            except ValueError:
                raise ValueError(f"line {n}: bad timestamp {r['timestamp']!r}")
            machine = machine or (r.get("machine") or "").strip()
            rows.append(Sample(ts, r["grade"].strip(), _num(r, "basis_weight_gsm", n),
                               _num(r, "moisture_pct", n), (r.get("crew") or "").strip()))
    if len(rows) < 2:
        raise ValueError(f"{path}: need at least two samples")
    rows.sort(key=lambda s: s.ts)
    return machine or "machine", rows


def sample_step(samples: list[Sample]) -> float:
    gaps = sorted((b.ts - a.ts).total_seconds() / 60 for a, b in zip(samples, samples[1:]))
    return gaps[len(gaps) // 2] or 1.0


def _settle_index(ok: list[bool], need: int) -> int | None:
    """First index from which `need` consecutive samples are True."""
    run = 0
    for i, v in enumerate(ok):
        run = run + 1 if v else 0
        if run >= need:
            return i - need + 1
    return None


def score_change(samples: list[Sample], i: int, j: int, spec: Spec, old: Spec | None, step: float) -> Change:
    """Score the change that starts at samples[i]; samples[j] is the next change (or end)."""
    seg = samples[i:j]
    need = max(1, round(SETTLE_MIN / step))
    bw_ok = [spec.bw_ok(s.bw) for s in seg]
    mo_ok = [spec.moist_ok(s.moist) for s in seg]
    both = _settle_index([a and b for a, b in zip(bw_ok, mo_ok)], need)
    k_bw, k_mo = _settle_index(bw_ok, need), _settle_index(mo_ok, need)
    settled = both is not None
    end_ts = seg[both].ts if settled else (samples[j].ts if j < len(samples) else seg[-1].ts)
    minutes = (end_ts - seg[0].ts).total_seconds() / 60
    k_bw = len(seg) if k_bw is None else k_bw
    k_mo = len(seg) if k_mo is None else k_mo
    limiting = "moisture" if k_mo > k_bw else "basis weight"
    overshoot = False
    if old is not None and spec.bw != old.bw:
        sign = 1 if spec.bw > old.bw else -1
        stop = both if settled else len(seg)
        overshoot = any(sign * (s.bw - spec.bw) > spec.bw_tol for s in seg[:stop])
    return Change(i, seg[0].ts, samples[i - 1].grade, spec.grade, seg[0].crew, minutes, settled, limiting,
                  overshoot, tons=minutes / 60 * spec.tph, heavier=old is not None and spec.bw > old.bw)


def analyze(machine: str, samples: list[Sample], specs: dict[str, Spec]) -> Scorecard:
    unknown = sorted({s.grade for s in samples} - specs.keys())
    if unknown:
        raise ValueError(f"grades missing from the grade table: {', '.join(unknown)}")
    step = sample_step(samples)
    starts = [i for i in range(1, len(samples)) if samples[i].grade != samples[i - 1].grade]
    bounds = starts + [len(samples)]
    changes = [score_change(samples, i, bounds[n + 1], specs[samples[i].grade], specs[samples[i - 1].grade], step)
               for n, i in enumerate(starts)]
    pairs: dict[str, Pair] = {}
    for c in changes:
        pairs.setdefault(c.pair, Pair(c.pair)).runs.append(c)
    for p in pairs.values():
        best = p.best.minutes
        for c in p.runs:
            c.best = best
            c.avoidable_tons = (c.minutes - best) / 60 * specs[c.dst].tph if len(p.runs) > 1 else 0.0
    ranked = sorted(pairs.values(), key=lambda p: (-p.avoidable_tons, -p.avg))
    # off-spec outside change windows: unplanned upsets and drift
    in_change = [False] * len(samples)
    for c in changes:
        n = round(c.minutes / step)
        for k in range(c.i, min(len(samples), c.i + n)):
            in_change[k] = True
    other = [s for k, s in enumerate(samples) if not in_change[k]
             and not (specs[s.grade].bw_ok(s.bw) and specs[s.grade].moist_ok(s.moist))]
    other_min = len(other) * step
    other_tons = sum(step / 60 * specs[s.grade].tph for s in other)
    return Scorecard(machine, samples[0].ts, samples[-1].ts, step, changes, ranked, other_min, other_tons)


def first_look(p: Pair) -> str:
    """Rule-based review question for a pair. Advisory: a place to start looking."""
    n = len(p.runs)
    moist = sum(c.limiting == "moisture" for c in p.runs)
    over = sum(c.overshoot for c in p.runs)
    if any(not c.settled for c in p.runs):
        return "At least one run never settled before the next change. Check that run first."
    if n == 1:
        return "Only one run in this log, so there is no best run to compare against yet."
    if over * 2 >= n and over:
        return (f"Basis weight overshot on {over} of {n} runs. Compare the stock flow and speed "
                "ramp of the best run with the slowest.")
    if moist * 2 > n:
        return (f"Moisture settled last on {moist} of {n} runs. Compare the dryer steam ramp "
                "of the best run with the slowest.")
    return (f"Basis weight settled last on {n - moist} of {n} runs. Walk through the best run's "
            "sequence with the crews.")
