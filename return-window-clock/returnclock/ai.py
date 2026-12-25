"""Optional AI mode: Claude reads emails the offline rules cannot parse.

Set ANTHROPIC_API_KEY and pass --ai. Each email the regular expressions miss
(or every email, with --ai-all) is sent to Claude, which returns the store,
order number, dates and items as JSON and picks each item's category from the
categories your policies.csv uses. The deadline math stays in core.py, so the
AI only reads text; it never decides a deadline.
"""
from __future__ import annotations

import json
import os
import urllib.request

from .core import Item, Order, parse_date, parse_email

MODEL = "claude-sonnet-5-6"  # change here to use another Claude model
API_URL = "https://api.anthropic.com/v1/messages"

PROMPT = """You read one email. If it is an order confirmation, reply with JSON:
{{"kind":"order","store":"...","number":"...","ordered":"YYYY-MM-DD",
 "items":[{{"name":"...","price":0.00,"category":"...","seller":"","final_sale":false}}]}}
price is the line total. category must be one of: {cats}. seller is the
marketplace seller only when the email names one different from the store.
If it is a delivery notice, reply {{"kind":"delivery","number":"...","date":"YYYY-MM-DD"}}.
Otherwise reply {{"kind":"none"}}. Reply with JSON only.

EMAIL:
{email}"""


def _call(prompt: str, key: str) -> str:
    body = json.dumps({"model": MODEL, "max_tokens": 1024,
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(API_URL, data=body, headers={
        "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.load(resp)
    return "".join(b.get("text", "") for b in data.get("content", []))


def make_parser(categories: list[str], everything: bool = False, call=_call):
    """Return a parser for core.load_orders that falls back to Claude."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise SystemExit("AI mode needs the ANTHROPIC_API_KEY environment variable.")
    cats = ", ".join(sorted(set(categories) | {"other"}))

    def parse(text: str, source: str = ""):
        if not everything:
            got = parse_email(text, source)
            if got:
                return got
        raw = call(PROMPT.format(cats=cats, email=text[:8000]), key)
        try:
            d = json.loads(raw[raw.find("{"): raw.rfind("}") + 1])
        except ValueError:
            return None
        if d.get("kind") == "delivery" and d.get("number"):
            return {"kind": "delivery", "store": "", "number": d["number"].upper(), "date": parse_date(d.get("date", ""))}
        if d.get("kind") == "order" and d.get("items") and parse_date(d.get("ordered", "")):
            items = [Item(i["name"], round(float(i["price"]), 2), (i.get("category") or "other").lower(),
                          i.get("seller") or "", bool(i.get("final_sale"))) for i in d["items"]]
            return {"kind": "order", "order": Order(d.get("store", ""), (d.get("number") or source).upper(),
                                                    parse_date(d["ordered"]), items, source=source)}
        return None

    return parse
