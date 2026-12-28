"""Optional Claude step (`--ai`).

Sends the text of up to MAX_CAS corrective actions (ID, station, defect,
root cause, action, and the computed before/after counts) to the Claude API.
Claude re-reads actions the rules marked "Unclear" and writes one review
question per CA for the next quality meeting. The hold/came-back math stays
in Python. The key comes from ANTHROPIC_API_KEY and is never stored.
"""
from __future__ import annotations

import json
import os
import urllib.request

from .core import CA, LEVELS

MODEL = "claude-sonnet-5-6"  # change the model here
API_URL = "https://api.anthropic.com/v1/messages"
MAX_CAS = 12

PROMPT = """You review corrective actions from an automotive assembly plant.
Fix strength levels, strongest first: {levels}.
"Retrain only" means the only change was training, reminders or a work instruction edit.
For each corrective action below:
- level: the strongest level the action text actually describes (one of the levels above)
- question: one short question (under 25 words) for the next quality review that points toward a
  stronger fix. Ask; do not instruct. Never suggest bypassing or changing a safety device.
Reply with JSON only: [{{"ca_id": "...", "level": "...", "question": "..."}}]

{items}"""


def pick(cas: list[CA]) -> list[CA]:
    """Unclear actions first, then fixes that came back, weakest first."""
    order = {lv: i for i, lv in enumerate(LEVELS)}
    pool = [c for c in cas if c.level == "Unclear" or c.status == "CAME BACK"]
    pool.sort(key=lambda c: (c.level != "Unclear", -order[c.level], c.ca_id))
    return pool[:MAX_CAS]


def _call(prompt: str, key: str) -> str:
    body = json.dumps({"model": MODEL, "max_tokens": 1500,
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(API_URL, data=body, headers={
        "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    return "".join(b.get("text", "") for b in data.get("content", []))


def parse(reply: str, ids: set[str]) -> dict[str, dict]:
    """Keep only well-formed entries for CAs we sent."""
    start, end = reply.find("["), reply.rfind("]")
    if start < 0 or end < start:
        raise ValueError("Claude reply had no JSON list")
    out = {}
    for item in json.loads(reply[start:end + 1]):
        if not isinstance(item, dict) or item.get("ca_id") not in ids:
            continue
        level = item.get("level") if item.get("level") in LEVELS else None
        q = str(item.get("question", "")).strip()[:240]
        out[item["ca_id"]] = {"level": level, "question": q}
    return out


def review(cas: list[CA], call=None) -> dict[str, dict]:
    """Return {ca_id: {"level", "question"}}. `call` is injectable for tests."""
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    if call is None:
        if not key:
            raise RuntimeError("--ai needs ANTHROPIC_API_KEY set in the environment")
        call = lambda p: _call(p, key)  # noqa: E731
    chosen = pick(cas)
    if not chosen:
        return {}
    items = "\n".join(
        f"- {c.ca_id} | {c.station} | {c.defect} | root cause: {c.root_cause} | action: {c.action} | "
        f"rules level: {c.level} | defects 90 d before: {c.before_count}, after: {c.back_count}" for c in chosen)
    return parse(call(PROMPT.format(levels=", ".join(LEVELS), items=items)), {c.ca_id for c in chosen})
