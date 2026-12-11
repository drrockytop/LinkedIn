"""Optional AI mode: Claude turns the computed creep list into a short action plan.

Only merchant names, cadences and price histories are sent (no account
numbers, balances or unrelated transactions). Needs ANTHROPIC_API_KEY.
"""
from __future__ import annotations

import json
import os
import urllib.request

from .core import Report

MODEL = "claude-sonnet-5-5"  # change here to use a different Claude model
API_URL = "https://api.anthropic.com/v1/messages"

PROMPT = """You help someone review recurring charges that went up. Below is JSON computed
from their own bank export by a deterministic tool. Do not invent prices or dates;
use only what is given. Merchant names may be bank-statement abbreviations.

Write plain text, under 220 words:
1. For each of the top 5 items, one line: a readable merchant name, what kind of
   service it probably is, and the one question worth asking the provider
   (for example: is there a loyalty rate, a cheaper tier, or a bundle I no longer use).
2. A 4-line phone script for the single biggest item, quoting its real price history.
No financial or investment advice; this is about bills only.

DATA:
"""


def payload(rep: Report, top: int = 8) -> dict:
    return {
        "period": [str(rep.start), str(rep.end)],
        "annual_extra": rep.annual_extra,
        "items": [{"name": r.name, "cadence": r.cadence, "first": r.first, "current": r.current,
                   "annual_extra": r.annual_extra,
                   "changes": [[str(c.day), c.old, c.new] for c in r.changes]} for r in rep.raised[:top]],
    }


def explain(rep: Report, timeout: int = 60) -> str:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("Set ANTHROPIC_API_KEY to use --ai (the offline report needs no key).")
    body = json.dumps({"model": MODEL, "max_tokens": 700,
                       "messages": [{"role": "user", "content": PROMPT + json.dumps(payload(rep))}]}).encode()
    req = urllib.request.Request(API_URL, data=body, headers={
        "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.load(resp)
    return "".join(b.get("text", "") for b in data.get("content", [])).strip()
