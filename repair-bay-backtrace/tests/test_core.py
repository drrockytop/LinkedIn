import json

import pytest

from backtrace import ai, cli, core, report


def row(seq, note, shift="A"):
    r = core.Row(seq, shift, "Final Line Audit", note)
    r.match = core.classify(note)
    return r


def test_normalize_expands_shorthand():
    assert core.normalize("LH fr harn conn n/s") == "left front harness connector not seated"
    assert core.normalize("w/s lkg at RH") == "windshield leak at right"


@pytest.mark.parametrize("note,station,conf", [
    ("IP harness connector n/s behind glovebox", "T1", "high"),
    ("LH fr door seal n/s at a-pillar", "T3", "high"),       # beats B1 "door"
    ("hood gap tight at RH fender", "B1", "high"),
    ("orange peel on hood", "P1", "medium"),                 # defect-led beats "hood"
    ("paint run on LH quarter", "P1", "high"),
    ("lug nut no torque mark RH rear", "C3", "high"),
    ("TPMS light on, RR tire low pressure", "C3", "high"),
    ("washer fluid empty", "F1", "high"),
    ("driver seat rear bolt loose", "F2", "high"),
    ("RH mirror loose", "T2", "high"),
])
def test_classify_known_notes(note, station, conf):
    m = core.classify(note)
    assert (m.station, m.confidence) == (station, conf)


def test_classify_unknown_goes_to_review():
    m = core.classify("scratch on LH quarter, light")
    assert m.station == "" and m.confidence == "none"


def test_classify_defect_only_is_low():
    m = core.classify("wind noise RH side over 50")
    assert m.confidence == "low"


def test_pareto_shares_sum_to_one():
    rows = [row(1, "washer fluid empty"), row(2, "coolant low"), row(3, "RH mirror loose")]
    p = core.pareto(rows)
    assert p[0][0] == "F1" and p[0][1] == 2
    assert p[-1][3] == pytest.approx(1.0)


def test_repeat_groups_defects_on_same_part_and_flags_active():
    rows = [row(100, "filler note washer fluid empty")]
    rows += [row(s, n) for s, n in [(170, "wheel nut no torque mark"),
                                    (180, "wheel nut loose LR"),
                                    (190, "RF wheel nut no torque mark")]]
    reps = core.find_repeats(rows)
    assert len(reps) == 1
    rp = reps[0]
    assert (rp.station, rp.part, rp.total, rp.peak) == ("C3", "wheel nut", 3, 3)
    assert rp.defect == "no torque mark" and rp.active


def test_spread_out_hits_are_not_a_repeat():
    rows = [row(s, "wheel nut no torque mark") for s in (100, 140, 180)]
    assert core.find_repeats(rows) == []


def test_old_repeat_is_quiet():
    rows = [row(s, "door seal not seated") for s in (100, 110, 120)]
    rows.append(row(300, "washer fluid empty"))
    rp = core.find_repeats(rows)[0]
    assert not rp.active


def test_read_log_rejects_missing_columns(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("seq,note\n1,hello\n")
    with pytest.raises(ValueError, match="shift"):
        core.read_log(str(p))


def test_read_log_rejects_bad_seq(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("seq,shift,found_at,note\nabc,A,Audit,radio inop\n")
    with pytest.raises(ValueError, match="whole number"):
        core.read_log(str(p))


def test_sample_report_finds_planted_repeats(capsys):
    assert cli.main(["sample"]) == 0
    out = capsys.readouterr().out
    assert "ACTIVE C3  wheel nut" in out
    assert "quiet  T3  door seal" in out
    assert "Advisory only" in out


def test_csv_export(tmp_path):
    rows = core.classify_rows(core.read_log(cli.sample_path()))
    out = tmp_path / "o.csv"
    report.write_csv(rows, str(out))
    lines = out.read_text().splitlines()
    assert lines[0].startswith("seq,timestamp") and len(lines) == len(rows) + 1


def test_ai_requires_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(ai.AIError, match="ANTHROPIC_API_KEY"):
        ai.resolve([row(1, "scratch on quarter")])


def test_ai_parse_reply_validates_codes():
    queue = [row(1, "scratch on quarter"), row(2, "pulls right"), row(3, "abs light")]
    reply = "Here you go: " + json.dumps([
        {"index": 0, "station": "UNKNOWN", "part": "", "defect": "", "reason": "handling"},
        {"index": 1, "station": "c2", "part": "alignment", "defect": "pull", "reason": "toe"},
        {"index": 2, "station": "Z9", "part": "x", "defect": "y", "reason": "bad code"},
        {"index": 7, "station": "C1", "part": "x", "defect": "y", "reason": "bad index"},
    ])
    assert ai.parse_reply(reply, queue) == 1
    assert queue[1].match.station == "C2" and queue[1].match.confidence == "ai"
    assert queue[0].match.station == "" and queue[2].match.station == ""


def test_ai_parse_reply_rejects_garbage():
    with pytest.raises(ai.AIError):
        ai.parse_reply("no json here", [])


def test_dashboard_is_self_contained_and_uses_real_numbers(tmp_path):
    import re
    out = tmp_path / "dash.html"
    assert cli.main(["sample", "--html", str(out)]) == 0
    page = out.read_text(encoding="utf-8")
    assert '"notes":80' in page and '"assigned":71' in page
    assert '"active":true' in page and '"st":"C3"' in page
    assert re.findall(r'(?:src|href)=["\']https?://', page) == []
    assert "Synthetic sample data" in page and "Advisory only" in page
