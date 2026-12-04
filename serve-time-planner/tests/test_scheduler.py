import pytest

from servetime.model import PlanError, load_text, parse_clock
from servetime.scheduler import Kitchen, oven_timeline, schedule

HEADER = "dish,step,minutes,resource,temp_f,racks,hold_min\n"


def plan_for(body, serve="17:00", start="09:00", **kitchen):
    return schedule(load_text(HEADER + body), parse_clock(serve), parse_clock(start),
                    Kitchen(**kitchen))


def test_single_dish_finishes_at_serve():
    p = plan_for("Rolls,Bake,15,oven,375,1,10\n")
    step = p.steps[0]
    assert (step.start, step.end) == (parse_clock("16:45"), parse_clock("17:00"))
    assert p.findings == []


def test_steps_run_in_order_and_passive_is_glued():
    p = plan_for("Turkey,Roast,60,oven,325,1,15\nTurkey,Rest,30,passive,,,\nTurkey,Carve,15,hands,,,\n")
    roast, rest, carve = p.dishes[0].steps
    assert roast.end == rest.start
    assert rest.end <= carve.start
    assert carve.end == parse_clock("17:00")


def test_rack_capacity_pushes_later_dish_earlier():
    body = ("A,Bake,30,oven,350,1,5\nB,Bake,30,oven,350,1,10\nC,Bake,30,oven,350,1,15\n")
    p = plan_for(body, racks=2)
    c = next(s for s in p.steps if s.dish == "C")
    assert c.end == parse_clock("16:30")
    assert any(f.level == "WARN" and f.dish == "C" for f in p.findings)


def test_incompatible_temperatures_do_not_share():
    body = "Bread,Bake,30,oven,450,1,5\nCustard,Bake,30,oven,300,1,10\n"
    p = plan_for(body, racks=3)
    bread, custard = (next(s for s in p.steps if s.dish == d) for d in ("Bread", "Custard"))
    assert custard.end <= bread.start


def test_compatible_temperatures_share_with_note():
    body = "Beans,Bake,30,oven,350,1,5\nRolls,Bake,15,oven,375,1,10\n"
    p = plan_for(body)
    assert all(s.end == parse_clock("17:00") for s in p.steps)
    assert any(f.level == "INFO" and f.dish in ("Beans", "Rolls") for f in p.findings)


def test_one_cook_serializes_hands_work():
    body = "A,Chop,20,hands,,,5\nB,Chop,20,hands,,,60\n"
    p = plan_for(body, cooks=1)
    a, b = (next(s for s in p.steps if s.dish == d) for d in "AB")
    assert b.end <= a.start
    p2 = plan_for(body, cooks=2)
    assert all(s.end == parse_clock("17:00") for s in p2.steps)


def test_burner_limit():
    body = "".join(f"D{i},Simmer,20,burner,,,{i}\n" for i in range(3))
    p = plan_for(body, burners=2)
    ends = sorted(s.end for s in p.steps)
    assert ends == [parse_clock("16:40"), parse_clock("17:00"), parse_clock("17:00")]


def test_issue_when_start_before_kitchen_opens():
    p = plan_for("Ham,Bake,240,oven,325,1,30\n", serve="12:00", start="09:00")
    assert [f.level for f in p.findings] == ["ISSUE"]


def test_minutes_round_up_to_grid():
    p = plan_for("Beans,Boil,4,burner,,,10\n")
    assert p.steps[0].minutes == 5


def test_oven_timeline_preheat_and_off():
    p = plan_for("Pie,Bake hot,15,oven,425,1,300\nPie,Bake low,45,oven,350,1,\n")
    events = oven_timeline(p)
    assert events[0] == (parse_clock("15:45"), "preheat to 425F")
    assert events[1] == (parse_clock("16:15"), "lower to 350F")
    assert events[-1] == (parse_clock("17:00"), "off")


def test_bad_input_errors():
    with pytest.raises(PlanError):
        load_text(HEADER + "Pie,Bake,30,oven,,1,10\n")  # oven without temp
    with pytest.raises(PlanError):
        load_text(HEADER + "Pie,Bake,30,grill,,1,10\n")
    with pytest.raises(PlanError):
        load_text("dish,step\nPie,Bake\n")
    with pytest.raises(PlanError):
        plan_for("Turkey,Roast,60,oven,325,3,10\n", racks=2)
    with pytest.raises(PlanError):
        parse_clock("5pm")


def test_sample_runs_clean():
    from servetime.cli import _sample
    p = schedule(load_text(_sample("dinner.csv")), parse_clock("17:00"), parse_clock("09:00"))
    assert len(p.steps) == 18
    assert not [f for f in p.findings if f.level == "ISSUE"]
