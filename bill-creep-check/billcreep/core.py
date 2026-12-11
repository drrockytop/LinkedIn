"""Find recurring charges in a bank CSV export and measure how much they crept up.

Offline and deterministic: merchant names are cleaned with rules, recurring
charges are found by their spacing, and price changes are found by comparing
each charge with the price level before it.
"""
from __future__ import annotations

import csv
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from statistics import median

# Bank-export noise that never identifies the merchant.
PREFIXES = ("POS PURCHASE", "DEBIT CARD PURCHASE", "ACH DEBIT", "RECURRING PAYMENT", "PAYMENT TO", "POS")
DROP_WORDS = {"INC", "LLC", "CO", "CORP", "REF", "PMT", "AUTOPAY", "PAYMENT", "BILL", "THE"}
GENERIC_FIRST = {"CITY", "SQ", "TST", "PAYPAL", "AMZN", "GOOGLE", "APPLE", "THE"}
STATES = {"AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS",
          "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY",
          "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV",
          "WI", "WY"}
CADENCES = (("monthly", 12, 25, 36), ("quarterly", 4, 84, 98), ("annual", 1, 340, 390))


@dataclass
class Txn:
    day: date
    desc: str
    amount: float  # positive = money out


@dataclass
class Change:
    day: date
    old: float
    new: float

    @property
    def pct(self) -> float:
        return (self.new - self.old) / self.old * 100 if self.old else 0.0

    @property
    def promo_end(self) -> bool:
        return self.old > 0 and self.new / self.old >= 1.8


@dataclass
class Recurring:
    key: str
    name: str
    cadence: str
    per_year: int
    charges: list[Txn]
    changes: list[Change] = field(default_factory=list)
    variable: bool = False

    @property
    def first(self) -> float:
        return self.charges[0].amount

    @property
    def current(self) -> float:
        return self.charges[-1].amount

    @property
    def raises(self) -> list[Change]:
        return [c for c in self.changes if c.new > c.old]

    @property
    def annual_extra(self) -> float:
        return 0.0 if self.variable else round((self.current - self.first) * self.per_year, 2)

    def monthly_equiv(self, price: float) -> float:
        return price * self.per_year / 12

    def price_on(self, d: date) -> float | None:
        p = None
        for t in self.charges:
            if t.day <= d:
                p = t.amount
        return p


@dataclass
class Report:
    start: date
    end: date
    n_txns: int
    items: list[Recurring]

    @property
    def scored(self) -> list[Recurring]:
        return sorted([r for r in self.items if not r.variable], key=lambda r: -r.annual_extra)

    @property
    def raised(self) -> list[Recurring]:
        return [r for r in self.scored if r.annual_extra > 0]

    @property
    def annual_extra(self) -> float:
        return round(sum(r.annual_extra for r in self.scored), 2)

    @property
    def monthly_then(self) -> float:
        return round(sum(r.monthly_equiv(r.first) for r in self.scored), 2)

    @property
    def monthly_now(self) -> float:
        return round(sum(r.monthly_equiv(r.current) for r in self.scored), 2)

    @property
    def pct_up(self) -> float:
        return round((self.monthly_now - self.monthly_then) / self.monthly_then * 100, 1) if self.monthly_then else 0.0

    @property
    def n_raises(self) -> int:
        return sum(len(r.raises) for r in self.scored)

    def timeline(self) -> list[dict]:
        """Monthly-equivalent recurring cost per month: what you paid vs. the same items at first price."""
        out, y, m = [], self.start.year, self.start.month
        while date(y, m, 1) <= self.end:
            nxt = date(y + (m == 12), 1 if m == 12 else m + 1, 1)
            eom = date.fromordinal(nxt.toordinal() - 1)
            base = paid = 0.0
            for r in self.scored:
                p = r.price_on(eom)
                if p is not None:
                    base += r.monthly_equiv(r.first)
                    paid += r.monthly_equiv(p)
            out.append({"month": f"{y}-{m:02d}", "base": round(base, 2), "paid": round(paid, 2)})
            y, m = nxt.year, nxt.month
        return out

    def renewals(self, within_days: int = 120) -> list[tuple[Recurring, date, int]]:
        res = []
        for r in self.scored:
            if r.cadence == "annual":
                nxt = date.fromordinal(r.charges[-1].day.toordinal() + 365)
                left = (nxt - self.end).days
                if 0 <= left <= within_days:
                    res.append((r, nxt, left))
        return sorted(res, key=lambda x: x[2])


def clean_name(desc: str) -> str:
    s = desc.upper().replace("*", " ").replace(".COM", " ")
    for p in PREFIXES:
        if s.startswith(p + " "):
            s = s[len(p) + 1:]
            break
    s = re.sub(r"REF#\S*|#\S*", " ", s)
    toks = [t for t in re.split(r"[^A-Z0-9&']+", s) if t]
    toks = [t for t in toks if not any(ch.isdigit() for ch in t) and t not in DROP_WORDS]
    if len(toks) > 1 and toks[-1] in STATES:
        toks = toks[:-1]
    return " ".join(toks) or desc.strip().upper()


