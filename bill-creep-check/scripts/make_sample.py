"""Regenerate the bundled synthetic sample: python scripts/make_sample.py

Every merchant name here is invented. The file is deterministic (fixed seed).
"""
from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "billcreep" / "sample_data" / "transactions.csv"
START, END = date(2024, 12, 1), date(2026, 11, 30)
rng = random.Random(6)


def months():
    y, m = START.year, START.month
    while date(y, m, 1) <= END:
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def price_at(schedule, d):
    p = schedule[0][1]
    for since, amt in schedule:
        if d >= since:
            p = amt
    return p


# (day of month, descriptions, [(effective date, amount), ...])
MONTHLY = [
    (4, ["STREAMCO.COM 866-555-0110 CA", "POS PURCHASE STREAMCO*MEMBERSHIP"],
     [(START, 15.49), (date(2025, 3, 1), 17.99), (date(2026, 1, 1), 19.99)]),
    (9, ["TUNEBOX MUSIC 800-555-0187", "TUNEBOX*MUSIC REF#{n}"],
     [(START, 10.99), (date(2025, 7, 1), 11.99), (date(2026, 9, 1), 12.99)]),
    (12, ["ACH DEBIT NORTHWIRE INTERNET {n}", "NORTHWIRE*INTERNET SVC"],
     [(START, 55.00), (date(2025, 2, 1), 70.00), (date(2026, 2, 1), 80.00)]),
    (15, ["PEAKMOBILE WIRELESS {n} TX", "PEAKMOBILE*AUTOPAY"],
     [(START, 45.00), (date(2025, 6, 1), 50.00)]),
    (18, ["SHIELDLINE AUTO INS PMT {n}", "ACH DEBIT SHIELDLINE INSURANCE"],
     [(START, 128.40), (date(2025, 6, 1), 141.20), (date(2025, 12, 1), 156.90)]),
    (2, ["IRONWORKS GYM CLUB FEE", "IRONWORKS GYM {n}"],
     [(START, 29.99), (date(2026, 1, 1), 34.99)]),
    (21, ["CLOUDLOCKER STORAGE", "CLOUDLOCKER*2TB PLAN"], [(START, 2.99)]),
    (24, ["DAILY LEDGER DIGITAL", "DAILY LEDGER*SUBSCRIPTION"],
     [(START, 4.00), (date(2025, 6, 1), 17.00)]),
    (27, ["HOMEWATCH SECURITY MONITOR", "HOMEWATCH*MONTHLY {n}"], [(START, 39.99)]),
]
ANNUAL = [
    ((2, 14), ["PHOTOVAULT PRO ANNUAL", "PHOTOVAULT*PRO PLAN"], [(START, 59.99), (date(2026, 1, 1), 79.99)]),
    ((12, 19), ["WARDEN ANTIVIRUS RENEWAL", "WARDEN*SECURITY SUITE"], [(START, 49.99), (date(2025, 12, 1), 69.99)]),
    ((4, 6), ["ROADSIDE CLUB MEMBERSHIP", "ROADSIDE CLUB ANNUAL"], [(START, 79.00)]),
]


def main() -> None:
    rows = []
    for y, m in months():
        for i, (day, descs, sched) in enumerate(MONTHLY):
            d = date(y, m, min(28, max(1, day + rng.choice([0, 0, 0, 1, -1, 2]))))
            if START <= d <= END:
                desc = rng.choice(descs).format(n=rng.randint(10000, 99999))
                rows.append((d, desc, -price_at(sched, d)))
        d = date(y, m, 20)
        rows.append((d, f"CITY WATER UTIL BILL {rng.randint(1000, 9999)}", -round(rng.uniform(38, 71), 2)))
        for (am, ad), descs, sched in ANNUAL:
            if m == am:
                d = date(y, m, ad)
                if START <= d <= END:
                    rows.append((d, rng.choice(descs), -price_at(sched, d)))
        rows.append((date(y, m, 1), "PAYROLL DEPOSIT", 2500.00))
    d = START
    while d <= END:  # everyday noise: groceries, fuel, food, hardware
        rows.append((d, f"FRESHWAY MARKET #0{rng.randint(100, 999)}", -round(rng.uniform(58, 182), 2)))
        if rng.random() < 0.8:
            rows.append((d + timedelta(days=rng.randint(1, 5)), f"QUIKFUEL {rng.randint(1000, 9999)}", -round(rng.uniform(31, 64), 2)))
        if rng.random() < 0.6:
            rows.append((d + timedelta(days=rng.randint(0, 6)), rng.choice(["TACO RIO", "BLUE PLATE DINER", "SLICE HOUSE PIZZA"]), -round(rng.uniform(14, 72), 2)))
        if rng.random() < 0.15:
            rows.append((d + timedelta(days=3), "HARDWARE DEPOT 0441", -round(rng.uniform(9, 140), 2)))
        d += timedelta(days=7)
    rows = [r for r in rows if START <= r[0] <= END]
    rows.sort()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Date", "Description", "Amount"])
        for d, desc, amt in rows:
            w.writerow([d.isoformat(), desc, f"{amt:.2f}"])
    print(f"wrote {len(rows)} rows to {OUT}")


if __name__ == "__main__":
    main()
