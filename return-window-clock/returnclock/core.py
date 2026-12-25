"""Core logic: read order emails, apply return policies, rank the deadlines.

Offline mode is plain rules: regular expressions pull the store, order number,
dates, items and prices out of order and delivery emails, a keyword table
guesses each item's category, and a policy CSV says how many days each store
gives, whether the clock starts at order or delivery, and which purchases get
the store's holiday extension.
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

SOON_DAYS = 7  # "closing soon" means the deadline is within this many days (inclusive)

CATEGORY_WORDS = {
    "electronics": ["headphone", "earbud", "tablet", "laptop", "smartwatch", "watch", "camera",
                    "phone", "speaker", "console", "drone", "monitor", "e-reader"],
    "accessories": ["case", "charger", "charging", "cable", "dock", "adapter", "stand"],
    "apparel": ["shirt", "overshirt", "vest", "fleece", "jacket", "sweater", "boots", "hat", "gloves", "scarf"],
    "home": ["dutch oven", "knife", "skillet", "air fryer", "blender", "towel", "throw", "mug"],
    "books": ["book", "hardcover", "paperback", "box set", "novel"],
    "toys": ["building set", "puzzle", "plush", "board game", "toy"],
}

MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


def parse_date(text: str) -> date | None:
    """Accepts 'December 14, 2026', 'Dec 14 2026', '2026-12-14' and '12/14/2026'."""
    text = text.strip()
    m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if m:
        return date(int(m[1]), int(m[2]), int(m[3]))
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", text)
    if m:
        return date(int(m[3]), int(m[1]), int(m[2]))
    m = re.search(r"([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})", text)
    if m and m[1].lower() in MONTHS:
        return date(int(m[3]), MONTHS[m[1].lower()], int(m[2]))
    return None


def guess_category(name: str) -> str:
    low = name.lower()
    # accessories first so "phone case" is not read as a phone
    for cat in ["accessories"] + [c for c in CATEGORY_WORDS if c != "accessories"]:
        if any(w in low for w in CATEGORY_WORDS[cat]):
            return cat
    return "other"


@dataclass
class Item:
    name: str
    price: float
    category: str
    seller: str = ""
    final_sale: bool = False


@dataclass
class Order:
    store: str
    number: str
    ordered: date
    items: list[Item]
    delivered: date | None = None
    source: str = ""


@dataclass
class Rule:
    store: str
    category: str
    days: int
    starts: str  # "order" or "delivery"
    holiday_from: date | None = None
    holiday_to: date | None = None
    holiday_until: date | None = None
    note: str = ""


@dataclass
class Line:
    """One item with its computed return deadline."""
    item: Item
    order: Order
    rule: Rule | None
    deadline: date | None
    days_left: int | None
    status: str  # closed | soon | open | final | unknown
    reasons: list[str] = field(default_factory=list)
    excluded_from_holiday: bool = False

    @property
    def store(self) -> str:
        return self.item.seller or self.order.store


# ---------------------------------------------------------------- parsing
ORDER_NO = re.compile(r"order\s*(?:number|no\.?|#)?\s*[:#]?\s*([A-Z]{1,4}-?\d{3,})", re.I)
ITEM_A = re.compile(r"^\s*(\d+)\s*x\s+(.+?)\s{2,}\$?([\d,]+\.\d{2})(.*)$", re.I)
ITEM_B = re.compile(r"^\s*item:\s*(.+?)\s*\|\s*qty:\s*(\d+)\s*\|\s*price:\s*\$?([\d,]+\.\d{2})(.*)$", re.I)
SOLD_BY = re.compile(r"sold by:?\s*([^|\]\n]+)", re.I)


def parse_email(text: str, source: str = "") -> dict | None:
    """Return {'kind': 'order'|'delivery', ...} or None if the text is neither."""
    store_m = re.search(r"^From:\s*\"?([^<\"\n]+?)\"?\s*<", text, re.M)
    store = store_m[1].strip() if store_m else ""
    num_m = ORDER_NO.search(text)
    number = num_m[1].upper() if num_m else ""
    deliv = re.search(r"(?:was\s+)?delivered(?:\s+on)?:?\s+(?:[A-Za-z]+,\s+)?([A-Za-z]{3,9}\.?\s+\d{1,2},?\s+\d{4}|\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4})", text, re.I)
    items: list[Item] = []
    for line in text.splitlines():
        m = ITEM_A.match(line)
        if m:
            qty, name, price, tail = int(m[1]), m[2], m[3], m[4]
        else:
            m = ITEM_B.match(line)
            if not m:
                continue
            name, qty, price, tail = m[1], int(m[2]), m[3], m[4]
        seller = SOLD_BY.search(tail)
        items.append(Item(name=name.strip(), price=round(float(price.replace(",", "")) * qty, 2),
                          category=guess_category(name), seller=seller[1].strip() if seller else "",
                          final_sale="final sale" in tail.lower()))
    od = re.search(r"order(?:ed)?\s*(?:date|on|placed)\s*:?\s*(.+)", text, re.I)
    ordered = parse_date(od[1]) if od else None
    if items and ordered:
        return {"kind": "order", "order": Order(store, number, ordered, items, source=source)}
    if deliv and number:
        return {"kind": "delivery", "store": store, "number": number, "date": parse_date(deliv[1])}
    return None


def load_orders(folder: Path, parser=parse_email) -> tuple[list[Order], list[str]]:
    """Read every .txt/.eml in folder. Delivery emails are matched to orders by number."""
    orders: dict[str, Order] = {}
    deliveries: dict[str, date] = {}
    skipped: list[str] = []
    for p in sorted(Path(folder).glob("*")):
        if p.suffix.lower() not in (".txt", ".eml"):
            continue
        got = parser(p.read_text(encoding="utf-8", errors="replace"), p.name)
        if not got:
            skipped.append(p.name)
        elif got["kind"] == "order":
            o = got["order"]
            orders[o.number or p.name] = o
        elif got.get("date"):
            deliveries[got["number"]] = got["date"]
    for num, d in deliveries.items():
        if num in orders:
            orders[num].delivered = d
    return sorted(orders.values(), key=lambda o: o.ordered), skipped


def load_policies(path: Path) -> list[Rule]:
    rules = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rules.append(Rule(store=r["store"].strip(), category=(r.get("category") or "*").strip().lower(),
                              days=int(r["days"]), starts=(r.get("starts") or "order").strip().lower(),
                              holiday_from=parse_date(r.get("holiday_from") or ""),
                              holiday_to=parse_date(r.get("holiday_to") or ""),
                              holiday_until=parse_date(r.get("holiday_until") or ""),
                              note=(r.get("note") or "").strip()))
    return rules


# ---------------------------------------------------------------- deadlines
def find_rule(rules: list[Rule], store: str, category: str) -> tuple[Rule | None, Rule | None]:
    """Return (matched rule, the store's default '*' rule)."""
    mine = [r for r in rules if r.store.lower() == store.lower()]
    default = next((r for r in mine if r.category == "*"), None)
    exact = next((r for r in mine if r.category == category.lower()), None)
    return exact or default, default


def deadline_for(item: Item, order: Order, rules: list[Rule], today: date) -> Line:
    store = item.seller if item.seller and find_rule(rules, item.seller, item.category)[0] else order.store
    if item.seller and store != item.seller:
        item = Item(item.name, item.price, item.category, "", item.final_sale)
    if item.final_sale:
        return Line(item, order, None, None, None, "final", ["marked final sale in the order email"])
    rule, default = find_rule(rules, store, item.category)
    if rule is None:
        return Line(item, order, None, None, None, "unknown", [f"no policy for {store}; add a row to policies.csv"])
    reasons = []
    start = order.ordered
    if rule.starts == "delivery":
        if order.delivered:
            start = order.delivered
            reasons.append(f"clock starts at delivery ({order.delivered:%b %d})")
        else:
            reasons.append("clock starts at delivery, but no delivery email was found; counted from order date")
    deadline = start + timedelta(days=rule.days)
    reasons.insert(0, f"{rule.days} days" + (f" ({rule.category})" if rule.category != "*" else ""))
    if rule.holiday_until and rule.holiday_from and rule.holiday_to:
        if rule.holiday_from <= order.ordered <= rule.holiday_to and rule.holiday_until > deadline:
            deadline = rule.holiday_until
            reasons.append(f"holiday extension to {rule.holiday_until:%b %d}")
    excluded = bool(default and default is not rule and default.holiday_until and not rule.holiday_until
                    and default.holiday_from <= order.ordered <= default.holiday_to)
    if excluded:
        reasons.append(f"not covered by the store's holiday window (to {default.holiday_until:%b %d})")
    elif item.seller and item.seller.lower() != order.store.lower() and not rule.holiday_until:
        _, host = find_rule(rules, order.store, item.category)
        if host and host.holiday_until and host.holiday_from <= order.ordered <= host.holiday_to:
            excluded = True
            reasons.append(f"sold by {item.seller}, so {order.store}'s holiday window (to "
                           f"{host.holiday_until:%b %d}) does not apply")
    if rule.note:
        reasons.append(rule.note)
    left = (deadline - today).days
    status = "closed" if left < 0 else "soon" if left <= SOON_DAYS else "open"
    return Line(item, order, rule, deadline, left, status, reasons, excluded)


@dataclass
class Report:
    today: date
    lines: list[Line]
    orders: list[Order]
    skipped: list[str]

    def by(self, status: str) -> list[Line]:
        return [ln for ln in self.lines if ln.status == status]

    @staticmethod
    def value(lines: list[Line]) -> float:
        return round(sum(ln.item.price for ln in lines), 2)

    @property
    def returnable(self) -> list[Line]:
        return sorted(self.by("soon") + self.by("open"), key=lambda ln: (ln.deadline, -ln.item.price))

    @property
    def soon_share(self) -> float:
        total = self.value(self.returnable)
        return round(100 * self.value(self.by("soon")) / total, 1) if total else 0.0

    @property
    def soon_excluded(self) -> list[Line]:
        """Closing soon even though the store runs a holiday window that did not cover them."""
        return [ln for ln in self.by("soon") if ln.excluded_from_holiday]

    @property
    def soon_by(self) -> date | None:
        s = self.by("soon")
        return max(ln.deadline for ln in s) if s else None


def analyze(orders: list[Order], rules: list[Rule], today: date, skipped: list[str] | None = None) -> Report:
    lines = [deadline_for(it, o, rules, today) for o in orders for it in o.items]
    return Report(today, lines, orders, skipped or [])


def money(x: float) -> str:
    return f"${x:,.0f}" if float(x).is_integer() else f"${x:,.2f}"


def format_report(r: Report) -> str:
    out = [f"Return Window Clock  (as of {r.today:%a %b %d, %Y})",
           f"{len(r.lines)} items in {len(r.orders)} orders. Still returnable: {money(r.value(r.returnable))}."]
    soon = r.by("soon")
    if soon:
        out.append(f"CLOSING IN {SOON_DAYS} DAYS: {len(soon)} items, {money(r.value(soon))}, last one {r.soon_by:%a %b %d}. "
                   f"That is {r.soon_share:.0f}% of the money you can still get back.")
    out.append("")
    out.append(f"{'deadline':<12}{'left':>6}  {'value':>9}  item  [store]")
    for ln in r.returnable:
        flag = "!" if ln.status == "soon" else " "
        out.append(f"{flag}{ln.deadline:%a %b %d}  {ln.days_left:>4}d  {money(ln.item.price):>9}  {ln.item.name}  [{ln.store}]")
        if ln.status == "soon":
            out.append(f"{'':31}why: {'; '.join(ln.reasons)}")
    for title, st in (("Already closed", "closed"), ("Final sale (not returnable)", "final"), ("No policy found", "unknown")):
        rows = r.by(st)
        if rows:
            out.append("")
            out.append(f"{title}: {len(rows)} item{'s' if len(rows) != 1 else ''}, {money(r.value(rows))}")
            for ln in rows:
                when = f"closed {ln.deadline:%b %d}" if ln.deadline else ln.reasons[0]
                out.append(f"  {ln.item.name} [{ln.store}] {money(ln.item.price)}  ({when})")
    if r.soon_excluded:
        out.append("")
        out.append(f"Watch out: {len(r.soon_excluded)} of the items closing soon come from stores whose holiday "
                   "window does not cover them.")
    if r.skipped:
        out.append(f"Skipped (not an order or delivery email): {', '.join(r.skipped)}")
    return "\n".join(out)


def today_default() -> date:
    return datetime.now().date()
