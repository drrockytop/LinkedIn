import csv
import re
from datetime import datetime, timedelta

import pytest

from gradescore import ai, cli, core, dashboard

SPECS = {
    "A": core.Spec("A", 100, 2, 7.5, 0.5, 30),
    "B": core.Spec("B", 130, 2, 7.5, 0.5, 36),
}


def log(rows, step=2):
    t = datetime(2026, 1, 5, 6, 0)
    out = []
    for i, (g, bw, mo) in enumerate(rows):
        out.append(core.Sample(t + timedelta(minutes=step * i), g, bw, mo, "A"))
    return out


def change_run(off_samples, after=10):
    """A on spec, then B with `off_samples` off-spec samples, then B on spec."""
    return [("A", 100, 7.5)] * 5 + [("B", 115, 7.5)] * off_samples + [("B", 130, 7.5)] * after


def test_minutes_to_on_spec_and_tons():
    sc = core.analyze("PM", log(change_run(6)), SPECS)
    (c,) = sc.changes
    assert c.pair == "A > B" and c.settled and c.heavier
    assert c.minutes == 12  # six 2-min samples off spec
    assert c.tons == pytest.approx(12 / 60 * 36)
    assert c.limiting == "basis weight"


def test_settle_needs_ten_minutes_in_tolerance():
    rows = [("A", 100, 7.5)] * 3 + [("B", 130, 7.5)] * 2 + [("B", 120, 7.5)] + [("B", 130, 7.5)] * 8
    (c,) = core.analyze("PM", log(rows), SPECS).changes
    assert c.minutes == 6  # the two early good samples do not count


def test_moisture_limiting_and_overshoot():
    rows = [("A", 100, 7.5)] * 3 + [("B", 135, 7.5)] * 2 + [("B", 130, 8.6)] * 4 + [("B", 130, 7.5)] * 6
    (c,) = core.analyze("PM", log(rows), SPECS).changes
    assert c.limiting == "moisture" and c.overshoot and c.minutes == 12


def test_not_settled_runs_to_next_change():
    rows = [("A", 100, 7.5)] * 3 + [("B", 120, 7.5)] * 4 + [("A", 100, 7.5)] * 6
    sc = core.analyze("PM", log(rows), SPECS)
    assert not sc.changes[0].settled and sc.changes[0].minutes == 8
    assert "never settled" in core.first_look(sc.pairs[[p.pair for p in sc.pairs].index("A > B")])


def test_avoidable_against_best_run_of_same_pair():
    rows = change_run(3) + [("A", 100, 7.5)] * 6 + [("B", 115, 7.5)] * 9 + [("B", 130, 7.5)] * 6
    sc = core.analyze("PM", log(rows), SPECS)
    ab = [c for c in sc.changes if c.pair == "A > B"]
    assert [c.minutes for c in ab] == [6, 18]
    assert ab[1].avoidable_tons == pytest.approx(12 / 60 * 36)
    assert sc.pairs[0].pair == "A > B"
    single = [c for c in sc.changes if c.pair == "B > A"][0]
    assert single.avoidable_tons == 0


def test_unknown_grade_and_bad_columns(tmp_path):
    with pytest.raises(ValueError, match="grade table"):
        core.analyze("PM", log([("A", 100, 7.5), ("Z", 1, 1)]), SPECS)
    p = tmp_path / "x.csv"
    p.write_text("timestamp,grade\n2026-01-01 00:00,A\n")
    with pytest.raises(ValueError, match="missing columns"):
        core.read_log(str(p))


def test_sample_headline_numbers():
    m, s = core.read_log(cli.data_path("pm3_scanner_sample.csv"))
    sc = core.analyze(m, s, core.read_grades(cli.data_path("grades_sample.csv")))
    assert len(sc.changes) == 15
    top = sc.pairs[0]
    assert top.pair == "LB-150 > LB-186" and round(top.best.minutes) == 22 and round(top.worst.minutes) == 68
    assert round(sc.avoidable_tons) == 102


def test_dashboard_self_contained_with_real_numbers(tmp_path):
    out = tmp_path / "d.html"
    assert cli.main(["sample", "--html", str(out), "--csv", str(tmp_path / "c.csv")]) == 0
    page = out.read_text()
    assert not re.search(r'(src|href)\s*=\s*["\']?https?:', page)
    assert "<link" not in page and "@import" not in page
    m, s = core.read_log(cli.data_path("pm3_scanner_sample.csv"))
    sc = core.analyze(m, s, core.read_grades(cli.data_path("grades_sample.csv")))
    d = dashboard.build_data(sc, s, "x", "y")
    assert f'"avoid":{round(sc.avoidable_tons)}' in page and f'"share":{round(sc.avoidable_share)}' in page
    assert d["key"]["worst"] == 68 and '"worst":68' in page
    assert "Synthetic sample data." in page and "Advisory only" in page
    with open(tmp_path / "c.csv") as f:
        assert len(list(csv.DictReader(f))) == 15


def test_ai_needs_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    m, s = core.read_log(cli.data_path("pm3_scanner_sample.csv"))
    sc = core.analyze(m, s, core.read_grades(cli.data_path("grades_sample.csv")))
    with pytest.raises(ai.AIError):
        ai.brief(sc)
    assert "LB-150 > LB-186" in ai.build_prompt(sc)
