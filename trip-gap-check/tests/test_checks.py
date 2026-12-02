import json

import pytest

from tripgapcheck.ai import clean_csv
from tripgapcheck.checks import Settings, Trip
from tripgapcheck.cli import _sample_text, main
from tripgapcheck.model import ItineraryError, parse_rows, split_place

HEADER = "kind,start,start_tz,end,end_tz,origin,destination,ref,notes\n"
NY, LIS = "America/New_York", "Europe/Lisbon"


def trip(*rows, **settings):
    return Trip(parse_rows(HEADER + "\n".join(rows) + "\n"), Settings(**settings))


def titles(t):
    return [f.title for f in t.run()]


def test_split_place():
    assert split_place("London/lhr") == ("london", "LHR")
    assert split_place(" Porto ") == ("porto", "")


def test_clean_trip_has_no_findings():
    t = trip(
        f"flight,2027-05-01 11:00,{NY},2027-05-01 13:00,{NY},Atlanta/ATL,Boston/BOS,A1,",
        f"hotel,2027-05-01 15:00,{NY},2027-05-03 11:00,{NY},Boston,Boston,Inn,",
        f"flight,2027-05-03 13:00,{NY},2027-05-03 15:30,{NY},Boston/BOS,Atlanta/ATL,A2,",
    )
    assert t.run() == []
    assert [n.where for n in t.nights()] == ["boston", "boston"]


def test_night_without_booking_points_at_late_hotel():
    t = trip(
        f"flight,2027-05-01 08:00,{NY},2027-05-01 10:00,{NY},Atlanta/ATL,Boston/BOS,A1,",
        f"hotel,2027-05-02 15:00,{NY},2027-05-03 11:00,{NY},Boston,Boston,Inn,",
        f"flight,2027-05-03 13:00,{NY},2027-05-03 15:30,{NY},Boston/BOS,Atlanta/ATL,A2,",
    )
    found = [f for f in t.run() if f.title.startswith("No place to sleep")]
    assert len(found) == 1 and "Sat 01 May" in found[0].title
    assert "Inn check-in is Sun 02 May" in found[0].detail


def test_overnight_flight_covers_the_night():
    t = trip(
        f"flight,2027-04-09 18:40,{NY},2027-04-10 08:05,{LIS},Atlanta/ATL,Lisbon/LIS,X,",
        f"hotel,2027-04-10 08:00,{LIS},2027-04-11 11:00,{LIS},Lisbon,Lisbon,H,",
        f"flight,2027-04-11 13:00,{LIS},2027-04-11 17:00,{NY},Lisbon/LIS,Atlanta/ATL,Y,",
    )
    assert t.nights()[0].where == "in transit"
    assert not any("No place" in x for x in titles(t))


def test_double_booked_night():
    t = trip(
        f"flight,2027-05-01 08:00,{NY},2027-05-01 10:00,{NY},Atlanta/ATL,Boston/BOS,A1,",
        f"hotel,2027-05-01 15:00,{NY},2027-05-02 11:00,{NY},Boston,Boston,Inn A,",
        f"hotel,2027-05-01 16:00,{NY},2027-05-02 11:00,{NY},Boston,Boston,Inn B,",
        f"flight,2027-05-02 13:00,{NY},2027-05-02 15:30,{NY},Boston/BOS,Atlanta/ATL,A2,",
    )
    assert any(x.startswith("Two stays booked") for x in titles(t))


def test_no_show_risk_when_checkin_before_arrival():
    t = trip(
        f"hotel,2027-05-01 15:00,{NY},2027-05-03 11:00,{NY},Boston,Boston,Inn,",
        f"flight,2027-05-02 08:00,{NY},2027-05-02 10:00,{NY},Atlanta/ATL,Boston/BOS,A1,",
        f"flight,2027-05-03 13:00,{NY},2027-05-03 15:30,{NY},Boston/BOS,Atlanta/ATL,A2,",
    )
    assert any(x.startswith("No-show risk") for x in titles(t))


