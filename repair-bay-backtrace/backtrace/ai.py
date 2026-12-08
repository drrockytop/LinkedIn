"""Optional AI mode: ask Claude to place the notes the rules could not.

Only the review-queue notes are sent. Claude must answer with a station code
from the station map or UNKNOWN; anything else is discarded. Standard library
only (urllib), so there is nothing extra to install.
"""

import json
import os
import urllib.error
import urllib.request

from . import core
from . import rules as R

MODEL = "claude-sonnet-5-5"
API_URL = "https://api.anthropic.com/v1/messages"
MAX_NOTES = 60


class AIError(RuntimeError):
    pass


def build_prompt(queue):
    stations = "\n".join("%s: %s" % kv for kv in R.STATIONS.items())
    notes = "\n".join("%d|%s|%s" % (i, r.found_at, r.note) for i, r in enumerate(queue))
    return (
        "You help a vehicle assembly plant's quality team trace end-of-line "
        "repair notes back to the station most likely responsible.\n\n"
        "Stations:\n" + stations + "\n\n"
        "Notes (index|where found|note text):\n" + notes + "\n\n"
        "For each note return the most likely station code, or UNKNOWN when the "
        "note does not support a confident call (handling damage, vague noises, "
        "supplier part defects). Return only a JSON array of objects with keys "
        "index, station, part, defect, reason. Keep part and defect to two or "
        "three words and reason under 15 words."
    )


def parse_reply(text, queue):
    """Validate Claude's JSON and apply it. Returns number of notes placed."""
    start, end = text.find("["), text.rfind("]")
    if start < 0 or end < 0:
        raise AIError("reply did not contain a JSON array")
    try:
        items = json.loads(text[start:end + 1])
    except json.JSONDecodeError as e:
        raise AIError("reply JSON did not parse: %s" % e)
    placed = 0
    for it in items:
        if not isinstance(it, dict):
            continue
        idx, code = it.get("index"), str(it.get("station", "")).upper()
        if not isinstance(idx, int) or not 0 <= idx < len(queue):
            continue
        if code not in R.STATIONS:
            continue
        queue[idx].match = core.Match(
            code, str(it.get("part", ""))[:40].lower(), str(it.get("defect", ""))[:40].lower(),
            "ai", str(it.get("reason", ""))[:120])
        placed += 1
    return placed


def resolve(rows, api_key=None):
    """Send the review queue to Claude. Mutates rows; returns count placed."""
    key = api_key or os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise AIError("set ANTHROPIC_API_KEY to use --ai")
    queue = core.review_queue(rows)[:MAX_NOTES]
    if not queue:
        return 0
    body = json.dumps({
        "model": MODEL,
        "max_tokens": 4000,
        "messages": [{"role": "user", "content": build_prompt(queue)}],
    }).encode()
    req = urllib.request.Request(API_URL, data=body, headers={
        "x-api-key": key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as e:
        raise AIError("Claude API returned HTTP %d" % e.code)
    except urllib.error.URLError as e:
        raise AIError("could not reach the Claude API: %s" % e.reason)
    text = "".join(b.get("text", "") for b in data.get("content", []))
    return parse_reply(text, queue)
