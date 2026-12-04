"""Backward (as-late-as-possible) finite-capacity scheduling for one meal.

Each dish is placed backward from serving time, the way a planner back-schedules
a work order from its due date. Steps compete for four resources:
  oven    - limited racks, and everything inside must share one temperature
  burner  - limited stovetop burners
  hands   - limited cooks for active work (prep, mash, carve)
  passive - no limit (resting, cooling, chilling)
A passive step is glued to the step before it: a turkey starts resting the
moment it leaves the oven. Gaps are allowed only before an active step.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from .model import SLOT, Dish, PlanError, Step, fmt_clock


@dataclass
class Kitchen:
    racks: int = 2
    burners: int = 4
    cooks: int = 1
    temp_tolerance: int = 25  # oven items within this many degrees F can share


@dataclass
class Finding:
    level: str  # ISSUE, WARN, INFO
    dish: str
    message: str


@dataclass
class Plan:
    serve: int
    start: int
    dishes: list[Dish]
    findings: list[Finding] = field(default_factory=list)

    @property
    def steps(self) -> list[Step]:
        return sorted((s for d in self.dishes for s in d.steps),
                      key=lambda s: (s.start, s.dish, s.name))


class _Book:
    """Per-slot resource bookings."""

    def __init__(self, kitchen: Kitchen):
        self.k = kitchen
        self.oven: dict[int, list[Step]] = defaultdict(list)
        self.burner: dict[int, int] = defaultdict(int)
        self.hands: dict[int, int] = defaultdict(int)

    def fits(self, step: Step, start: int) -> bool:
        for t in range(start, start + step.minutes, SLOT):
            if step.resource == "oven":
                inside = self.oven[t]
                if sum(s.racks for s in inside) + step.racks > self.k.racks:
                    return False
                if any(abs(s.temp_f - step.temp_f) > self.k.temp_tolerance for s in inside):
                    return False
            elif step.resource == "burner" and self.burner[t] + 1 > self.k.burners:
                return False
            elif step.resource == "hands" and self.hands[t] + 1 > self.k.cooks:
                return False
        return True

    def book(self, step: Step, start: int) -> None:
        step.start = start
        for t in range(start, start + step.minutes, SLOT):
            if step.resource == "oven":
                self.oven[t].append(step)
            elif step.resource == "burner":
                self.burner[t] += 1
            elif step.resource == "hands":
                self.hands[t] += 1


def _blocks(dish: Dish) -> list[list[Step]]:
    """Group each active step with the passive steps that follow it."""
    blocks: list[list[Step]] = []
    for step in dish.steps:
        if step.resource == "passive" and blocks:
            blocks[-1].append(step)
        else:
            blocks.append([step])
    return blocks


def schedule(dishes: list[Dish], serve: int, start: int, kitchen: Kitchen | None = None) -> Plan:
    kitchen = kitchen or Kitchen()
    if start >= serve:
        raise PlanError("kitchen start time must be before serving time")
    for d in dishes:
        for s in d.steps:
            if s.resource == "oven" and s.racks > kitchen.racks:
                raise PlanError(f"{d.name}: {s.name} needs {s.racks} racks, oven has {kitchen.racks}")
    book = _Book(kitchen)
    floor = serve - 24 * 60  # never search more than a day back
    # Least flexible dishes claim the late slots first.
    order = sorted(dishes, key=lambda d: (d.hold_min, -d.total_minutes, d.name))
    for dish in order:
        latest_end = serve
        for block in reversed(_blocks(dish)):
            head, tail = block[0], block[1:]
            tail_min = sum(s.minutes for s in tail)
            t = latest_end - tail_min - head.minutes
            t -= t % SLOT
            while t >= floor and not book.fits(head, t):
                t -= SLOT
            if t < floor:
                raise PlanError(f"{dish.name}: no room for '{head.name}' within 24 hours")
            book.book(head, t)
            cursor = head.end
            for p in tail:
                book.book(p, cursor)
                cursor = p.end
            latest_end = t
    plan = Plan(serve, start, dishes)
    plan.findings = check(plan, kitchen, book)
    return plan


def check(plan: Plan, kitchen: Kitchen, book: _Book) -> list[Finding]:
    out: list[Finding] = []
    for dish in plan.dishes:
        first, last = dish.steps[0], dish.steps[-1]
        if first.start < plan.start:
            out.append(Finding("ISSUE", dish.name,
                               f"must start {fmt_clock(first.start)}, before the kitchen opens at "
                               f"{fmt_clock(plan.start)}. Make it ahead or move serving time."))
        wait = plan.serve - last.end
        if wait > dish.hold_min:
            out.append(Finding("WARN", dish.name,
                               f"done at {fmt_clock(last.end)} and waits {wait} min; "
                               f"it holds about {dish.hold_min}. Plan to rewarm or keep warm."))
    shared: set[tuple[str, str]] = set()
    for t in sorted(book.oven):
        inside = book.oven[t]
        if not inside:
            continue
        set_temp = _setpoint(inside)
        for s in inside:
            key = (s.dish, s.name)
            if s.temp_f != set_temp and key not in shared:
                shared.add(key)
                out.append(Finding("INFO", s.dish,
                                   f"'{s.name}' wants {s.temp_f}F but shares the oven at {set_temp}F "
                                   f"from {fmt_clock(t)}. Check doneness early or late."))
    rank = {"ISSUE": 0, "WARN": 1, "INFO": 2}
    out.sort(key=lambda f: (rank[f.level], f.dish))
    return out


def _setpoint(inside: list[Step]) -> int:
    """The temperature the oven runs at: the item using the most racks wins, then the hotter one."""
    top = max(inside, key=lambda s: (s.racks, s.minutes, s.temp_f))
    return top.temp_f


def oven_timeline(plan: Plan, preheat: int = 15) -> list[tuple[int, str]]:
    """Setpoint changes: [(minute, 'preheat 325F' | 'set 350F' | 'off')]."""
    slots: dict[int, list[Step]] = defaultdict(list)
    for s in plan.steps:
        if s.resource == "oven":
            for t in range(s.start, s.end, SLOT):
                slots[t].append(s)
    events: list[tuple[int, str]] = []
    if not slots:
        return events
    prev = None      # setpoint in the previous slot (None = empty oven)
    last_on = None   # last non-empty setpoint
    for t in range(min(slots), max(slots) + SLOT * 2, SLOT):
        cur = _setpoint(slots[t]) if slots.get(t) else None
        if cur != prev:
            if cur is None:
                events.append((t, "off"))
            elif last_on is None:
                events.append((t - preheat, f"preheat to {cur}F"))
            else:
                change_at = t
                if prev is None and events and events[-1][1] == "off" \
                        and t - events[-1][0] <= 2 * preheat:
                    change_at = events.pop()[0]  # short gap: keep the oven hot, change it early
                if cur != last_on:
                    if cur > last_on:
                        events.append((change_at, f"raise to {cur}F, allow heat-up"))
                    else:
                        events.append((t, f"lower to {cur}F"))
                elif prev is None and (not events or events[-1][1] == "off"):
                    events.append((t - preheat, f"preheat to {cur}F"))
            if cur is not None:
                last_on = cur
        prev = cur
    return events
