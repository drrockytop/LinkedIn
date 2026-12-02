"""Itinerary rows: loading, validation and small helpers."""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

TRANSPORT = {"flight", "train", "bus", "ferry", "drive"}
KINDS = TRANSPORT | {"hotel", "car", "activity"}
COLUMNS = ["kind", "start", "start_tz", "end", "end_tz", "origin", "destination", "ref", "notes"]
DT_FORMAT = "%Y-%m-%d %H:%M"


class ItineraryError(ValueError):
    """Raised when a row cannot be understood."""


def split_place(place: str) -> tuple[str, str]:
    """'London/LHR' -> ('london', 'LHR'); 'Porto' -> ('porto', '')."""
    place = (place or "").strip()
    if "/" in place:
        city, code = place.split("/", 1)
        return city.strip().lower(), code.strip().upper()
    return place.lower(), ""


def city_label(place: str) -> str:
    return (place or "").split("/", 1)[0].strip()


@dataclass
class Booking:
    line: int
    kind: str
    start: datetime  # timezone-aware, local to start_tz
    end: datetime  # timezone-aware, local to end_tz
    origin: str
    destination: str
    ref: str = ""
    notes: str = ""

    @property
    def is_transport(self) -> bool:
        return self.kind in TRANSPORT

    @property
    def start_utc(self) -> datetime:
        return self.start.astimezone(timezone.utc)

    @property
    def end_utc(self) -> datetime:
        return self.end.astimezone(timezone.utc)

    @property
    def city(self) -> str:
        """Main city for single-place bookings (hotel, activity, car pickup)."""
        return split_place(self.origin or self.destination)[0]

    def label(self) -> str:
        if self.is_transport:
            o, d = split_place(self.origin), split_place(self.destination)
            return f"{self.kind} {o[1] or city_label(self.origin)}->{d[1] or city_label(self.destination)}"
        return self.ref or f"{self.kind} in {city_label(self.origin)}"


def _zone(name: str, line: int) -> ZoneInfo:
    try:
        return ZoneInfo(name.strip())
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ItineraryError(f"line {line}: unknown time zone {name!r}") from exc


def _when(text: str, tz: ZoneInfo, line: int, field: str) -> datetime:
    try:
        return datetime.strptime(text.strip(), DT_FORMAT).replace(tzinfo=tz)
    except ValueError as exc:
        raise ItineraryError(f"line {line}: {field} {text!r} is not YYYY-MM-DD HH:MM") from exc


def parse_rows(text: str) -> list[Booking]:
    """Parse itinerary CSV text into bookings sorted by start time (UTC)."""
    reader = csv.DictReader(io.StringIO(text))
    missing = [c for c in ("kind", "start", "start_tz", "end") if c not in (reader.fieldnames or [])]
    if missing:
        raise ItineraryError(f"missing columns: {', '.join(missing)}")
    bookings: list[Booking] = []
    for i, row in enumerate(reader, start=2):
        row = {k: (v or "").strip() for k, v in row.items() if k}
        if not any(row.values()) or row.get("kind", "").startswith("#"):
            continue
        kind = row["kind"].lower()
        if kind not in KINDS:
            raise ItineraryError(f"line {i}: unknown kind {kind!r} (use one of {', '.join(sorted(KINDS))})")
        start_tz = _zone(row["start_tz"], i)
        end_tz = _zone(row.get("end_tz") or row["start_tz"], i)
        start = _when(row["start"], start_tz, i, "start")
        end = _when(row["end"], end_tz, i, "end")
        if end < start:
            raise ItineraryError(f"line {i}: end is before start")
        origin = row.get("origin", "")
        destination = row.get("destination", "") or (origin if kind not in TRANSPORT else "")
        if kind in TRANSPORT and not (origin and destination):
            raise ItineraryError(f"line {i}: {kind} needs origin and destination")
        bookings.append(Booking(i, kind, start, end, origin, destination, row.get("ref", ""), row.get("notes", "")))
    if not bookings:
        raise ItineraryError("no bookings found")
    bookings.sort(key=lambda b: (b.start_utc, b.line))
    return bookings


def load(path: str) -> list[Booking]:
    with open(path, encoding="utf-8") as fh:
        return parse_rows(fh.read())
