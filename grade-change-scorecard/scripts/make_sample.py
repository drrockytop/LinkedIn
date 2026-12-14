"""Regenerate the bundled SYNTHETIC sample: python scripts/make_sample.py

One week of 2-minute scanner averages (basis weight and moisture) for a
fictional containerboard machine, "PM3", with 15 grade changes and a few
moisture upsets. Nothing here comes from a real mill.
"""
import csv
import math
import random
from datetime import datetime, timedelta
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "gradescore" / "data"
STEP = 2  # minutes between samples
START = datetime(2026, 11, 30, 6, 0)
DEAD = 4  # minutes of dead time before the sheet responds

GRADES = [  # grade, bw target, bw tol, moisture target, moisture tol, t/h
    ("MD-112", 112, 2.5, 8.0, 0.6, 40),
    ("LB-127", 127, 2.5, 7.5, 0.6, 42),
    ("LB-150", 150, 3.0, 7.5, 0.6, 45),
    ("LB-186", 186, 3.5, 7.8, 0.6, 47),
]
SPEC = {g[0]: g for g in GRADES}

# (grade entered, hours on grade, bw time constant, overshoot, moisture bump, moisture tau)
SCHEDULE = [
    ("LB-127", 10, None, False, 0, 1),
    ("LB-150", 11, 6, False, 0.6, 6),
    ("LB-186", 12, 8, False, 2.2, 16),
    ("LB-150", 9, 7, False, -0.8, 8),
    ("LB-127", 10, 6, False, -0.5, 6),
    ("MD-112", 14, 9, True, 0.4, 6),
    ("LB-127", 8, 6, False, 0.6, 7),
    ("LB-150", 10, 11, True, 0.7, 7),
    ("LB-186", 13, 7, False, 1.0, 7),
    ("LB-127", 8, 9, False, -1.2, 9),
    ("MD-112", 12, 5, False, 0.3, 5),
    ("LB-127", 9, 10, True, 0.9, 9),
    ("LB-150", 11, 7, False, 0.6, 6),
    ("LB-186", 12, 8, False, 2.0, 15),
    ("LB-150", 10, 9, False, -1.0, 10),
    ("LB-127", 9, 8, False, -0.7, 8),
]
UPSETS = [(datetime(2026, 12, 1, 23, 10), 34, 1.3), (datetime(2026, 12, 3, 13, 40), 26, -1.2),
          (datetime(2026, 12, 5, 9, 20), 40, 1.4)]


def crew(ts):
    shift = (ts - START).total_seconds() // (12 * 3600)
    return "ABCD"[int(shift) % 4]


def main():
    rnd = random.Random(7)
    rows, t, prev = [], START, None
    for grade, hours, tau, over, mamp, mtau in SCHEDULE:
        g = SPEC[grade]
        old_bw = SPEC[prev][1] if prev else g[1]
        delta = g[1] - old_bw
        for k in range(int(hours * 60 / STEP)):
            m = k * STEP
            bw, mo = g[1], g[3]
            if prev and tau:
                if m < DEAD:
                    bw = old_bw
                else:
                    x = m - DEAD
                    shape = math.exp(-x / tau)
                    if over:  # underdamped: swings past the new target before settling
                        shape = math.exp(-x / (tau * 1.4)) * math.cos(x / (tau * 0.6))
                    bw = g[1] - delta * shape
                    mo = g[3] + mamp * (x / mtau) * math.exp(1 - x / mtau)  # bump peaks at mtau
            for ut, dur, amp in UPSETS:
                d = (t - ut).total_seconds() / 60
                if 0 <= d <= dur:
                    mo += amp * math.sin(math.pi * d / dur)
            bw += rnd.gauss(0, 0.55)
            mo += rnd.gauss(0, 0.12)
            rows.append([t.strftime("%Y-%m-%d %H:%M"), "PM3", grade, crew(t), "%.1f" % bw, "%.2f" % mo])
            t += timedelta(minutes=STEP)
        prev = grade
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "pm3_scanner_sample.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "machine", "grade", "crew", "basis_weight_gsm", "moisture_pct"])
        w.writerows(rows)
    with open(OUT / "grades_sample.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["grade", "bw_target", "bw_tol", "moisture_target", "moisture_tol", "tons_per_hour"])
        w.writerows(GRADES)
    print("wrote", len(rows), "rows")


if __name__ == "__main__":
    main()
