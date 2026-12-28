"""Regenerate the bundled synthetic sample: python scripts/make_sample.py

Writes fixhold/data/sample_cas.csv (corrective actions) and
fixhold/data/sample_defects.csv (defect log) for a fictional trim-and-final
assembly area. Every row is synthetic. The seed is fixed, so the files are
the same on every run.

The generator only decides how often each defect keeps happening after a
fix. Whether a fix "held" is computed later by fixhold.core from the two
files, the same way it would be for real data.
"""
from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 23
START, END = date(2026, 1, 5), date(2026, 12, 20)
OUT = Path(__file__).resolve().parent.parent / "fixhold" / "data"

PAIRS = [  # station, defect, base defects per week, strong fix text (error-proof, automate)
    ("OP40 Seat install", "Torque miss: seat bolt", 2.2,
     "Bolt count sensor on fixture; seat cannot release with a bolt missing",
     "DC nutrunner with torque and angle monitoring, interlocked to line release"),
    ("OP25 Door trim", "Missing clip: door trim panel", 2.6,
     "Poka-yoke pin added so the clip cannot be skipped",
     "Vision check of clip positions before door marriage"),
    ("OP31 IP harness", "Connector not seated: IP harness", 1.8,
     "Keyed connector housing released with supplier; cannot half-seat",
     "Automated pull test on connector at station"),
    ("OP12 Wheel line", "Wrong part: wheel center cap", 1.1,
     "Cap design change: one part number for all trims",
     "Vision system checks cap part number before release"),
    ("OP55 Glass", "Seal not seated: windshield", 1.4,
     "Locator tabs added to seal; cannot be placed off the flange",
     "Robot applies seal bead; bead vision check added"),
    ("OP62 Fluid fill", "Short fill: coolant", 1.0,
     "Fill head redesigned to seal on neck; cannot start unseated",
     "Automated fill volume check with PLC limit"),
    ("OP18 Liftgate", "Scratch: liftgate paint", 1.6,
     "Carrier redesigned with soft contact points only",
     "Robot transfer replaces manual liftgate lift"),
    ("OP47 Underbody", "Hose clamp misaligned", 1.3,
     "Pre-oriented clamp with locating tab; cannot install rotated",
     "Vision check of clamp angle before release"),
    ("OP70 Final line", "Label missing: tire placard", 0.9,
     "Design change: placard bracket locates label, line cannot release without it",
     "Label scanner interlocked to line release"),
    ("OP33 Headliner", "Headliner clip loose", 1.5,
     "Clip changed to push-lock with click feedback; cannot sit half-engaged",
     "Automated press with force monitoring seats all clips"),
    ("OP08 Hood fit", "Gap out of spec: hood to fender", 1.2,
     "Hinge fixture with hard stops replaces manual set",
     "Automated gap and flush measurement with PLC limit"),
    ("OP52 Console", "Console screw stripped", 1.0,
     "Screw boss redesigned with supplier; thread-forming screw released",
     "DC screwdriver with torque monitoring, interlocked to release"),
]

# How the defect rate behaves after each kind of fix: (multiplier, days until
# the effect fades back toward the old rate; None = it does not fade).
EFFECT = {
    "Error-proof": (0.03, None),
    "Automate": (0.08, None),
    "Simplify": (0.25, 200),
    "Inspect": (0.45, 90),
    "Retrain only": (0.6, 30),
    "Unclear": (0.80, 30),
}

ACTIONS = {
    "Simplify": [
        "Color-coded bins and dedicated rack at station",
        "Kitting cart with one slot per clip; empty slot is visible",
        "Shadow board and 5S of station; visual aid at eye level",
        "Moved fastener tray to point of use",
    ],
    "Inspect": [
        "Added 100% check at end of line audit",
        "Added gauge check every hour at station",
        "Increased audit frequency to every 20 units",
        "Team leader layered audit added to checklist",
    ],
    "Retrain only": [
        "Retrained operators on work instruction",
        "Toolbox talk with all shifts; reminded to follow standard work",
        "Operator coached and re-certified on station",
        "Awareness session held; signed training record",
        "Updated work instruction and retrained crew",
        "Discussed with operator; re-instructed on the standard",
    ],
    "Unclear": [
        "Monitoring for two weeks",
        "Reviewed at production meeting",
    ],
}

