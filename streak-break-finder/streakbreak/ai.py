"""Optional AI mode: Claude reads your skip notes and sorts them into reasons.

Set ANTHROPIC_API_KEY and pass --ai. Every distinct note is sent once, in one
request, with the list of reasons. Claude may only pick from that list (plus
"Other"), so the counts stay comparable to offline mode. The streak and
comeback math stays in core.py; Claude only reads the notes.
"""
from __future__ import annotations

import json
import os
import urllib.request

from .core import NO_NOTE, REASONS, UNCLEAR

MODEL = "claude-sonnet-5-6"  # change here to use another Claude model
API_URL = "https://api.anthropic.com/v1/messages"

PROMPT = """Each line below is a short note someone wrote on a day they skipped a habit.
Sort each note into exactly one reason from this list: {reasons}.
Use "Other" if none fits, and "Unclear" if the note gives no reason at all.
Reply with JSON only: an object mapping each note, exactly as written, to its reason.

NOTES:
{notes}"""


def _call(prompt: str, key: str) -> str:
    body = json.dumps({"model": MODEL, "max_tokens": 2048,
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(API_URL, data=body, headers={
        "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.load(resp)
    return "".join(b.get("text", "") for b in data.get("content", []))


def make_classifier(notes: list[str], call=_call):
    """Return a classifier for core.analyze backed by one Claude request."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise SystemExit("AI mode needs the ANTHROPIC_API_KEY environment variable.")
    allowed = [r for r, _ in REASONS] + ["Other", UNCLEAR]
    distinct = sorted({n.strip() for n in notes if n.strip()})
    mapping: dict[str, str] = {}
    if distinct:
        raw = call(PROMPT.format(reasons=", ".join(allowed), notes="\n".join(distinct)[:20000]), key)
        try:
            got = json.loads(raw[raw.find("{"): raw.rfind("}") + 1])
        except ValueError:
            got = {}
        mapping = {k.strip(): v for k, v in got.items() if v in allowed}

    def classify(note: str) -> str:
        if not note.strip():
            return NO_NOTE
        return mapping.get(note.strip(), UNCLEAR)

    return classify
