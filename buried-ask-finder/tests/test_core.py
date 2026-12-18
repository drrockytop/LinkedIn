import json
import re

import pytest

from buriedask.ai import payload
from buriedask.cli import SAMPLE, main
from buriedask.core import analyze, analyze_all, ask_first, is_ask
from buriedask.dashboard import build_data, render_html
from buriedask.load import Email, clean, load


@pytest.fixture(scope="module")
def rep():
    return analyze_all(load(str(SAMPLE)))


@pytest.mark.parametrize("s", [
    "Could you resend the invoice by Thursday?", "Please sign the form.", "Send me the file when you can.",
    "Who can drive the other three?", "I was wondering if you could host in March.", "Let me know which date works.",
    "It would be great if you could update the page.", "Are you able to come by before Saturday?", "Is there still a spot open?"])
def test_real_asks(s):
    assert is_ask(s)


@pytest.mark.parametrize("s", [
    "Let me know if you have any questions.", "Please find attached the minutes.", "How are you?", "I hope you are well.",
    "Feel free to ignore this.", "Book club was great last night.", "The meeting is on January 11.", "Can you believe that ending?",
    "They send me an invoice every month.", "Please note the new address."])
def test_courtesy_is_not_an_ask(s):
    assert not is_ask(s)


def test_depth_counts_every_word_before_the_ask():
    r = analyze(Email("x", "Hi Ana,\n\nOne two three four. Could you call me by Friday?\n\nSam"))
    assert r.depth == 6 and r.deadline and r.total == 13


def test_event_date_is_not_a_reply_by_date():
    assert not analyze(Email("x", "Can we book the room on January 14 from 6 to 8 pm?")).deadline
    assert analyze(Email("x", "Would you write one? The deadline is January 8.")).deadline


def test_wrapped_lines_and_titles_do_not_split_sentences():
    r = analyze(Email("x", "Hi,\n\nI met Dr. Lee at the long meeting that ran until after the lunch break and then\nwent home. Please call her."))
    assert [s.text for s in r.sentences][1].endswith("went home.") and r.ask.text == "Please call her."


def test_quotes_and_signature_removed():
    body = "Please send it.\n\n-- \nSam\n555 0100"
    assert clean(body) == "Please send it."
    assert clean("Thanks.\n\nOn Mon, Nov 9, 2026 Ana wrote:\n> Could you call?") == "Thanks."


def test_ask_first_moves_words_and_adds_none(rep):
    for r in rep.asking:
        moved = ask_first(r)
        before = sorted(w.lower().strip(",") for s in r.sentences for w in s.text.split())
        after = sorted(w.lower().strip(",") for w in moved.split())
        assert before == after
        assert analyze(Email("m", moved)).depth <= 4


def test_sample_numbers(rep):
    assert len(rep.results) == 24 and len(rep.asking) == 22
    assert [r.subject for r in rep.silent] == ["Photos from the hike", "Minutes from the board meeting"]
    assert rep.ranked[0].subject == "Street parking on our block" and rep.ranked[0].depth == 166
    assert (rep.median, rep.median_s, len(rep.buried), rep.buried_pct) == (92, 23, 18, 82)


def test_dashboard_is_self_contained_and_uses_real_numbers(tmp_path, rep):
    out = tmp_path / "d.html"
    assert main(["sample", "--html", str(out)]) == 0
    page = out.read_text(encoding="utf-8")
    assert not re.search(r"""(src|href)\s*=\s*["']?\s*(https?:)?//""", page)
    assert "<link" not in page and "@import" not in page and "url(" not in page
    data = json.loads(re.search(r"const D=(\{.*?\}),NS=", page, re.S).group(1))
    assert data == json.loads(json.dumps(build_data(rep, "sample", True)))
    assert data["kpi"]["median"] == rep.median and data["ranked"][0]["d"] == rep.ranked[0].depth
    assert "window.__render" in page and "Synthetic sample data." in page


def test_dashboard_escapes_email_text():
    page = render_html(analyze_all([Email("</script><b>", "Please call </script><img src=x> now.")]), "x")
    assert page.count("</script>") == 1 and "<img" not in page


def test_inputs(tmp_path, capsys):
    (tmp_path / "a.txt").write_text("Subject: Keys\nHi Bo,\n\nCould you drop off the keys?\n")
    (tmp_path / "b.eml").write_bytes(b"From: me@x.org\nSubject: H\nContent-Type: text/html\n\n<p>Hi,</p><p>Please call.</p>")
    (tmp_path / "skip.png").write_bytes(b"\x89PNG")
    got = load(str(tmp_path))
    assert [e.subject for e in got] == ["Keys", "H"] and analyze(got[1]).ask.text == "Please call."
    assert [e.subject for e in load(str(tmp_path), "me@x.org")] == ["H"]
    assert main([str(tmp_path / "a.txt")]) == 0 and "up front" in capsys.readouterr().out
    assert main([str(tmp_path / "missing.txt")]) == 2


def test_ai_needs_a_key_and_sends_only_the_chosen_emails(rep, monkeypatch, capsys):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert main(["sample", "--ai"]) == 1
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err
    assert len(payload(rep.ranked[:3])) == 3
