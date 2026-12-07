"""Station map and text rules. Edit this file to match your own line.

Everything here describes a synthetic plant ("Line A"). Station codes, part
words and defect words are examples, not any real plant's data.
"""

from dataclasses import dataclass

# Repeat-defect settings
REPEAT_MIN_COUNT = 3      # this many hits of the same station/part/defect ...
REPEAT_WINDOW_UNITS = 30  # ... inside this many consecutive units = repeat
ACTIVE_LAST_UNITS = 20    # a repeat seen in the last N units of the log is "active"

STATIONS = {
    "T1": "Trim 1 - IP and harness",
    "T2": "Trim 2 - Door line",
    "T3": "Trim 3 - Glass and seals",
    "C1": "Chassis 1 - Brake and fuel lines",
    "C2": "Chassis 2 - Suspension",
    "C3": "Chassis 3 - Wheels and tires",
    "F1": "Final 1 - Fluid fill",
    "F2": "Final 2 - Seats and console",
    "P1": "Paint - Topcoat",
    "B1": "Body - Closure fit",
}

# Shop-floor shorthand expanded before matching (word-boundary, lowercase).
ABBREVIATIONS = {
    "lh": "left", "rh": "right", "fr": "front", "rr": "rear",
    "conn": "connector", "connr": "connector", "n/s": "not seated",
    "w/s": "windshield", "trq": "torque", "lkg": "leak", "lkng": "leaking",
    "harn": "harness", "i/p": "instrument panel", "ip": "instrument panel",
    "wstrip": "weatherstrip", "lug": "wheel", "w/o": "without",
    "s/belt": "seat belt", "tq": "torque",
    "lf": "left front", "rf": "right front", "lr": "left rear",
}


@dataclass(frozen=True)
class Rule:
    station: str
    parts: tuple
    defects: tuple
    defect_led: bool = False  # True when the defect word alone names the station


RULES = (
    Rule("T1", ("harness", "connector", "instrument panel", "cluster", "radio",
                "airbag light", "dash"),
         ("not seated", "unseated", "loose", "missing", "no power", "inop",
          "pinched", "not latched")),
    Rule("T2", ("door trim", "door panel", "window regulator", "door harness",
                "mirror", "door handle", "window switch"),
         ("loose", "not seated", "inop", "missing", "rattle", "clip broken",
          "slow")),
    Rule("T3", ("windshield", "backlite", "glass", "door seal", "weatherstrip",
                "belt molding", "sunroof drain"),
         ("leak", "leaking", "not seated", "rolled", "gap", "missing", "water",
          "wet")),
    Rule("C1", ("brake line", "fuel line", "brake hose", "line clip",
                "fuel filler"),
         ("leak", "leaking", "not clipped", "loose", "missing", "wet",
          "rubbing")),
    Rule("C2", ("strut", "control arm", "stabilizer link", "sway bar",
                "subframe", "tie rod", "shock"),
         ("torque", "loose", "no torque mark", "missing bolt", "clunk",
          "noise")),
    Rule("C3", ("wheel nut", "wheel", "tire", "valve stem", "tpms"),
         ("torque", "loose", "low pressure", "missing", "damaged",
          "no torque mark", "tpms light")),
    Rule("F1", ("coolant", "brake fluid", "washer fluid", "fluid",
                "fill cap", "reservoir"),
         ("low", "leak", "overfill", "cap loose", "missing", "empty")),
    Rule("F2", ("seat", "console", "seat belt", "headrest", "cupholder",
                "armrest"),
         ("loose", "rattle", "missing", "torque", "not latched", "bolt")),
    Rule("P1", ("paint", "topcoat", "clearcoat", "roof", "finish"),
         ("run", "sag", "dirt nib", "nib", "orange peel", "crater",
          "thin film", "solvent pop"), defect_led=True),
    Rule("B1", ("hood", "liftgate", "decklid", "fender", "door"),
         ("gap", "flush", "misaligned", "hard to close", "sits high",
          "sits low", "margin")),
)
