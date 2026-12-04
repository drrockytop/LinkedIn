import json

import pytest

from servetime import ai
from servetime.cli import main
from servetime.model import PlanError
from servetime.parse import classify, minutes_in, parse_recipes


@pytest.mark.parametrize("text,expected", [
    ("Roast at 400F for 30-35 minutes", 35),
    ("Bake 1 hour 30 minutes", 90),
    ("Simmer 2 to 3 hours", 180),
    ("Let rise 1½ hours", 90),
    ("Slice and serve", None),
])
def test_minutes_in(text, expected):
    assert minutes_in(text) == expected


@pytest.mark.parametrize("text,expected", [
    ("Roast the carrots", "oven"),
    ("Saute with garlic in a skillet", "burner"),
    ("Let cool in the pan", "passive"),
    ("Peel and cut potatoes", "hands"),
])
def test_classify(text, expected):
    assert classify(text) == expected


def test_parse_recipes_carries_temp_and_hold():
    text = ("Cornbread (hold 30 min)\n1. Preheat oven to 425°F.\n2. Whisk batter, 10 minutes.\n"
            "3. Bake 20 to 25 minutes.\n4. Slice and serve.\n")
    rows, skipped = parse_recipes(text)
    assert [r["resource"] for r in rows] == ["hands", "oven"]
    assert rows[1]["temp_f"] == 425 and rows[1]["minutes"] == 25
    assert rows[0]["hold_min"] == 30 and rows[0]["dish"] == "Cornbread"
    assert skipped == ["Cornbread: Slice and serve."]


def test_ai_validation_accepts_good_and_rejects_bad():
    good = json.dumps([{"dish": "Ham", "step": "Bake", "minutes": 90, "resource": "oven",
                        "temp_f": 325, "racks": 1, "hold_min": 30}])
    rows = ai.validate_rows(ai.extract_json_array("Here you go:\n" + good))
    assert rows[0]["temp_f"] == "325"
    with pytest.raises(PlanError):
        ai.validate_rows([{"dish": "Ham", "step": "Bake", "minutes": 90, "resource": "grill"}])
    with pytest.raises(PlanError):
        ai.extract_json_array("no json here")


def test_ai_requires_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(PlanError, match="ANTHROPIC_API_KEY"):
        ai.parse_with_claude("anything")


def test_cli_plan_and_parse(tmp_path, capsys):
    assert main(["plan", "sample"]) == 0
    assert "FINDINGS" in capsys.readouterr().out
    out = tmp_path / "steps.csv"
    assert main(["parse", "sample", "-o", str(out)]) == 0
    assert main(["plan", str(out), "--serve", "18:30", "--json"]) == 0
    data = json.loads(capsys.readouterr().out.split("\n", 1)[1])
    assert data["serve"] == "18:30" and data["steps"]


def test_cli_strict_and_errors(tmp_path, capsys):
    bad = tmp_path / "bad.csv"
    bad.write_text("dish,step,minutes,resource\nPie,Bake,30,grill\n")
    assert main(["plan", str(bad)]) == 2
    early = tmp_path / "early.csv"
    early.write_text("dish,step,minutes,resource,temp_f\nHam,Bake,240,oven,325\n")
    assert main(["plan", str(early), "--serve", "11:00", "--strict"]) == 1
