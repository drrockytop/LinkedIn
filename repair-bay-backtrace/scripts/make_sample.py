"""Regenerate the bundled SYNTHETIC repair log. Seeded, so output is stable.

python scripts/make_sample.py > backtrace/data/repair_log_sample.csv
"""

import csv
import random
import sys
from datetime import datetime, timedelta

FIRST, UNITS = 10401, 240
rng = random.Random(7)

BACKGROUND = [
    ("Final Line Audit", "IP harness connector n/s behind glovebox"),
    ("CVIS Lights", "radio no power, conn at back of radio loose"),
    ("Final Line Audit", "instrument cluster connector not seated"),
    ("Final Line Audit", "RH door trim panel loose at upper clips"),
    ("CVIS Lights", "LH rear window switch inop"),
    ("Final Line Audit", "RH mirror loose"),
    ("Water Test", "w/s leaking at upper RH corner"),
    ("Water Test", "backlite wet at lower edge"),
    ("Roll & Brake", "brake line not clipped at rr axle"),
    ("Final Line Audit", "fuel line clip missing at tank"),
    ("Roll & Brake", "RH stabilizer link no torque mark"),
    ("Roll & Brake", "clunk over bumps, LH strut top nut loose"),
    ("Roll & Brake", "LH tie rod jam nut loose"),
    ("Final Line Audit", "TPMS light on, RR tire low pressure"),
    ("Final Line Audit", "coolant low in reservoir"),
    ("Final Line Audit", "washer fluid empty"),
    ("Final Line Audit", "brake fluid overfill"),
    ("Final Line Audit", "driver seat rear bolt loose"),
    ("Final Line Audit", "console rattle at shifter bezel"),
    ("Final Line Audit", "2nd row headrest missing"),
    ("Paint Audit", "dirt nib on roof, polished"),
    ("Paint Audit", "paint run on LH quarter"),
    ("Paint Audit", "orange peel on hood"),
    ("Final Line Audit", "hood gap tight at RH fender"),
    ("Final Line Audit", "liftgate hard to close"),
    ("Final Line Audit", "LH front door sits high at belt"),
]

ACTIVE_REPEAT = [
    ("Final Line Audit", "LH fr wheel nut no torque mark"),
    ("Final Line Audit", "lug nut no torque mark RH rear"),
    ("Roll & Brake", "wheel nut loose LH rear, retorqued"),
    ("Final Line Audit", "RF wheel nut no torque mark"),
    ("Final Line Audit", "wheel nut no torque mark LR"),
    ("Final Line Audit", "LH fr wheel nut - trq mark missing, checked ok"),
]

QUIET_REPEAT = [
    ("Water Test", "LH fr door seal n/s at a-pillar, water on carpet"),
    ("Water Test", "RH rr door seal not seated at bottom"),
    ("Final Line Audit", "door seal not seated LH rear"),
    ("Water Test", "LF door seal not seated, reseated"),
]

AMBIGUOUS = [
    ("Final Line Audit", "scratch on LH quarter, light"),
    ("Final Line Audit", "squeak behind dash at idle, could not find"),
    ("Roll & Brake", "pulls right at 40 mph"),
    ("Final Line Audit", "small ding RH front fender"),
    ("CVIS Lights", "LH headlamp aim high"),
    ("Final Line Audit", "wind noise RH side over 50"),
    ("Final Line Audit", "trim scuff on b-pillar"),
    ("Roll & Brake", "ABS light on at start"),
    ("Final Line Audit", "missing owner manual"),
    ("Final Line Audit", "grease smear on headliner"),
    ("Final Line Audit", "loose clip rattling somewhere RR"),
    ("CVIS Lights", "backup camera no image"),
]

events = []
# background notes are spread out so they do not form repeats by chance
bg = BACKGROUND * 2
for seq, item in zip(rng.sample(range(FIRST, FIRST + UNITS - 40), len(bg)), bg):
    events.append((seq, item))
for seq, item in zip([10420, 10428, 10437, 10446], QUIET_REPEAT):
    events.append((seq, item))
for seq, item in zip([10603, 10611, 10618, 10626, 10632, 10638], ACTIVE_REPEAT):
    events.append((seq, item))
for seq, item in zip(rng.sample(range(FIRST + UNITS - 40, FIRST + UNITS), 6),
                     rng.sample(BACKGROUND[:13], 6)):
    events.append((seq, item))
for seq, item in zip(rng.sample(range(FIRST, FIRST + UNITS), len(AMBIGUOUS)), AMBIGUOUS):
    events.append((seq, item))
events.sort()

start = datetime(2026, 3, 2, 6, 0)
w = csv.writer(sys.stdout, lineterminator="\n")
w.writerow(["seq", "timestamp", "shift", "found_at", "note"])
for seq, (where, note) in events:
    t = start + timedelta(minutes=(seq - FIRST) * 4)  # one unit off line every 4 min
    shift = "A" if 6 <= t.hour < 14 else "B" if 14 <= t.hour < 22 else "C"
    w.writerow([seq, t.strftime("%Y-%m-%d %H:%M"), shift, where, note])
