import json
import re
from datetime import date
from pathlib import Path

from returnclock.cli import SAMPLE, main
from returnclock.core import (Item, Order, Rule, analyze, deadline_for, guess_category, load_orders,
                              load_policies, parse_date, parse_email)
from returnclock.dashboard import build_data, render_html

TODAY = date(2026, 12, 26)


def sample_report():
    orders, skipped = load_orders(SAMPLE / "inbox")
    return analyze(orders, load_policies(SAMPLE / "policies.csv"), TODAY, skipped)


def test_parse_date_formats():
    for s in ["December 14, 2026", "Dec 14 2026", "2026-12-14", "12/14/2026", "Monday, December 14, 2026"]:
        assert parse_date(s) == date(2026, 12, 14), s
    assert parse_date("no date here") is None


def test_guess_category():
    assert guess_category("Rugged phone case") == "accessories"
    assert guess_category("11-inch tablet, 128 GB") == "electronics"
    assert guess_category("Down vest") == "apparel"
    assert guess_category("Mystery thing") == "other"


def test_parse_order_and_delivery_emails():
    order = parse_email("From: Shop <a@b.example>\nOrder number: AB-1234\nOrder date: Dec 1, 2026\n"
                        "2 x Wool socks    $12.00\n1 x Gift box    $5.00   FINAL SALE\n")
    o = order["order"]
    assert order["kind"] == "order" and o.store == "Shop" and o.number == "AB-1234"
    assert [i.price for i in o.items] == [24.0, 5.0] and o.items[1].final_sale
    d = parse_email("From: Shop <a@b.example>\nYour order AB-1234 was delivered on December 3, 2026.")
    assert d == {"kind": "delivery", "store": "Shop", "number": "AB-1234", "date": date(2026, 12, 3)}
    assert parse_email("From: Shop <a@b.example>\nBig sale today!") is None


def test_delivery_matched_and_newsletter_skipped():
    orders, skipped = load_orders(SAMPLE / "inbox")
    assert skipped == ["12-newsletter.txt"]
    bc = next(o for o in orders if o.number == "BC-772014")
    assert bc.delivered == date(2026, 12, 13)


def test_holiday_extension_and_category_exclusion():
    rules = [Rule("Shop", "*", 30, "order", date(2026, 11, 1), date(2026, 12, 24), date(2027, 1, 15)),
             Rule("Shop", "electronics", 15, "order")]
    o = Order("Shop", "S-100", date(2026, 12, 14), [])
    vest = deadline_for(Item("Vest", 50, "apparel"), o, rules, TODAY)
    phones = deadline_for(Item("Headphones", 200, "electronics"), o, rules, TODAY)
    assert vest.deadline == date(2027, 1, 15) and vest.status == "open"
    assert phones.deadline == date(2026, 12, 29) and phones.status == "soon" and phones.excluded_from_holiday


def test_delivery_clock_and_missing_policy():
    rules = [Rule("Books", "*", 14, "delivery")]
    o = Order("Books", "B-1", date(2026, 12, 12), [], delivered=date(2026, 12, 16))
    assert deadline_for(Item("Box set", 64, "books"), o, rules, TODAY).deadline == date(2026, 12, 30)
    o.delivered = None
    ln = deadline_for(Item("Box set", 64, "books"), o, rules, TODAY)
    assert ln.deadline == date(2026, 12, 26) and "no delivery email" in ln.reasons[1]
    assert deadline_for(Item("X", 1, "other"), Order("Nowhere", "N-1", TODAY, []), rules, TODAY).status == "unknown"


def test_sample_headline_numbers():
    r = sample_report()
    assert len(r.lines) == 15 and len(r.orders) == 9
    soon = r.by("soon")
    assert sorted(ln.item.price for ln in soon) == [24.0, 64.0, 249.0, 349.0]
    assert r.value(soon) == 686.0 and r.soon_by == date(2027, 1, 2)
    assert r.value(r.returnable) == 1354.0 and r.soon_share == 50.7
    assert r.value(r.by("closed")) == 288.0 and len(r.soon_excluded) == 3
    assert [ln.item.name for ln in r.by("final")] == ["Clearance plush fox"]


def test_cli_text_and_json(capsys):
    assert main(["sample"]) == 0
    out = capsys.readouterr().out
    assert "CLOSING IN 7 DAYS: 4 items, $686" in out and "Rugged phone case" in out
    assert main(["sample", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["today"] == "2026-12-26" and len(data["items"]) == 15


def test_dashboard_self_contained_with_real_numbers(tmp_path):
    out = tmp_path / "d.html"
    assert main(["sample", "--html", str(out)]) == 0
    page = out.read_text(encoding="utf-8")
    assert not re.search(r"""(src|href)\s*=\s*["']?https?:""", page, re.I)
    assert "@import" not in page and "url(http" not in page
    d = build_data(sample_report(), "sample inbox")
    assert d["kpi"]["soon"] == 686.0 and d["kpi"]["ret"] == 1354.0 and d["kpi"]["share"] == 50.7
    assert '"soon":686.0' in page and '"share":50.7' in page and "window.__render" in page
    assert render_html(sample_report()).count("__DATA__") == 0


def test_ai_parser_uses_fake_model(monkeypatch):
    from returnclock import ai
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-not-a-real-key")
    reply = ('{"kind":"order","store":"Odd Shop","number":"od-9","ordered":"2026-12-20",'
             '"items":[{"name":"Lamp","price":40,"category":"home","seller":"","final_sale":false}]}')
    parse = ai.make_parser(["home"], call=lambda prompt, key: reply)
    got = parse("Thx! Ur lamp is coming. Ref od-9, placed 20th Dec. Forty bucks.")
    assert got["order"].number == "OD-9" and got["order"].items[0].price == 40.0
    # emails the rules can read never reach the model
    assert parse("From: S <a@b.example>\nOrder number: AB-1\nOrder date: Dec 1, 2026\n1 x Hat    $9.00\n")["order"].store == "S"