def merchant_key(desc: str) -> str:
    toks = clean_name(desc).split()
    if not toks:
        return desc.upper()
    return " ".join(toks[:2]) if toks[0] in GENERIC_FIRST and len(toks) > 1 else toks[0]


def _parse_date(s: str) -> date:
    s = s.strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%d-%b-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"unrecognized date: {s!r}")


def _num(s: str) -> float:
    s = (s or "").strip().replace("$", "").replace(",", "")
    if s.startswith("(") and s.endswith(")"):
        s = "-" + s[1:-1]
    return float(s) if s else 0.0


def read_csv(path) -> list[Txn]:
    """Read a bank export with Date, Description and either Amount (debits negative) or Debit/Credit columns."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return []
    cols = {c.lower().strip(): c for c in rows[0]}
    dcol = next((cols[c] for c in ("date", "posted date", "transaction date", "posting date") if c in cols), None)
    tcol = next((cols[c] for c in ("description", "payee", "merchant", "name", "memo") if c in cols), None)
    if not dcol or not tcol:
        raise ValueError("CSV needs a Date column and a Description column")
    out = []
    for r in rows:
        if "amount" in cols:
            amt = -_num(r[cols["amount"]])
        elif "debit" in cols:
            amt = _num(r[cols["debit"]]) - _num(r.get(cols.get("credit", ""), "") or "")
        else:
            raise ValueError("CSV needs an Amount column or Debit/Credit columns")
        if amt > 0:  # money out only
            out.append(Txn(_parse_date(r[dcol]), r[tcol].strip(), round(abs(amt), 2)))
    return sorted(out, key=lambda t: t.day)


def _changes(charges: list[Txn]) -> list[Change]:
    level, out = charges[0].amount, []
    for t in charges[1:]:
        if abs(t.amount - level) > max(0.5, 0.02 * level):
            out.append(Change(t.day, level, t.amount))
            level = t.amount
    return out


def _common_name(names: list[str]) -> str:
    toks = [n.split() for n in names]
    pre = []
    for col in zip(*toks):
        if len(set(col)) > 1:
            break
        pre.append(col[0])
    return " ".join(pre or toks[0][:1]).title()


def detect(txns: list[Txn]) -> Report:
    if not txns:
        raise ValueError("no debit transactions found")
    groups: dict[str, list[Txn]] = defaultdict(list)
    for t in txns:
        groups[merchant_key(t.desc)].append(t)
    items = []
    for key, ch in groups.items():
        ch.sort(key=lambda t: t.day)
        if len(ch) < 2:
            continue
        gap = median((b.day - a.day).days for a, b in zip(ch, ch[1:]))
        cad = next((c for c in CADENCES if c[2] <= gap <= c[3]), None)
        if not cad or (cad[0] != "annual" and len(ch) < 3):
            continue
        if cad[0] == "monthly":
            doms = [t.day.day for t in ch]
            mid = median(doms)
            if median(abs(d - mid) for d in doms) > 3:  # bills land on the same day; restaurants do not
                continue
        name = _common_name([clean_name(t.desc) for t in ch])
        changes = _changes(ch)
        variable = len(changes) > max(2, 0.4 * (len(ch) - 1))
        items.append(Recurring(key, name, cad[0], cad[1], ch, changes, variable))
    items.sort(key=lambda r: -r.annual_extra)
    return Report(txns[0].day, txns[-1].day, len(txns), items)


def money(x: float) -> str:
    return f"${x:,.2f}"


def text_report(rep: Report, top: int = 8) -> str:
    L = [f"Bill Creep Check  {rep.start} to {rep.end}  ({rep.n_txns} debits scanned)", ""]
    L.append(f"Recurring charges found: {len(rep.items)} ({len(rep.scored)} fixed-price, "
             f"{len(rep.items) - len(rep.scored)} variable)")
    L.append(f"Same services, per month: {money(rep.monthly_then)} then, {money(rep.monthly_now)} now "
             f"(+{rep.pct_up}%)")
    L.append(f"Price raises detected: {rep.n_raises}")
    L.append(f"Creep cost: {money(rep.annual_extra)} a year more than the first price you paid")
    L += ["", "Biggest creepers (annualized):"]
    for r in rep.raised[:top]:
        steps = "  ".join(f"{c.day:%b %Y} {money(c.old)}->{money(c.new)}" for c in r.raises)
        tag = "  [promo ended]" if any(c.promo_end for c in r.raises) else ""
        L.append(f"  {r.name:<24} {r.cadence:<8} +{money(r.annual_extra):>9}/yr  {steps}{tag}")
    flat = [r.name for r in rep.scored if not r.changes]
    if flat:
        L += ["", "Held price: " + ", ".join(flat)]
    var = [r.name for r in rep.items if r.variable]
    if var:
        L.append("Variable (not scored): " + ", ".join(var))
    for r, d, left in rep.renewals():
        L.append(f"Renews soon: {r.name} on {d} ({left} days) at {money(r.current)}")
    return "\n".join(L)