def test_connection_rules():
    base = f"flight,2027-05-01 08:00,{NY},2027-05-01 10:00,{NY},Atlanta/ATL,New York/JFK,A1,"
    same = trip(base, f"flight,2027-05-01 10:40,{NY},2027-05-01 12:00,{NY},New York/JFK,Boston/BOS,A2,")
    assert any(x.startswith("Tight connection at JFK") for x in titles(same))
    change = trip(base, f"flight,2027-05-01 12:00,{NY},2027-05-01 13:00,{NY},New York/LGA,Boston/BOS,A2,")
    assert any(x.startswith("Airport change JFK->LGA in 2h00") for x in titles(change))
    relaxed = trip(base, f"flight,2027-05-01 12:00,{NY},2027-05-01 13:00,{NY},New York/LGA,Boston/BOS,A2,",
                   min_airport_change_min=90)
    assert relaxed.run() == []
    gap = trip(base, f"flight,2027-05-01 14:00,{NY},2027-05-01 15:00,{NY},Newark/EWR,Boston/BOS,A2,")
    assert any(x.startswith("No booked travel New York -> Newark") for x in titles(gap))
    overlap = trip(base, f"flight,2027-05-01 09:30,{NY},2027-05-01 11:00,{NY},New York/JFK,Boston/BOS,A2,")
    assert any(x.startswith("Overlap") for x in titles(overlap))


def test_timezones_are_respected_in_connections():
    # 11:00 London is 06:00 New York: a 1h gap, not a negative one.
    t = trip(
        f"flight,2027-05-01 05:00,{NY},2027-05-01 10:00,Europe/London,Boston/BOS,London/LHR,A1,",
        f"flight,2027-05-01 11:30,Europe/London,2027-05-01 14:00,Europe/Paris,London/LHR,Paris/CDG,A2,",
    )
    assert titles(t) == []


def test_car_and_activity_conflicts():
    found = Trip(parse_rows(_sample_text())).run()
    got = [f.title for f in found]
    assert "Car due back after you leave Porto" in got
    assert "Wrong city: Fado dinner" in got
    assert "Airport change LGW->LHR in 2h30" in got
    assert any(f.severity == "INFO" and "Early arrival in Lisbon" == f.title for f in found)
    assert sum(f.severity == "ISSUE" for f in found) == 4


@pytest.mark.parametrize("row,msg", [
    (f"boat,2027-05-01 08:00,{NY},2027-05-01 10:00,{NY},A,B,,", "unknown kind"),
    (f"flight,2027-05-01 8am,{NY},2027-05-01 10:00,{NY},A,B,,", "not YYYY-MM-DD HH:MM"),
    ("flight,2027-05-01 08:00,Mars/Base,2027-05-01 10:00,,A,B,,", "unknown time zone"),
    (f"flight,2027-05-01 08:00,{NY},2027-05-01 07:00,{NY},A,B,,", "end is before start"),
    (f"flight,2027-05-01 08:00,{NY},2027-05-01 09:00,{NY},A,,,", "needs origin and destination"),
])
def test_bad_rows_are_rejected(row, msg):
    with pytest.raises(ItineraryError, match=msg):
        parse_rows(HEADER + row + "\n")


def test_clean_csv_strips_fences_and_validates():
    good = "```csv\n" + HEADER + f"hotel,2027-05-01 15:00,{NY},2027-05-02 11:00,{NY},Boston,Boston,Inn,\n```"
    assert clean_csv(good).startswith("kind,start")
    with pytest.raises(ItineraryError):
        clean_csv(HEADER + "nonsense,row\n")


def test_cli_text_json_and_strict(capsys):
    assert main(["check", "sample"]) == 0
    assert "NO BOOKING" in capsys.readouterr().out
    assert main(["check", "sample", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert len(data["nights"]) == 7
    assert main(["check", "sample", "--strict"]) == 1


def test_parse_without_key_fails_cleanly(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    f = tmp_path / "c.txt"
    f.write_text("Your booking is confirmed.")
    assert main(["parse", str(f)]) == 2
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err
