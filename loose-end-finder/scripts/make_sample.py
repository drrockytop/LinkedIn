"""Write the synthetic shift log: 28 days, 12 h shifts, one fictional unit.

Every tag, entry and number is invented. `THREADS` holds the storyline of each
problem as (shift, text), so the tests can check the rules against the truth.
"""
import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

START, SHIFTS = datetime(2026, 11, 16, 6), 56

QUIET = {
    "P-204A": [(3, "P-204A outboard seal weeping, about a drip a second. Will monitor."), (4, "P-204A seal still weeping, no change."),
               (6, "P204A seal drip is up to 2 a second. Drip pan emptied."), (8, "P-204A seal leak steady. WO 48213 written."),
               (11, "P-204A seal still dripping. Emptied the pan again."), (14, "p-204a seal leak about the same."),
               (17, "P-204A seal still leaking. Will monitor.")],
    "E-310": [(10, "E-310 tube side DP up to 14 psi, looks like it is plugging."), (12, "E-310 DP at 15 psi."),
              (15, "E-310 still fouling, DP now 16 psi."), (19, "E-310 DP at 17 psi. Asked about a cleaning slot."),
              (22, "E-310 plugging getting worse. Passed to days.")],
    "LV-2215": [(20, "LV-2215 sticking around 30 percent."), (21, "LV-2215 sticking again, worked it by hand and it freed up."),
                (24, "LV-2215 hunting, level swinging a few percent."), (27, "LV-2215 sticking at 30 percent. Will monitor.")],
    "FT-1107": [(7, "FT-1107 reading low against the board."), (9, "FT-1107 still reading low, about 8 percent off."),
                (16, "FT-1107 reading low. Told the instrument shop.")],
    "TK-62": [(28, "TK-62 mixer making a rattling noise."), (30, "TK-62 mixer noise same as last night."),
              (33, "TK-62 mixer still noisy. Will keep an eye on it.")],
    "P-118B": [(36, "P-118B motor amps high, 62 against a normal of 54."), (38, "P-118B amps up again."),
               (41, "P-118B still pulling high amps. WO 48390 written.")],
    "K-101": [(25, "K-101 lube oil filter plugging, high DP alarm in."), (29, "K-101 lube filter DP still climbing. Waiting on filter elements.")],
    "HV-330": [(31, "HV-330 packing weeping at the stem."), (32, "HV-330 packing tightened, still weeping. Will monitor.")],
    "AT-905": [(40, "AT-905 analyzer stuck at 2.1."), (43, "AT-905 frozen again. Called the analyzer tech.")],
    "ST-418": [(14, "ST-418 steam trap blowing through. WO 48251 written.")],
    "TI-442": [(18, "TI-442 reading erratic. Will monitor.")],
}
ACTIVE = {
    "P-310A": [(48, "P-310A inboard bearing vibration up slightly."), (51, "P-310A vibration same as yesterday."), (54, "P-310A still vibrating. WO 48466 written.")],
    "FV-1310": [(52, "FV-1310 sticking on the way closed."), (55, "FV-1310 still sticking. Instrument tech called.")],
    "E-215": [(29, "E-215 channel head gasket weeping."), (30, "E-215 gasket still weeping. Will monitor."),
              (50, "E-215 gasket leak back and worse, bucket under it."), (53, "E-215 still leaking. Waiting on a gasket.")],
}
CLOSED = {
    "P-407": [(5, "P-407 seal leaking. Will monitor."), (21, "P-407 seal leak much worse overnight. Swapped to the spare."), (26, "P-407 seal replaced, back in service.")],
    "P-101B": [(0, "P-101B coupling guard rattling."), (1, "P-101B guard bolts replaced, no more noise.")],
    "LT-2201": [(2, "LT-2201 reading high against the sight glass."), (4, "LT-2201 recalibrated, reads normal now.")],
    "FV-1204": [(5, "FV-1204 hunting."), (6, "FV-1204 positioner needs to be replaced."), (9, "FV-1204 positioner replaced and stroking good.")],
    "E-112": [(8, "E-112 cooling water side plugged."), (10, "E-112 cleaned and back in service.")],
    "P-205B": [(11, "P-205B tripped on start."), (12, "P-205B breaker checked, still trips."), (13, "P-205B breaker replaced, running normal.")],
    "HV-118": [(13, "HV-118 packing leak."), (15, "HV-118 repacked, no leak.")],
    "TI-207": [(15, "TI-207 reading erratic."), (18, "TI-207 thermocouple replaced, reads good.")],
    "K-102": [(17, "K-102 cooler fan vibration high."), (18, "K-102 fan blade cleaned, still vibrating."), (20, "K-102 fan rebalanced, vibration back to normal.")],
    "S-14": [(19, "S-14 strainer plugged."), (20, "S-14 strainer cleaned.")],
    "P-302": [(22, "P-302 bearing running hot, 185 F."), (23, "P-302 bearing still running hot. Waiting on oil."), (25, "P-302 oil changed, bearing temperature back to normal.")],
    "LV-2108": [(24, "LV-2108 passing."), (28, "LV-2108 trim replaced and tested good.")],
    "FT-1015": [(27, "FT-1015 drifting."), (28, "FT-1015 impulse lines cleared, reads normal.")],
    "P-118A": [(30, "P-118A seal leak, small."), (33, "P-118A seal replaced but still leaking."), (37, "P-118A seal repaired, no leak after 4 hours.")],
    "AT-901": [(34, "AT-901 frozen."), (35, "AT-901 sample line cleared, reading normal.")],
    "E-220": [(37, "E-220 flange weeping."), (39, "E-220 gasket replaced, no visible leaks.")],
    "HV-512": [(42, "HV-512 won't close all the way."), (45, "HV-512 repaired and stroking smooth.")],
    "P-509": [(46, "P-509 noisy."), (47, "P-509 bearings replaced, running smooth.")],
}
ROUTINE = [
    "Unit steady at normal rate.", "Relieved crew, walked the unit.", "Made normal rounds, all readings in range.",
    "Caught the 0800 samples and sent them to the lab.", "Lab called, product on spec.", "Sampled at P-204A discharge, sent to lab.",
    "Swapped P-101A to P-101B for monthly rotation.", "Unloaded one chemical truck at TK-15.", "TK-40 gauged at 22 ft.",
    "Housekeeping on the pump alley.", "Greased bearings on K-103 per route.", "Rain most of the shift, checked the sumps.",
    "No leaks found on E-118 walkdown.", "Permits signed for insulation work near E-101.", "Topped up oil on P-601.",
    "Radio batteries changed out.", "Safety shower test done, all good.", "Feed rate raised 5 percent per the orders.",
    "Feed rate back to normal.", "TK-62 lined up to receive.", "Backwashed S-22 per schedule.", "Pulled bottom sample on C-11.",
    "Contractor crew on the unit until 1500.", "Blew down the level bridles on V-204.",
]


def rows():
    rnd = random.Random(9)
    out = []
    for group in (QUIET, ACTIVE, CLOSED):
        for story in group.values():
            for shift, text in story:
                out.append((START + timedelta(hours=12 * shift, minutes=rnd.randrange(60, 660)), text))
    for s in range(SHIFTS):
        for text in rnd.sample(ROUTINE, 5):
            out.append((START + timedelta(hours=12 * s, minutes=rnd.randrange(5, 715)), text))
    return sorted(out)


if __name__ == "__main__":
    path = Path(__file__).parent.parent / "looseends" / "data" / "shift_log_sample.csv"
    with open(path, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["timestamp", "entry"])
        w.writerows((f"{ts:%Y-%m-%d %H:%M}", text) for ts, text in rows())
    print("wrote", path)
