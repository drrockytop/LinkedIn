"""Regenerate the synthetic sample: python scripts/make_sample.py

Four made-up habits over eight weeks (Mon Nov 2 to Sun Dec 27, 2026). The
numbers the tool reports come from analysing this file; nothing here is
real data about a real person.
"""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(11)
START, DAYS = date(2026, 11, 2), 56
HABITS = ["Walk 30 minutes", "Read 20 pages", "Spanish lesson", "Stretch 10 minutes"]
BASE = {"Walk 30 minutes": .13, "Read 20 pages": .16, "Spanish lesson": .2, "Stretch 10 minutes": .12}
TRAVEL = {date(2026, 11, 25), date(2026, 11, 26), date(2026, 11, 27), date(2026, 11, 28),
          date(2026, 12, 18), date(2026, 12, 19)}
NOTES = {
    "work": ["worked late", "work ran late, got home at 8", "late meeting", "deadline at work", "stayed late at the office"],
    "travel": ["travel day", "on the road", "hotel, no time", "flight delayed", "driving all day"],
    "tired": ["too tired", "exhausted", "wiped out after the week", "slept badly, no energy"],
    "weather": ["pouring rain", "too cold and icy", "rain all day"],
    "social": ["dinner with friends", "friends over", "party ran late", "neighbors came by"],
    "forgot": ["forgot", "totally forgot", "slipped my mind"],
    "": ["", "", "", "skipped", "just didn't", "meh"],
}


def reason_for(day: date, habit: str, run: int) -> str:
    if day in TRAVEL:
        return "travel"
    if run >= 1 and random.random() < .5:
        return ""  # second and later misses often go unexplained
    pool = ["work"] * (4 if day.weekday() in (2, 3) else 1) + ["tired"] * 2 + ["social"] * (3 if day.weekday() >= 4 else 1) \
        + ["forgot"] * 2 + [""] * 2
    if habit == "Walk 30 minutes":
        pool += ["weather"] * 3
    return random.choice(pool)


rows = []
for habit in HABITS:
    run = 0
    for i in range(DAYS):
        day = START + timedelta(days=i)
        p = BASE[habit] + (.12 if day.weekday() == 3 else .05 if day.weekday() == 2 else 0)
        if run == 1:
            p = .17
        elif run >= 2:
            p = .68
        if day in TRAVEL:
            p = .85
        missed = random.random() < p
        note = random.choice(NOTES[reason_for(day, habit, run)]) if missed else ""
        rows.append([day.isoformat(), habit, 0 if missed else 1, note])
        run = run + 1 if missed else 0

rows.sort()
out = Path(__file__).resolve().parents[1] / "streakbreak" / "sample_data" / "habits.csv"
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["date", "habit", "done", "note"])
    w.writerows(rows)
print(out, len(rows), "rows")
