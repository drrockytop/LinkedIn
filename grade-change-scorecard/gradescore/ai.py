"""Optional AI mode: Claude writes a short brief for the production meeting.

Only the computed scorecard (pairs, minutes, tons, limiting variable) is sent,
never the raw scanner log. Standard library only (urllib).
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from .core import Scorecard, first_look

MODEL = "claude-sonnet-5-5"
API_URL = "https://api.anthropic.com/v1/messages"


class AIError(RuntimeError):
    pass


def summary(sc: Scorecard) -> dict:
    return {
        "machine": sc.machine, "days": round(sc.days, 1), "changes": len(sc.changes),
        "change_offspec_tons": round(sc.change_tons, 1), "avoidable_tons": round(sc.avoidable_tons, 1),
        "pairs": [{"pair": p.pair, "runs": [{"start": c.start.strftime("%a %H:%M"), "crew": c.crew,
                                             "minutes": round(c.minutes), "limiting": c.limiting,
                                             "overshoot": c.overshoot, "settled": c.settled} for c in p.runs],
                   "avoidable_tons": round(p.avoidable_tons, 1), "rule_first_look": first_look(p)}
                  for p in sc.pairs],
    }


def build_prompt(sc: Scorecard) -> str:
    return (
        "You help a paper mill's production team review grade changes on one paper machine. "
        "Below is a computed scorecard: for each from > to grade pair, every run's minutes to on-spec "
        "(basis weight and moisture both in tolerance for 10 minutes), which variable settled last, "
        "and whether basis weight overshot. 'Avoidable tons' is off-spec paper beyond the pair's own "
        "best run in this log.\n\n" + json.dumps(summary(sc), indent=1) + "\n\n"
        "Write a brief for the morning production meeting: at most 6 short bullet lines. Name the pairs "
        "worth discussing, what differs between their best and slowest runs, and one question to ask the "
        "crews for each. Use only the numbers given. Do not blame crews. Do not recommend control "
        "settings; this is advisory and every change goes through the mill's own review."
    )


def brief(sc: Scorecard, api_key: str | None = None) -> str:
    key = api_key or os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise AIError("set ANTHROPIC_API_KEY to use --ai")
    body = json.dumps({"model": MODEL, "max_tokens": 900,
                       "messages": [{"role": "user", "content": build_prompt(sc)}]}).encode()
    req = urllib.request.Request(API_URL, data=body, headers={
        "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as e:
        raise AIError(f"Claude API returned HTTP {e.code}")
    except urllib.error.URLError as e:
        raise AIError(f"could not reach the Claude API: {e.reason}")
    text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text").strip()
    if not text:
        raise AIError("Claude returned an empty reply")
    return text
