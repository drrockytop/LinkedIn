"""Deterministic itinerary checks. No network, no AI."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from .model import Booking, city_label, split_place

ISSUE, CHECK, INFO = "ISSUE", "CHECK", "INFO"
SEVERITY_ORDER = {ISSUE: 0, CHECK: 1, INFO: 2}


@dataclass
class Settings:
    min_connection_min: int = 60  # same airport or station
    min_airport_change_min: int = 180  # different airport/station, same city
    early_arrival_hours: int = 3  # arrival this long before hotel check-in -> INFO


@dataclass
class Finding:
    severity: str
    when: datetime
    title: str
    detail: str = ""
    lines: list[int] = field(default_factory=list)


@dataclass
class Night:
    day: date
    where: str  # city name, "in transit" or "?"
    covered_by: list[Booking]


def _fmt_day(d: date | datetime) -> str:
    return d.strftime("%a %d %b")


def _fmt_dur(delta: timedelta) -> str:
    minutes = int(delta.total_seconds() // 60)
    sign = "-" if minutes < 0 else ""
    minutes = abs(minutes)
    return f"{sign}{minutes // 60}h{minutes % 60:02d}"


class Trip:
    def __init__(self, bookings: list[Booking], settings: Settings | None = None):
        self.bookings = bookings
        self.settings = settings or Settings()
        self.transport = [b for b in bookings if b.is_transport]
        self.hotels = [b for b in bookings if b.kind == "hotel"]
        self.cars = [b for b in bookings if b.kind == "car"]
        self.activities = [b for b in bookings if b.kind == "activity"]

    # -- where is the traveler? ------------------------------------------------
    def location_at(self, moment: datetime) -> str:
        """City the traveler is in at `moment`, or 'in transit'."""
        if not self.transport:
            return ""
        where = split_place(self.transport[0].origin)[0]
        for leg in self.transport:
            if leg.start_utc <= moment < leg.end_utc:
                return "in transit"
            if leg.end_utc <= moment:
                where = split_place(leg.destination)[0]
        return where

    def _tz_for_day(self, day: date):
        tz = (self.transport or self.bookings)[0].start.tzinfo
        for leg in self.transport:
            if leg.end.date() <= day:
                tz = leg.end.tzinfo
        return tz

    def window(self) -> tuple[date, date]:
        source = self.transport or self.bookings
        return min(b.start.date() for b in source), max(b.end.date() for b in source)

    def nights(self) -> list[Night]:
        first, last = self.window()
        out: list[Night] = []
        day = first
        while day < last:
            covered = [h for h in self.hotels if h.start.date() <= day < h.end.date()]
            covered += [t for t in self.transport if t.start.date() <= day < t.end.date()]
            late = datetime.combine(day, time(23, 30), tzinfo=self._tz_for_day(day))
            out.append(Night(day, self.location_at(late), covered))
            day += timedelta(days=1)
        return out

    # -- checks ----------------------------------------------------------------
    def check_nights(self) -> list[Finding]:
        found = []
        for night in self.nights():
            late = datetime.combine(night.day, time(23, 30), tzinfo=self._tz_for_day(night.day))
            hotels = [b for b in night.covered_by if b.kind == "hotel"]
            if not night.covered_by:
                where = night.where or "?"
                detail = f"You will be in {where.title()} with no booking."
                later = [h for h in self.hotels if h.city == where and h.start.date() > night.day]
                if later:
                    h = min(later, key=lambda b: b.start)
                    detail += f" {h.label()} check-in is {_fmt_day(h.start)}: check the date."
                found.append(Finding(ISSUE, late, f"No place to sleep {_fmt_day(night.day)}", detail))
            elif len(hotels) > 1:
                names = ", ".join(h.label() for h in hotels)
                found.append(Finding(ISSUE, late, f"Two stays booked {_fmt_day(night.day)}",
                                     f"Paying twice? {names}", [h.line for h in hotels]))
        return found

    def check_hotels(self) -> list[Finding]:
        found = []
        for h in self.hotels:
            first_night = datetime.combine(h.start.date(), time(23, 30), tzinfo=h.start.tzinfo)
            where = self.location_at(first_night)
            if where not in (h.city, "in transit", ""):
                found.append(Finding(
                    ISSUE, h.start, f"No-show risk: {h.label()}",
                    f"Check-in {_fmt_day(h.start)} but you are in {where.title()} that night. "
                    "Many hotels cancel the rest of the stay after a no-show.", [h.line]))
            arrivals = [t for t in self.transport
                        if split_place(t.destination)[0] == h.city and t.end.date() == h.start.date()]
            for leg in arrivals:
                wait = h.start - leg.end
                if wait >= timedelta(hours=self.settings.early_arrival_hours):
                    found.append(Finding(
                        INFO, leg.end, f"Early arrival in {city_label(h.origin)}",
                        f"Land {leg.end:%H:%M}, check-in {h.start:%H:%M} ({_fmt_dur(wait)} wait). "
                        "Ask for bag drop or early check-in.", [leg.line, h.line]))
        return found

    def check_connections(self) -> list[Finding]:
        found = []
        s = self.settings
        for prev, nxt in zip(self.transport, self.transport[1:]):
            gap = nxt.start_utc - prev.end_utc
            if gap > timedelta(hours=24):
                continue
            a_city, a_code = split_place(prev.destination)
            b_city, b_code = split_place(nxt.origin)
            lines = [prev.line, nxt.line]
            if gap < timedelta(0):
                found.append(Finding(ISSUE, nxt.start, f"Overlap: {prev.label()} / {nxt.label()}",
                                     f"Next leg leaves {_fmt_dur(-gap)} before the last one arrives.", lines))
            elif a_city != b_city:
                found.append(Finding(CHECK, prev.end, f"No booked travel {a_city.title()} -> {b_city.title()}",
                                     f"Arrive {a_city.title()}, next leg leaves from {b_city.title()}.", lines))
            elif a_code and b_code and a_code != b_code:
                if gap < timedelta(minutes=s.min_airport_change_min):
                    found.append(Finding(
                        ISSUE, prev.end, f"Airport change {a_code}->{b_code} in {_fmt_dur(gap)}",
                        f"Bags, transfer, security again. Allow at least {_fmt_dur(timedelta(minutes=s.min_airport_change_min))}.",
                        lines))
            elif gap < timedelta(minutes=s.min_connection_min):
                found.append(Finding(ISSUE, prev.end, f"Tight connection at {a_code or a_city.title()}",
                                     f"Only {_fmt_dur(gap)} between legs.", lines))
        return found

    def check_cars(self) -> list[Finding]:
        found = []
        for car in self.cars:
            ret_city = split_place(car.destination or car.origin)[0]
            leaving = [t for t in self.transport
                       if split_place(t.origin)[0] == ret_city and car.start_utc < t.start_utc < car.end_utc]
            for leg in leaving:
                found.append(Finding(
                    ISSUE, car.end, f"Car due back after you leave {ret_city.title()}",
                    f"Return {_fmt_day(car.end)} {car.end:%H:%M}, but {leg.label()} departs "
                    f"{_fmt_day(leg.start)} {leg.start:%H:%M}.", [car.line, leg.line]))
            where = self.location_at(car.start_utc)
            if where not in (split_place(car.origin)[0], ""):
                found.append(Finding(ISSUE, car.start, f"Car pickup in {city_label(car.origin)}",
                                     f"At pickup time you are {('in ' + where.title()) if where != 'in transit' else 'in transit'}.",
                                     [car.line]))
        return found

    def check_activities(self) -> list[Finding]:
        found = []
        for act in self.activities:
            where = self.location_at(act.start_utc)
            if where in ("", act.city):
                continue
            place = "in transit" if where == "in transit" else f"in {where.title()}"
            found.append(Finding(ISSUE, act.start, f"Wrong city: {act.label()}",
                                 f"Booked in {city_label(act.origin)} {_fmt_day(act.start)} {act.start:%H:%M}, "
                                 f"but you will be {place}.", [act.line]))
        return found

    def run(self) -> list[Finding]:
        findings = (self.check_nights() + self.check_hotels() + self.check_connections()
                    + self.check_cars() + self.check_activities())
        findings.sort(key=lambda f: (SEVERITY_ORDER[f.severity], f.when.timestamp()))
        return findings
