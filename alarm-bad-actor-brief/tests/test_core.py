import json
from datetime import datetime, timedelta

import pytest

from alarmbrief.cli import main
from alarmbrief.core import JournalError, analyze, first_look, parse, TagStats

T0 = datetime(2027, 3, 1, 8, 0, 0)
HEADER = "timestamp,tag,state,priority,description"


def journal(*events):
    """events: (seconds_from_T0, tag, state, priority)."""
    lines = [HEADER] + [f"{T0 + timedelta(seconds=s):%Y-%m-%d %H:%M:%S},{tag},{st},{pri},{tag} desc"
                        for s, tag, st, pri in events]
    return parse(lines)


def test_parse_skips_comments_and_ack_and_sorts():
    ev = parse(["# synthetic", HEADER,
                "2027-03-01 08:00:05,B,ALM,low,x",
                "2027-03-01 08:00:01,A,ALM,High,y",
                "2027-03-01 08:00:09,A,ACK,High,y"])
    assert [e.tag for e in ev] == ["A", "B"]
    assert ev[1].priority == "Low"


@pytest.mark.parametrize("lines,msg", [
    (["time,tag", "x,y"], "columns"),
    ([HEADER, "2027/03/01 08:00,A,ALM,Low,x"], "bad timestamp"),
    ([HEADER, "2027-03-01 08:00:00,A,RTN,Low,x"], "no ALM"),
])
def test_parse_errors(lines, msg):
    with pytest.raises(JournalError, match=msg):
        parse(lines)


def test_bad_actor_shares_and_cumulative():
    ev = journal(*[(i * 900, "A", "ALM", "Low") for i in range(6)],
                 *[(i * 900 + 5, "B", "ALM", "Low") for i in range(3)],
                 (9000, "C", "ALM", "High"))
    b = analyze(ev, top_n=2)
    assert [s.tag for s in b.bad_actors] == ["A", "B"]
    assert b.bad_actors[0].share == pytest.approx(60.0)
    assert b.top_share == pytest.approx(90.0)
    assert b.priority_mix["High"] == pytest.approx(10.0)


def test_flood_episodes_merge_consecutive_windows():
    burst = [(i * 50, f"T{i}", "ALM", "Low") for i in range(24)]  # 24 alarms over 20 minutes
    b = analyze(journal(*burst, (7200, "Z", "ALM", "Low")))
    assert len(b.floods) == 1
    start, end, n, _ = b.floods[0]
    assert (end - start) == timedelta(minutes=20) and n == 24


def test_chattering_counts_bursts_not_alarms():
    ev = journal((0, "L", "ALM", "Low"), (10, "L", "ALM", "Low"), (20, "L", "ALM", "Low"),
                 (30, "L", "ALM", "Low"), (600, "L", "ALM", "Low"), (1200, "L", "ALM", "Low"))
    b = analyze(ev)
    assert b.chattering == [("L", 1)]


def test_standing_and_short_lived():
    ev = journal((0, "S", "ALM", "Medium"),
                 *[x for i in range(5) for x in ((i * 600 + 60, "F", "ALM", "High"), (i * 600 + 63, "F", "RTN", "High"))],
                 (90000, "Q", "ALM", "Low"))
    b = analyze(ev)
    assert b.standing[0][0] == "S" and b.standing[0][3] >= timedelta(hours=24)
    f = next(s for s in b.bad_actors if s.tag == "F")
    assert f.median_on == timedelta(seconds=3)
    assert "short-lived: review on-delay" in f.notes


def test_consequential_pair():
    events = []
    for i in range(6):
        events += [(i * 1000, "A", "ALM", "Low"), (i * 1000 + 4, "B", "ALM", "Low")]
    events.append((7000, "B", "ALM", "Low"))
    pairs = analyze(journal(*events)).consequential
    assert pairs[0][:2] == ("A", "B") and pairs[0][2] == 1.0
    assert all(p[:2] != ("B", "A") for p in pairs)


def test_first_look_never_says_disable():
    s = TagStats("X", "", "Low", 10, 50, 50, chatter_bursts=2,
                 median_on=timedelta(seconds=2), flood_alarms=9)
    notes = first_look(s)
    assert len(notes) == 3
    assert not any(w in " ".join(notes) for w in ("disable", "bypass", "shelve", "remove"))


def test_sample_story():
    main(["sample"])  # smoke
    from importlib import resources
    text = resources.files("alarmbrief").joinpath("sample_journal.csv").read_text()
    b = analyze(parse(text.splitlines()))
    assert b.avg_per_10min < 1  # the average looks acceptable...
    assert b.bad_actors[1].cum_share > 60  # ...but two tags carry most of the load
    assert [t for t, _ in b.chattering] == ["LI-2104"]
    assert {s[0] for s in b.standing} == {"PDI-4410", "LAL-5502"}
    assert b.consequential[0][:2] == ("FI-1201", "FI-1202")
    assert len(b.floods) == 1


def test_cli_json_and_missing_key(capsys, monkeypatch):
    assert main(["sample", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["bad_actors"][0]["tag"] == "LI-2104"
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert main(["sample", "--ai"]) == 2
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err


def test_dashboard_is_self_contained_and_uses_real_numbers(tmp_path, capsys):
    import re
    out = tmp_path / "dash.html"
    assert main(["sample", "--html", str(out)]) == 0
    page = out.read_text()
    assert '"total":715' in page and '"cum":61.3' in page
    assert re.findall(r'(?:src|href)=["\']https?://', page) == []
    assert "Synthetic sample data" in page and "Advisory only" in page
