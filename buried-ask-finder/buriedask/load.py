"""Read emails from a .mbox (Gmail Takeout), .eml, plain text, a folder of those, or stdin."""
from __future__ import annotations

import html
import mailbox
import re
import sys
from dataclasses import dataclass
from email import policy
from email.parser import BytesParser
from email.utils import parsedate_to_datetime
from pathlib import Path

TEXT_TYPES = {".txt", ".md"}
REPLY = re.compile(r"^\s*(On .{5,200}wrote:\s*$|-{2,}\s*(Original|Forwarded) message|_{10,}\s*$|From: .+@)", re.I | re.M)


@dataclass
class Email:
    subject: str
    body: str
    sent: str = ""  # ISO date and time, when the file has one
    sender: str = ""


def clean(body: str) -> str:
    """Keep only what the sender wrote: drop quoted replies and the signature block."""
    body = body.replace("\r\n", "\n").replace("\u00a0", " ")
    m = REPLY.search(body)
    if m:
        body = body[:m.start()]
    body = re.split(r"^-- ?$|^Sent from my ", body, maxsplit=1, flags=re.M)[0]
    return "\n".join(ln for ln in body.split("\n") if not ln.lstrip().startswith(">")).strip()


def _from_message(msg) -> Email:
    part = msg.get_body(preferencelist=("plain", "html"))
    text = ""
    if part is not None:
        try:
            text = part.get_content()
        except (LookupError, ValueError):
            text = (part.get_payload(decode=True) or b"").decode("utf-8", "replace")
        if part.get_content_type() == "text/html":
            text = re.sub(r"(?is)<(style|script).*?</\1>", "", text)
            text = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>", "\n", text)))
    try:
        sent = parsedate_to_datetime(str(msg["Date"])).strftime("%Y-%m-%dT%H:%M")
    except (TypeError, ValueError):
        sent = ""
    return Email(str(msg["Subject"] or "(no subject)").strip(), clean(text), sent, str(msg["From"] or ""))


def _parse(raw: bytes) -> Email:
    return _from_message(BytesParser(policy=policy.default).parsebytes(raw))


def _text(raw: str, name: str) -> Email:
    m = re.match(r"\s*Subject:\s*(.+)\n", raw, re.I)
    return Email(m.group(1).strip() if m else name, clean(raw[m.end():] if m else raw))


def load(source: str, sender: str = "") -> list[Email]:
    """Load every email at `source`. `sender` keeps only mail whose From contains that text."""
    if source == "-":
        return [_text(sys.stdin.read(), "stdin")]
    path = Path(source)
    if not path.exists():
        raise ValueError(f"no such file or folder: {source}")
    files = sorted(p for p in path.rglob("*") if p.is_file()) if path.is_dir() else [path]
    out: list[Email] = []
    for f in files:
        ext = f.suffix.lower()
        if ext == ".mbox":
            box = mailbox.mbox(f, create=False)
            out += [_parse(box.get_bytes(k)) for k in box.keys()]
            box.close()
        elif ext == ".eml":
            out.append(_parse(f.read_bytes()))
        elif ext in TEXT_TYPES or not path.is_dir():
            out.append(_text(f.read_text(encoding="utf-8", errors="replace"), f.stem))
    out = [e for e in out if e.body and (not sender or sender.lower() in e.sender.lower())]
    if not out:
        raise ValueError(f"no emails with text found in {source}")
    return out
