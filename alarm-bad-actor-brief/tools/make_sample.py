"""Regenerate the bundled SYNTHETIC alarm journal (seeded, reproducible).

python tools/make_sample.py > alarmbrief/sample_journal.csv
"""
import random
from datetime import datetime, timedelta

rng = random.Random(1802)
START = datetime(2027, 3, 1, 0, 0, 0)
DAYS = 7
SPAN = DAYS * 86400
rows = []  # (ts, tag, state, priority, description)


def alarm(ts, tag, pri, desc, on_seconds):
    rows.append((ts, tag, "ALM", pri, desc))
    if on_seconds is not None:
        rows.append((ts + timedelta(seconds=on_seconds), tag, "RTN", pri, desc))


# Background tags: modest, independent alarm rates.
background = [
    ("TI-1105", "Low", "Atm column top temp high"), ("PI-1110", "Low", "Column pressure high"),
    ("LI-1120", "Medium", "Reflux drum level high"), ("FI-1310", "Low", "Stripping steam flow low"),
    ("TI-3301", "Low", "Heater pass 1 outlet temp high"), ("AI-6001", "Medium", "Flue gas O2 low"),
    ("PI-2210", "Low", "Desalter pressure low"), ("LI-2220", "Low", "Desalter interface high"),
    ("TI-4120", "Low", "Exchanger E-412 outlet temp high"), ("FI-5010", "Medium", "Fuel gas flow low"),
    ("PI-5020", "Low", "Fuel gas header pressure low"), ("VI-7002", "High", "Pump P-701 vibration high"),
]
for tag, pri, desc in background:
    for _ in range(rng.randint(6, 22)):
        alarm(START + timedelta(seconds=rng.uniform(0, SPAN)), tag, pri, desc, rng.uniform(120, 3600))

# 1. Chattering level alarm: bursts of 3-6 alarms inside a minute.
for _ in range(DAYS * 9):
    t = START + timedelta(seconds=rng.uniform(0, SPAN - 300))
    for _ in range(rng.randint(3, 6)):
        alarm(t, "LI-2104", "Medium", "Desalter water level high", rng.uniform(2, 6))
        t += timedelta(seconds=rng.uniform(4, 12))

# 2. Short-lived heater temperature alarm.
for _ in range(DAYS * 22):
    alarm(START + timedelta(seconds=rng.uniform(0, SPAN)), "TI-3307", "High",
          "Heater pass 3 skin temp high", rng.uniform(1.5, 7))

# 3. Consequential pair: FI-1202 follows FI-1201 within seconds.
for _ in range(DAYS * 5):
    t = START + timedelta(seconds=rng.uniform(0, SPAN))
    alarm(t, "FI-1201", "Low", "Crude charge flow low", rng.uniform(60, 400))
    if rng.random() < 0.92:
        alarm(t + timedelta(seconds=rng.uniform(2, 8)), "FI-1202", "Low",
              "Crude charge pass B flow low", rng.uniform(60, 400))

# 4. Two standing alarms that never return.
alarm(START + timedelta(days=1, hours=3, minutes=12), "PDI-4410", "Medium", "Filter F-441 dP high", None)
alarm(START + timedelta(days=2, hours=9, minutes=40), "LAL-5502", "High", "Slop drum level low", None)

# 5. Compressor trip flood: 49 alarms in about 20 minutes.
trip = START + timedelta(days=4, hours=14, minutes=2)
flood_tags = [
    ("XA-8001", "High", "Compressor K-801 trip"), ("PI-8010", "High", "K-801 suction pressure high"),
    ("PI-8020", "Medium", "K-801 discharge pressure low"), ("TI-8030", "Low", "K-801 discharge temp low"),
    ("FI-8040", "Medium", "Off-gas flow low"), ("PI-8050", "Medium", "Flare header pressure high"),
] + [(f"XI-80{n:02d}", "Low", f"K-801 auxiliary signal {n}") for n in range(60, 79)]
# 25 tags alarm once in the first 10 minutes, 24 of them again in the next 10 minutes.
for i in range(49):
    tag, pri, desc = flood_tags[i % 25]
    alarm(trip + timedelta(seconds=i * 24 + rng.uniform(0, 6)), tag, pri, desc, rng.uniform(20, 90))

rows = [r for r in rows if r[0] < START + timedelta(seconds=SPAN)]
rows.sort(key=lambda r: r[0])
print("# SYNTHETIC SAMPLE DATA: invented crude unit console journal, seeded, for demonstration only")
print("timestamp,tag,state,priority,description")
for ts, tag, state, pri, desc in rows:
    print(f"{ts:%Y-%m-%d %H:%M:%S},{tag},{state},{pri},{desc}")