ROOTS = {
    "people": ["Operator error", "Operator did not follow work instruction", "Human error, new team member",
               "Operator missed step during rebalance"],
    "process": ["Station gives no feedback when the step is missed", "Fixture allows a wrong load",
                "Parts presented away from point of use", "Similar part numbers stored side by side",
                "Tool or process not monitored"],
}

# Fix chosen for successive CAs on the same pair: weak fixes first, as plants
# often try, then sometimes a stronger fix after repeats.
KINDS = ["Retrain only", "Unclear", "Inspect", "Simplify", "Automate", "Error-proof"]
EARLY = [6, 2, 3, 2, 1, 1]  # weights for a pair's first CAs
LATE = [3, 1, 3, 3, 2, 2]   # weights once a pair has had two CAs


def effect(rng: random.Random, kind: str) -> tuple[float, float | None]:
    """Per-CA effect with spread: some training sticks, some strong fixes get bypassed."""
    m, fade = EFFECT[kind]
    if fade is None:
        return (0.6, 60.0) if rng.random() < 0.15 else (m, None)
    return min(1.0, m * rng.uniform(0.5, 1.4)), fade * rng.uniform(0.6, 2.2)


def main() -> None:
    rng = random.Random(SEED)
    cas, defects, n = [], [], 0
    for pi, (station, defect, base, ep_fix, auto_fix) in enumerate(PAIRS):
        rate, fix_day, fix_kind, open_ca = base / 7.0, None, None, None
        recent: list[date] = []
        step = 0
        day = START
        while day <= END:
            mult = 1.0
            if fix_kind:
                m, fade = fix_kind
                age = (day - fix_day).days
                mult = m if fade is None else m + (1 - m) * min(1.0, age / fade)
            if rng.random() < rate * mult:
                qty = 1 + (rng.random() < 0.25)
                defects.append((day, station, defect, qty))
                recent.append(day)
            recent = [d for d in recent if (day - d).days <= 14]
            # Open a CA when defects cluster and no CA is open.
            if open_ca is None and len(recent) >= 3 and (fix_day is None or (day - fix_day).days > 10):
                kind = rng.choices(KINDS, EARLY if step < 2 else LATE)[0]
                step += 1
                open_ca = (day, kind)
            if open_ca and (day - open_ca[0]).days >= rng.randrange(9, 22):
                opened, kind = open_ca
                n += 1
                people = kind in ("Retrain only", "Unclear") or rng.random() < 0.2
                root = rng.choice(ROOTS["people" if people else "process"])
                cas.append((f"CA-{2600 + n}", opened, day, station, defect, root, {"Error-proof": ep_fix, "Automate": auto_fix}.get(kind) or rng.choice(ACTIONS[kind])))
                fix_day, fix_kind, open_ca, recent = day, effect(rng, kind), None, []
            day += timedelta(days=1)
    cas.sort(key=lambda r: (r[2], r[3]))
    cas = [(f"CA-{2601 + i}", *r[1:]) for i, r in enumerate(cas)]  # number in closing order
    defects.sort()
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "sample_cas.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ca_id", "opened", "closed", "station", "defect", "root_cause", "action"])
        for r in cas:
            w.writerow([r[0], r[1].isoformat(), r[2].isoformat(), *r[3:]])
    with open(OUT / "sample_defects.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "station", "defect", "qty"])
        for d, s, df, q in defects:
            w.writerow([d.isoformat(), s, df, q])
    print(f"{len(cas)} corrective actions, {len(defects)} defect rows")


if __name__ == "__main__":
    main()
