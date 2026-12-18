"""Plain-text output: one summary for a batch, one marked-up view for a single email."""
from __future__ import annotations

import textwrap

from .core import Report, Result, ask_first


def clip(s: str, n: int) -> str:
    return s if len(s) <= n else s[:n - 3].rstrip(" ,.;") + "..."


def batch_text(rep: Report, top: int = 8) -> str:
    n = len(rep.asking)
    out = [f"Buried Ask Finder  {len(rep.results)} emails read", ""]
    if not n:
        return "\n".join(out + ["No ask found in any of them."])
    out += [f"Words before the ask, typical email: {rep.median}  (about {rep.median_s} s of reading)",
            f"Ask starts after word {rep.limit}: {len(rep.buried)} of {n} ({rep.buried_pct}%)",
            f"No reply-by date: {len(rep.undated)} of {n}",
            f"More than one ask: {len(rep.stacked)}    Hedged ask: {len(rep.hedged)}    No ask found: {len(rep.silent)}",
            "", "Deepest asks:", "  words  email                              the ask"]
    out += [f"  {r.depth:5}  {clip(r.subject, 33):33}  {clip(r.ask.text, 62)}" for r in rep.ranked[:top]]
    if rep.silent:
        out += ["", "No ask found: " + ", ".join(clip(r.subject, 40) for r in rep.silent[:top])]
    w = rep.ranked[0]
    out += ["", f'Ask-first draft of "{w.subject}" (words moved, none added):', "", textwrap.indent(wrap(ask_first(w)), "  | ")]
    return "\n".join(out)


def single_text(r: Result, limit: int) -> str:
    if not r.ask:
        return f"{r.total} words and no ask found.\nIf you want something from the reader, say it in the first line."
    verdict = "BURIED" if r.depth > limit else "up front"
    out = [f"The ask starts after {r.depth} words, about {r.seconds:.0f} s of reading: {verdict}.", f"  > {r.ask.text}"]
    if not r.deadline:
        out.append("No reply-by date. The reader cannot tell if it is due today or next month.")
    if len(r.asks) > 1:
        out.append(f"{len(r.asks)} asks in one email. The others: " + " / ".join(clip(a.text, 70) for a in r.asks[1:]))
    if r.depth > limit:
        out += ["", "Ask-first draft (words moved, none added):", "", textwrap.indent(wrap(ask_first(r)), "  | ")]
    return "\n".join(out)


def wrap(text: str) -> str:
    return "\n".join("\n".join(textwrap.wrap(line, 88)) for line in text.split("\n"))
