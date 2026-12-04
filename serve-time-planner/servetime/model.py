"""Data model and CSV loading for a meal plan."""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from pathlib import Path

RESOURCES = ("oven", "burner", "hands", "passive")
FIELDS = ["dish", "step", "minutes", "resource", "temp_f", "racks", "hold_min"]
SLOT = 5  # scheduling grid, minutes


class PlanError(ValueError):
    """Raised for bad input data."""


@dataclass
class Step:
    dish: str
    name: str
    minutes: int
    resource: str
    temp_f: int | None = None
    racks: int = 1
    start: int | None = None  # minutes after midnight, set by the scheduler

    @property
    def end(self) -> int | None:
        return None if self.start is None else self.start + self.minutes


@dataclass
class Dish:
    name: str
    hold_min: int
    steps: list[Step] = field(default_factory=list)

    @property
    def total_minutes(self) -> int:
        return sum(s.minutes for s in self.steps)


def parse_clock(text: str) -> int:
    """'17:00' -> 1020 minutes after midnight."""
    try:
        hh, mm = text.strip().split(":")
        h, m = int(hh), int(mm)
    except ValueError as exc:
        raise PlanError(f"time must be HH:MM, got {text!r}") from exc
    if not (0 <= h < 24 and 0 <= m < 60):
        raise PlanError(f"time out of range: {text!r}")
    return h * 60 + m


def fmt_clock(minutes: int) -> str:
    day, rem = divmod(minutes, 1440)
    prefix = "" if day == 0 else ("(-1d) " if day < 0 else "(+1d) ")
    return f"{prefix}{rem // 60:02d}:{rem % 60:02d}"


def _int(value: str, what: str, row: int, default: int | None = None) -> int | None:
    value = (value or "").strip()
    if value == "":
        return default
    try:
        return int(float(value))
    except ValueError as exc:
        raise PlanError(f"row {row}: {what} must be a number, got {value!r}") from exc


def load_rows(rows: list[dict]) -> list[Dish]:
    """Build dishes from CSV-style dicts. Steps of a dish run in row order."""
    dishes: dict[str, Dish] = {}
    for i, row in enumerate(rows, start=2):
        dish_name = (row.get("dish") or "").strip()
        step_name = (row.get("step") or "").strip()
        if not dish_name or not step_name:
            raise PlanError(f"row {i}: dish and step are required")
        resource = (row.get("resource") or "").strip().lower()
        if resource not in RESOURCES:
            raise PlanError(f"row {i}: resource must be one of {', '.join(RESOURCES)}, got {resource!r}")
        minutes = _int(row.get("minutes", ""), "minutes", i)
        if minutes is None or minutes <= 0:
            raise PlanError(f"row {i}: minutes must be positive")
        minutes = -(-minutes // SLOT) * SLOT  # round up to the 5-minute grid
        temp = _int(row.get("temp_f", ""), "temp_f", i)
        if resource == "oven" and temp is None:
            raise PlanError(f"row {i}: oven steps need temp_f")
        if temp is not None and not (150 <= temp <= 550):
            raise PlanError(f"row {i}: temp_f {temp} looks wrong (use Fahrenheit)")
        racks = _int(row.get("racks", ""), "racks", i, default=1)
        if racks < 1:
            raise PlanError(f"row {i}: racks must be at least 1")
        hold = _int(row.get("hold_min", ""), "hold_min", i)
        dish = dishes.get(dish_name)
        if dish is None:
            dish = dishes[dish_name] = Dish(dish_name, hold if hold is not None else 15)
        elif hold is not None:
            dish.hold_min = hold
        dish.steps.append(Step(dish_name, step_name, minutes, resource,
                               temp if resource == "oven" else None, racks))
    if not dishes:
        raise PlanError("no steps found")
    return list(dishes.values())


def load_csv(path: str | Path) -> list[Dish]:
    text = Path(path).read_text(encoding="utf-8")
    return load_text(text)


def load_text(text: str) -> list[Dish]:
    reader = csv.DictReader(io.StringIO(text))
    missing = {"dish", "step", "minutes", "resource"} - set(reader.fieldnames or [])
    if missing:
        raise PlanError(f"CSV is missing columns: {', '.join(sorted(missing))}")
    return load_rows(list(reader))


def to_csv(rows: list[dict]) -> str:
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=FIELDS, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in FIELDS})
    return out.getvalue()
