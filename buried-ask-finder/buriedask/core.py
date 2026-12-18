"""Find the first request in an email and count the words a reader gets through before it."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from statistics import median

from .load import Email

WPM = 238    # average adult silent reading speed, Brysbaert 2019 (190 studies)
LIMIT = 40   # an ask that starts after this many words is "buried": about 10 s of reading

DAY = r"(?:mon|tues|wednes|thurs|fri|satur|sun)day"
MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
VERBS = ("send|reply|review|sign|confirm|check|call|email|bring|pick|choose|tell|share|add|update|approve|"
         "forward|schedule|book|return|complete|fill|vote|read|look|give|join|respond|resend|pay")
OBJECT = r"(?:me|us|the|this|that|it|them|your|my|our|a|an|any|one|by|with|to|in|out|up|over|back)"

# Courtesy lines that look like requests or questions but ask for nothing.
NOT_ASK = re.compile(
    r"\b(let me know if you have any (?:other |further )?(?:questions|concerns)|don'?t hesitate|feel free|"
    r"please (?:find|see) (?:the )?(?:attached|attachment|below|enclosed)|please (?:accept|excuse|forgive|note|know|be aware)|"
    r"(?:how|hope) (?:are|is|was|were|have) (?:you|your|things|everyone)|how(?:'s| is) it going|"
    r"can you believe|did you (?:see|hear|know)|you(?:'ll| will) be pleased)\b", re.I)
HEDGED = re.compile(
    r"\b(?:i (?:was|am|'m)?\s*(?:just )?(?:wondering|hoping) (?:if|that|whether)? ?(?:you|someone|anyone)|"
    r"(?:it )?would be (?:great|good|nice|helpful|wonderful) if|i(?:'d| would) (?:really )?(?:appreciate|be grateful)|"
    r"(?:would|do) you mind|if you (?:get|have) a (?:chance|minute|moment))", re.I)
DIRECT = re.compile(
    r"\b(?:(?:can|could|would|will) (?:you|we|someone|anyone|one of you)\b|"
    r"please (?:also |just |do )?(?!let me know if)[a-z]+|"
    r"are you (?:able|free|available|ok|okay|willing|open)|"
    r"i(?:'ll| will)? need (?:you|your|a decision|an answer)|we need (?:you|your)\b|"
    r"let me know (?!if you have any)|get back to me\b)", re.I)
QUESTION = re.compile(r"\b(?:you|your|who|which|when|should (?:we|i)|is there|do we|does (?:that|this))\b", re.I)
IMPERATIVE = re.compile(rf"^(?:so |and |then |anyway,? )?(?:{VERBS}) {OBJECT}\b", re.I)
DEADLINE = re.compile(
    rf"\b(?:(?:by|before|until|no later than|due|deadline is|this)\s+(?:the\s+)?(?:(?:end of|close of)\s+(?:the\s+)?)?"
    rf"(?:{DAY}|{MONTH}\s*\d{{0,2}}|\d{{1,2}}(?:st|nd|rd|th)|noon|tomorrow|tonight|week(?:end)?|\d{{1,2}}(?::\d\d)?\s*[ap]m)"
    rf"|today|tomorrow|tonight|eod|cob|asap)\b", re.I)
GREETING = re.compile(r"^(?:hi|hey|hello|dear|good (?:morning|afternoon|evening))\b[^.?!\n]{0,40}[,:!]?\s*$", re.I)
LEAD_IN = re.compile(r"^(?:so|and|also|anyway|with that in mind|that said|because of (?:this|that)|for that reason),?\s+", re.I)


@dataclass
class Sentence:
    text: str
    start: int   # words before this sentence, counting the greeting
    words: int
    para: int


@dataclass
class Result:
    subject: str
    sent: str
    total: int                      # words in the email
    sentences: list[Sentence]
    asks: list[Sentence] = field(default_factory=list)
    hedged: bool = False
    deadline: bool = False

    @property
    def ask(self) -> Sentence | None:
        return self.asks[0] if self.asks else None

    @property
    def depth(self) -> int | None:
        """Words a reader gets through before the first ask starts."""
        return self.ask.start if self.ask else None

    @property
    def seconds(self) -> float:
        return round((self.depth or 0) / WPM * 60, 1)


def split_sentences(body: str) -> list[Sentence]:
    out, n = [], 0
    for p, para in enumerate(re.split(r"\n\s*\n", body)):
        # A short line is its own unit (greeting, sign-off, bullet); long lines are just wrapped text.
        lines = para.split("\n")
        joined = "\n".join(lines) if max(map(len, lines)) < 60 else " ".join(lines)
        for chunk in joined.split("\n"):
            for s in re.split(r"(?<!\bMr\.)(?<!\bMs\.)(?<!\bDr\.)(?<!\bMrs\.)(?<!\be\.g\.)(?<!\bi\.e\.)(?<=[.?!])[\"')]*\s+(?=[\"'(A-Z0-9])", chunk):
                s = s.strip()
                if s:
                    k = len(s.split())
                    out.append(Sentence(s, n, k, p))
                    n += k
    return out


def is_ask(s: str) -> bool:
    if NOT_ASK.search(s):
        return False
    body = re.sub(r"^[-*\u2022\d.)\s]+", "", s)
    if HEDGED.search(body) or DIRECT.search(body) or IMPERATIVE.search(body):
        return not GREETING.match(body)
    return body.rstrip("\"')").endswith("?") and bool(QUESTION.search(body))


def analyze(e: Email) -> Result:
    sents = split_sentences(e.body)
    r = Result(e.subject, e.sent, sum(s.words for s in sents), sents, [s for s in sents if is_ask(s.text)])
    if r.ask:
        i = sents.index(r.ask)
        r.hedged = bool(HEDGED.search(r.ask.text))
        # A date counts when it sits in the ask itself or in the sentence right after it.
        r.deadline = any(DEADLINE.search(s.text) for s in sents[i:i + 2])
    return r


def ask_first(r: Result) -> str:
    """The same email with its first ask moved to the top. Moves words, never invents them."""
    if not r.ask:
        return ""
    ask = LEAD_IN.sub("", r.ask.text)
    ask = ask[0].upper() + ask[1:]
    paras: dict[int, list[str]] = {}
    greeting = ""
    for s in r.sentences:
        if s is r.ask:
            continue
        if s.start == 0 and GREETING.match(s.text):
            greeting = s.text
            continue
        paras.setdefault(s.para, []).append(s.text)
    last = r.sentences[-1].para
    rest = [("\n" if p == last and len(v) > 1 and all(len(x) < 40 for x in v) else " ").join(v) for p, v in paras.items()]
    return "\n\n".join(x for x in [greeting, ask, *rest] if x)


@dataclass
class Report:
    results: list[Result]
    limit: int = LIMIT

    def __post_init__(self):
        self.asking = [r for r in self.results if r.ask]
        self.silent = [r for r in self.results if not r.ask]
        self.buried = [r for r in self.asking if r.depth > self.limit]
        self.ranked = sorted(self.asking, key=lambda r: -r.depth)
        self.median = int(median([r.depth for r in self.asking])) if self.asking else 0
        self.median_s = round(self.median / WPM * 60)
        self.buried_pct = round(100 * len(self.buried) / len(self.asking)) if self.asking else 0
        self.undated = [r for r in self.asking if not r.deadline]
        self.stacked = [r for r in self.asking if len(r.asks) > 1]
        self.hedged = [r for r in self.asking if r.hedged]


def analyze_all(emails: list[Email], limit: int = LIMIT) -> Report:
    return Report([analyze(e) for e in emails], limit)
