import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
import make_sample  # noqa: E402

from looseends import ai, cli, core, dashboard, report  # noqa: E402

T0 = datetime(2026, 1, 5, 7)


def run(*notes, last=20, **kw):
    """notes = (shift, text); a routine entry at `last` sets the end of the log."""
    rows = [*notes, (last, "Quiet shift.")]
    return core.analyze([core.Entry(T0 + timedelta(hours=12 * s, minutes=i), t) for i, (s, t) in enumerate(rows)], **kw)


@pytest.fixture(scope="module")
def sample():
    path = Path(core.__file__).parent / "data" / "shift_log_sample.csv"
    return core.analyze(core.read_log(str(path)))


def only(r):
    assert len(r.threads) == 1, r.threads
    return r.threads[0]


def test_tag_spellings_match_and_order_numbers_are_not_tags():
    assert core.tags_in("p204a and P-204A, WO-48213, WO 48213, SOP-112") == ["P-204A"]


def test_problem_never_mentioned_again_goes_quiet():
    t = only(run((0, "P-1 noted."), (1, "P-204A seal leaking."), (3, "P204A still leaking. Will monitor.")))
    assert (t.status, t.writeups, t.silent, t.last_words) == ("quiet", 2, 17, "will monitor")


def test_recent_problem_is_still_active():
    assert only(run((18, "P-204A seal leaking."))).status == "active"


def test_quiet_threshold_is_inclusive():
    assert only(run((14, "P-204A leaking."), quiet_shifts=6)).status == "quiet"
    assert only(run((15, "P-204A leaking."), quiet_shifts=6)).status == "active"


@pytest.mark.parametrize("text", ["P-204A seal replaced, no leak.", "P-204A back in service.", "P-204A reads normal now.",
                                  "Repacked P-204A.", "Checked P-204A. No more leaks."])
def test_closing_words(text):
    assert only(run((1, "P-204A leaking."), (3, text))).status == "closed"


@pytest.mark.parametrize("text", ["P-204A seal needs to be replaced.", "P-204A seal not repaired yet.", "Seal on P-204A replaced but still leaking.",
                                  "P-204A seal replaced. Still leaking.", "WO 48213 written to get P-204A fixed when parts are in, still leaking.",
                                  "P-204A will be repaired tomorrow."])
def test_words_that_only_look_like_closing(text):
    assert only(run((1, "P-204A leaking."), (3, text))).status == "quiet"


def test_a_written_work_order_is_not_a_fix():
    t = only(run((1, "P-204A leaking. WO 48213 written.")))
    assert (t.status, t.last_words) == ("quiet", "work order written")


def test_no_leak_found_does_not_open_a_problem():
    assert run((1, "No leaks found on E-118.")).threads == []


def test_routine_mention_does_not_break_the_silence():
    t = only(run((1, "P-204A leaking."), (15, "Sampled at P-204A discharge.")))
    assert (t.silent, t.writeups) == (19, 1)


def test_two_problems_on_one_tag_are_separate_and_service_closes_both():
    r = run((1, "P-204A leaking."), (2, "P-204A vibration high."), (3, "P-204A seal replaced, no leak."))
    assert {t.kind: t.status for t in r.threads} == {"leak": "closed", "vibration": "quiet"}
    r = run((1, "P-204A leaking."), (2, "P-204A vibration high."), (3, "P-204A back in service."))
    assert {t.status for t in r.threads} == {"closed"}


def test_new_trouble_after_a_fix_is_a_new_thread():
    r = run((1, "P-204A leaking."), (3, "P-204A seal replaced."), (9, "P-204A leaking."))
    assert [t.status for t in r.threads] == ["closed", "quiet"]


def test_came_back():
    r = run((1, "P-204A leaking."), (12, "P-204A leaking worse."))
    assert r.came_back[0].longest_gap == 10


def test_eight_hour_shifts():
    assert run((0, "P-204A leaking."), last=2, shift_hours=8, quiet_shifts=3).loose[0].silent == 3


def test_bad_input(tmp_path, capsys):
    f = tmp_path / "log.csv"
    f.write_text("time,text\n1,2\n")
    assert cli.main(["run", str(f)]) == 2
    f.write_text("timestamp,entry\nyesterday,P-1 leaking\n")
    assert cli.main(["run", str(f)]) == 2
    assert "line 2" in capsys.readouterr().err
    assert cli.main(["run", str(tmp_path / "none.csv")]) == 2


def test_log_with_no_problems_still_renders():
    r = run((0, "Quiet."))
    assert "No problems found" in report.render(r, "x")
    assert "__render" in dashboard.render_html(r, "x", "x")


def test_sample_matches_the_storyline(sample):
    """The generator knows how each story ends. (Same author as the rules, so this is not an accuracy score.)"""
    got = {t.tag: t.status for t in sample.threads}
    want = {**{t: "quiet" for t in make_sample.QUIET}, **{t: "active" for t in make_sample.ACTIVE},
            **{t: "closed" for t in make_sample.CLOSED}}
    assert got == want and len(sample.threads) == len(want)
    for tag, story in make_sample.QUIET.items():
        assert next(t for t in sample.threads if t.tag == tag).writeups == len(story)


def test_dashboard_is_self_contained_and_uses_computed_numbers(sample):
    page = dashboard.render_html(sample, "log.csv", "loose-ends sample", True)
    assert not re.search(r"(?:src|href)\s*=|@import|url\(", page)
    assert set(re.findall(r"https?://[^\"'\s]+", page)) == {"http://www.w3.org/2000/svg"}
    data = json.loads(re.search(r"const D=(\{.*?\}),NS=", page, re.S).group(1))
    assert data["kpi"]["quiet"] == len(sample.loose) == 11
    assert data["kpi"]["threads"] == len(sample.threads) == 32
    assert sum(1 for e in data["feed"] if e[1] == "closed") == data["kpi"]["closed"] == 18
    assert "Synthetic sample data" in page and "Advisory only" in page


def test_log_text_cannot_break_out_of_the_page():
    page = dashboard.render_html(run((1, "P-204A leaking </script><img src=x onerror=alert(1)>")), "x", "x")
    assert page.count("</script>") == 1 and "<img" not in page


def test_csv_export(sample, tmp_path):
    report.write_csv(sample, str(tmp_path / "o.csv"))
    assert len((tmp_path / "o.csv").read_text().splitlines()) == 33


def test_ai_needs_a_key_and_sends_only_loose_ends(sample, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(ai.AIError):
        ai.second_read(sample)
    prompt = ai.build_prompt(sample)
    assert "P-204A" in prompt and "P-407" not in prompt
