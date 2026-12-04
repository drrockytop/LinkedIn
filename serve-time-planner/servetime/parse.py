"""Offline, rule-based conversion of plain recipe text into plan rows.

Expected shape (loose): a dish title line, then its steps as numbered or
bulleted lines. Optional "hold 20 min" anywhere in the title says how long the
finished dish can wait. Lines with no time in them are skipped and reported.
"""
from __future__ import annotations

import re

OVEN_WORDS = ("bake", "roast", "broil", "in the oven")
BURNER_WORDS = ("simmer", "boil", "saute", "sauté", "fry", "sear", "stovetop", "stove",
                "reduce", "whisk over", "heat over", "saucepan", "skillet")
PASSIVE_WORDS = ("rest", "cool", "chill", "marinate", "refrigerate", "set aside",
                 "let stand", "stand", "proof", "rise", "soak", "brine")

STEP_RE = re.compile(r"^\s*(?:\d+[.)]|[-*•])\s+(.*\S)")
TITLE_RE = re.compile(r"^\s*#*\s*(.*?)\s*:?\s*$")
HOLD_RE = re.compile(r"\(?\s*holds?\s+(\d+)\s*(?:min|minutes)\s*\)?", re.I)
TEMP_RE = re.compile(r"(\d{3})\s*(?:°\s*F?|degrees(?:\s*F)?|F\b)", re.I)
RACK_RE = re.compile(r"\b(both|two|2|three|3)\s+racks?\b", re.I)
HOUR_RE = re.compile(r"(\d+(?:\.\d+)?|½|1½|2½)\s*(?:-|to)?\s*(\d+(?:\.\d+)?)?\s*(?:hours?|hrs?)\b", re.I)
MIN_RE = re.compile(r"(\d+)\s*(?:-|to)?\s*(\d+)?\s*(?:minutes?|mins?)\b", re.I)

_FRAC = {"½": 0.5, "1½": 1.5, "2½": 2.5}
_RACKS = {"both": 2, "two": 2, "2": 2, "three": 3, "3": 3}


def _num(text: str) -> float:
    return _FRAC.get(text, None) or float(text)


def minutes_in(text: str) -> int | None:
    """Total minutes mentioned in a step; ranges use the upper value."""
    total = 0.0
    found = False
    for m in HOUR_RE.finditer(text):
        total += _num(m.group(2) or m.group(1)) * 60
        found = True
    for m in MIN_RE.finditer(text):
        total += int(m.group(2) or m.group(1))
        found = True
    return round(total) if found else None


def classify(text: str) -> str:
    low = text.lower()
    if any(w in low for w in OVEN_WORDS):
        return "oven"
    if any(w in low for w in BURNER_WORDS):
        return "burner"
    if any(re.search(rf"\b{re.escape(w)}", low) for w in PASSIVE_WORDS):
        return "passive"
    return "hands"


def short_name(text: str, limit: int = 36) -> str:
    first = re.split(r"[,.;]| for | at | until | then ", text, maxsplit=1)[0]
    first = HOUR_RE.sub("", MIN_RE.sub("", first))
    first = re.sub(r"\b(about|to)\s*$", "", first.strip()).strip()
    first = re.sub(r"\s+", " ", first) or "Step"
    first = first[:1].upper() + first[1:]
    if len(first) > limit:
        first = first[:limit].rsplit(" ", 1)[0]
    return first


def parse_recipes(text: str) -> tuple[list[dict], list[str]]:
    rows: list[dict] = []
    skipped: list[str] = []
    dish = None
    hold = None
    oven_temp = None
    for raw in text.splitlines():
        if not raw.strip():
            continue
        step = STEP_RE.match(raw)
        if not step:
            title = TITLE_RE.match(raw).group(1)
            h = HOLD_RE.search(title)
            hold = int(h.group(1)) if h else None
            dish = HOLD_RE.sub("", title).strip(" -:()") or "Dish"
            oven_temp = None
            continue
        body = step.group(1)
        if dish is None:
            dish = "Dish"
        t = TEMP_RE.search(body)
        if t:
            oven_temp = int(t.group(1))
        if "preheat" in body.lower() and minutes_in(body) is None:
            continue  # the scheduler handles preheating
        mins = minutes_in(body)
        if mins is None:
            skipped.append(f"{dish}: {body}")
            continue
        resource = classify(body)
        if resource == "oven" and oven_temp is None:
            skipped.append(f"{dish}: {body} (oven step with no temperature)")
            continue
        r = RACK_RE.search(body)
        rows.append({
            "dish": dish, "step": short_name(body), "minutes": mins, "resource": resource,
            "temp_f": oven_temp if resource == "oven" else None,
            "racks": _RACKS[r.group(1).lower()] if r and resource == "oven" else 1,
            "hold_min": hold,
        })
    return rows, skipped
