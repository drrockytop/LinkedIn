import json
import re
from datetime import date

import pytest

from fixhold import ai, core
from fixhold.cli import main
from fixhold.dashboard import build_data, render_html


def ca(cid, closed, action, root="Fixture allows a wrong load", opened=None, station="OP1", defect="Clip missing"):
    return core.CA(cid, opened or closed, closed, station, defect, root, action)


def d(day, qty=1, station="OP1", defect="Clip missing"):
    return core.DefectRow(day, station, defect, qty)


@pytest.mark.parametrize("text,level", [
    ("Poka-yoke pin added so the clip cannot be skipped", "Error-proof"),
    ("Keyed connector housing released with supplier; cannot half-seat", "Error-proof"),
    ("DC nutrunner with torque and angle monitoring, interlocked to line release", "Automate"),
    ("Vision system checks cap part number before release", "Automate"),
    ("Color-coded bins and dedicated rack at station", "Simplify"),
    ("Added 100% check at end of line audit", "Inspect"),
    ("Retrained operators on work instruction", "Retrain only"),
    ("Toolbox talk with all shifts; reminded to follow standard work", "Retrain only"),
    ("Reviewed at production meeting", "Unclear"),
])
def test_classify(text, level):
    assert core.classify(text)[0] == level


def test_strongest_named_fix_wins():
    assert core.classify("Retrained crew and added hourly gauge check every hour")[0] == "Inspect"
    assert core.classify("Retrained crew; poka-yoke pin added")[0] == "Error-proof"


def test_came_back_held_and_too_new():
    defects = [d(date(2026, 1, x)) for x in range(1, 11)]            # 10 before
    defects += [d(date(2026, 3, x)) for x in (1, 2, 3, 4, 5)]          # 5 after A: half = came back
    defects += [d(date(2026, 6, 20))]                                  # 1 after B: held
    cas = [ca("A", date(2026, 2, 1), "Retrained operators", opened=date(2026, 1, 20)),
           ca("B", date(2026, 6, 1), "Poka-yoke pin added", opened=date(2026, 5, 25)),
           ca("C", date(2026, 9, 1), "Poka-yoke pin added", opened=date(2026, 8, 25))]
    defects += [d(date(2026, 10, 1))]
    rep = core.check(cas, defects)
    by = {c.ca_id: c for c in rep.cas}
    assert by["A"].status == "CAME BACK" and by["A"].before_count == 10 and by["A"].back_count == 5
    assert by["A"].fail_on == date(2026, 3, 5) and by["A"].back_days == 28
    assert by["B"].status == "HELD" and by["B"].back_count == 1
    assert by["C"].status == "TOO NEW"


def test_pairs_match_case_insensitive_and_by_station():
    defects = [d(date(2026, 1, 5)), d(date(2026, 2, 10), station="OP2"), d(date(2026, 2, 11), defect="CLIP MISSING")]
    rep = core.check([ca("A", date(2026, 1, 20), "Retrained")], defects + [d(date(2026, 6, 1), station="OP9")])
    assert rep.cas[0].back_count == 1  # OP2 row ignored, case-insensitive defect matched


def test_blame_flag():
    rep = core.check([ca("A", date(2026, 1, 1), "Retrained", root="Operator error")], [d(date(2026, 6, 1))])
    assert rep.cas[0].blame and core.summary(rep)["blame_retrain"] == 1


def test_load_errors(tmp_path):
    with pytest.raises(FileNotFoundError):
        core.load_cas(tmp_path / "nope.csv")
    bad = tmp_path / "bad.csv"
    bad.write_text("ca_id,opened\nX,2026-01-01\n")
    with pytest.raises(ValueError, match="missing column"):
        core.load_cas(bad)
    bad.write_text("date,station,defect\n01/02/2026,OP1,x\n")
    with pytest.raises(ValueError, match="bad date"):
        core.load_defects(bad)


def sample_report():
    from fixhold.cli import _sample_paths
    a, b = _sample_paths()
    return core.check(core.load_cas(a), core.load_defects(b))


def test_sample_headline_numbers():
    s = core.summary(sample_report())
    assert (s["cas"], s["scored"], s["back"]) == (52, 47, 33)
    assert (s["retrain_back"], s["retrain_n"], s["retrain_rate"]) == (14, 16, 88)
    assert (s["strong_back"], s["strong_n"]) == (1, 10)


def test_cli_text_and_json(capsys, tmp_path):
    out_csv = tmp_path / "cas.csv"
    assert main(["sample", "--csv", str(out_csv)]) == 0
    text = capsys.readouterr().out
    assert "Retrain-only fixes: 14 of 16 came back (88%)" in text and "Advisory only" in text
    assert out_csv.read_text().count("\n") == 53
    assert main(["sample", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["retrain_rate"] == 88
    assert main(["run", str(tmp_path / "x.csv"), str(tmp_path / "y.csv")]) == 2


def test_dashboard_self_contained_with_real_numbers():
    rep = sample_report()
    page = render_html(rep, "sample (synthetic)")
    assert not re.search(r"""(?:src|href)\s*=\s*["']?\s*(?:https?:)?//""", page)
    assert "@import" not in page and "url(http" not in page
    data = build_data(rep)
    s = core.summary(rep)
    assert data["s"] == s and sum(data["per_week"]) == s["defects"]
    assert '"retrain_rate":88' in page and '"strong_n":10' in page
    assert "Synthetic sample data." in page and "Advisory only" in page
    assert sum(1 for c in data["cas"] if c[3] is not None) == s["back"]


def test_dashboard_escapes_script_breakout():
    rep = core.check([ca("A", date(2026, 1, 1), "Retrained", station="</script><b>x")],
                     [d(date(2026, 6, 1), station="</script><b>x")])
    assert "</script><b>" not in render_html(rep).split("<script>", 1)[1].rsplit("</script>", 1)[0]


def test_ai_needs_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        ai.review(sample_report().cas)


def test_ai_parse_with_fake_model():
    rep = sample_report()
    sent = {}

    def fake(prompt):
        sent["p"] = prompt
        ids = re.findall(r"- (CA-\d+) \|", prompt)
        return "Here you go:\n" + json.dumps(
            [{"ca_id": ids[0], "level": "Retrain only", "question": "What would make it impossible?"},
             {"ca_id": "CA-9999", "level": "Automate", "question": "not sent"},
             {"ca_id": ids[1], "level": "Bogus", "question": "Q2"}])

    out = ai.review(rep.cas, call=fake)
    assert len(out) == 2 and "CA-9999" not in out
    assert sorted(v["level"] for v in out.values() if v["level"]) == ["Retrain only"]
    assert sent["p"].count("\n- CA-") <= ai.MAX_CAS
