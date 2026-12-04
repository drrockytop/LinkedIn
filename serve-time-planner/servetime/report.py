"""Text and JSON rendering of a plan."""
from __future__ import annotations

import json
import textwrap

from .model import fmt_clock
from .scheduler import Kitchen, Plan, oven_timeline


def _where(step) -> str:
    if step.resource == "oven":
        racks = f" x{step.racks}" if step.racks > 1 else ""
        return f"oven {step.temp_f}F{racks}"
    return {"burner": "burner", "hands": "hands", "passive": "-"}[step.resource]


def render_text(plan: Plan, kitchen: Kitchen, width: int = 72) -> str:
    lines = [
        f"SERVE TIME PLAN  serve {fmt_clock(plan.serve)}  kitchen opens {fmt_clock(plan.start)}",
        f"{kitchen.racks} oven racks, {kitchen.burners} burners, {kitchen.cooks} cook(s)",
        "",
        f"{'TIME':<13} {'WHERE':<12} DISH: STEP",
    ]
    for s in plan.steps:
        span = f"{fmt_clock(s.start)}-{fmt_clock(s.end)}"
        lines.append(f"{span:<13} {_where(s):<12} {s.dish}: {s.name}")
    events = oven_timeline(plan)
    if events:
        lines += ["", "OVEN"]
        lines += [f"{fmt_clock(t):<13} {what}" for t, what in events]
    lines += ["", "FINDINGS"]
    if not plan.findings:
        lines.append("none: every dish fits its hold window")
    for f in plan.findings:
        text = f"{f.level:<5} {f.dish}: {f.message}"
        lines += textwrap.wrap(text, width=width, subsequent_indent="      ")
    counts = {lvl: sum(f.level == lvl for f in plan.findings) for lvl in ("ISSUE", "WARN", "INFO")}
    lines += ["", f"{counts['ISSUE']} issue(s), {counts['WARN']} warning(s), {counts['INFO']} note(s)"]
    return "\n".join(lines)


def render_json(plan: Plan) -> str:
    return json.dumps({
        "serve": fmt_clock(plan.serve),
        "kitchen_opens": fmt_clock(plan.start),
        "steps": [{"start": fmt_clock(s.start), "end": fmt_clock(s.end), "dish": s.dish,
                   "step": s.name, "resource": s.resource, "temp_f": s.temp_f,
                   "racks": s.racks} for s in plan.steps],
        "oven": [{"time": fmt_clock(t), "action": a} for t, a in oven_timeline(plan)],
        "findings": [{"level": f.level, "dish": f.dish, "message": f.message}
                     for f in plan.findings],
    }, indent=2)
