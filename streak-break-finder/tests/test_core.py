import json
import re
from datetime import date, timedelta

from streakbreak.ai import make_classifier
from streakbreak.cli import SAMPLE, main
from streakbreak.core import NO_NOTE, UNCLEAR, Day, analyze, classify, load_log, parse_date, parse_done
from streakbreak.dashboard import build_data, render_html


def mklog(pattern: str, habit="Walk", notes=None):
    """'1' = done, '0' = missed; one character per day from Jan 1, 2027."""
    notes = notes or {}
    d0 = date(2027, 1, 1)
    return {habit: [Day(d0 + timedelta(i), c == "1", notes.get(i, "")) for i, c in enumerate(pattern)]}


def test_parse_helpers():
    assert parse_date("2026-11-02") == date(2026, 11, 2) == parse_date("11/02/2026")
    assert parse_date("soon") is None
    assert parse_done("x") is True and parse_done("0") is False and parse_done("maybe") is None


def test_classify_offline_rules():
    assert classify("flight delayed") == "Travel"
    assert classify("work ran late, got home at 8") == "Work ran late"
    assert classify("pouring rain") == "Weather"
    assert classify("") == NO_NOTE
    assert classify("meh") == UNCLEAR


def test_back_after_counts_comebacks():
    # runs: 1 (back), 2 (back), 3 (back), 1 at the end (unknown)
    r = analyze(mklog("1101100110001110"))
    assert [x.length for x in r.runs] == [1, 2, 3, 1]
    assert r.back_after(1) == (1, 3)   # the trailing single miss has no next day yet
    assert r.back_after(2) == (1, 2)
    assert r.back_after(3) == (1, 1)
    assert len(r.long_runs) == 1 and r.long_days == 3


def test_streaks_and_weekday():
    r = analyze(mklog("11101111100111"))
    h = r.habits[0]
    assert (h.longest, h.current, h.misses) == (5, 3, 3)
    assert r.checkins == 14 and r.done == 11
    # Jan 1, 2027 is a Friday; misses fall on Mon Jan 4, Sun Jan 10, Mon Jan 11
    assert r.weekday_miss[0] == 100.0 and r.weekday_miss[6] == 50.0 and r.worst_weekday == 0


def test_long_break_reason_is_first_note():
    r = analyze(mklog("10001", notes={1: "hotel, no time", 2: "tired"}))
    assert r.long_starters == [("Travel", 1)]


def test_gaps_in_csv_count_as_misses(tmp_path):
    p = tmp_path / "log.csv"
    p.write_text("date,habit,done,note\n2027-01-01,Read,1,\n2027-01-04,Read,yes,\n2027-01-02,Read,banana,\n")
    log, skipped = load_log(p)
    assert [d.done for d in log["Read"]] == [True, False, False, True]
    assert len(skipped) == 1


def test_sample_headline_numbers():
    log, _ = load_log(SAMPLE)
    r = analyze(log)
    assert r.checkins == 224 and r.done == 149
    assert r.back_after(1) == (29, 40) and r.back_after(2) == (3, 11)
    assert r.back_rate(2) < r.back_rate(1)


def test_ai_classifier_uses_only_allowed_reasons(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    fake = lambda prompt, key: json.dumps({"inlaws in town": "Social plans", "meh": "Nonsense"})  # noqa: E731
    c = make_classifier(["inlaws in town", "meh", ""], call=fake)
    assert c("inlaws in town") == "Social plans"
    assert c("meh") == UNCLEAR and c("") == NO_NOTE


def test_dashboard_is_self_contained_with_real_numbers(tmp_path):
    out = tmp_path / "d.html"
    assert main(["sample", "--html", str(out)]) == 0
    page = out.read_text()
    assert not re.search(r"""(src|href)\s*=\s*["']?\s*(https?:)?//""", page, re.I)
    assert "@import" not in page and "url(http" not in page
    log, _ = load_log(SAMPLE)
    data = build_data(analyze(log), "sample")
    assert data["back"][1] == {"k": 2, "b": 3, "n": 11, "pct": 27}
    assert '"pct":27' in page and '"checkins":224' in page and "window.__render" in page
    assert "Synthetic sample data" in render_html(analyze(log), "sample")
