import re
from datetime import date

from billcreep.cli import SAMPLE, main
from billcreep.core import Txn, clean_name, detect, merchant_key, read_csv
from billcreep.dashboard import render_html


def monthly(desc, prices, day=5, start=(2025, 1)):
    y, m = start
    out = []
    for p in prices:
        out.append(Txn(date(y, m, day), desc, p))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def test_clean_name_strips_bank_noise():
    assert clean_name("POS PURCHASE STREAMCO*MEMBERSHIP") == "STREAMCO MEMBERSHIP"
    assert clean_name("STREAMCO.COM 866-555-0110 CA") == "STREAMCO"
    assert merchant_key("ACH DEBIT NORTHWIRE INTERNET 44120") == "NORTHWIRE"
    assert merchant_key("CITY WATER UTIL BILL 4411") == "CITY WATER"


def test_detects_raise_and_annual_extra():
    rep = detect(monthly("STREAMCO 123", [10.0] * 4 + [12.0] * 4))
    (r,) = rep.items
    assert r.cadence == "monthly" and len(r.raises) == 1
    assert r.annual_extra == 24.0
    assert rep.pct_up == 20.0


def test_small_wobble_is_not_a_raise():
    rep = detect(monthly("GYM CLUB", [30.0, 30.2, 30.0, 30.1, 30.0]))
    assert rep.items[0].changes == [] and rep.annual_extra == 0


def test_promo_end_flagged():
    rep = detect(monthly("NEWS DIGITAL", [4.0] * 3 + [17.0] * 3))
    assert rep.items[0].raises[0].promo_end


def test_irregular_spending_is_not_recurring():
    txns = [Txn(date(2025, m, d), "TACO RIO", 20.0 + m) for m, d in
            [(1, 3), (2, 19), (3, 7), (4, 26), (5, 11), (6, 2)]]
    assert detect(txns).items == []


def test_variable_bill_not_scored():
    rep = detect(monthly("CITY WATER 1", [40.0, 55.0, 47.0, 66.0, 41.0, 60.0]))
    assert rep.items[0].variable and rep.annual_extra == 0


def test_sample_end_to_end():
    rep = detect(read_csv(SAMPLE))
    names = [r.name for r in rep.raised]
    assert names[:3] == ["Shieldline", "Northwire Internet", "Daily Ledger"]
    assert rep.annual_extra == 1036.0
    assert rep.n_raises == 13
    assert not any("Taco" in r.name or "Freshway" in r.name for r in rep.items)
    assert [r.name for r, _, _ in rep.renewals()][0] == "Warden Security Suite"


def test_dashboard_self_contained_with_real_numbers(tmp_path):
    out = tmp_path / "d.html"
    assert main(["sample", "--html", str(out)]) == 0
    page = out.read_text()
    assert not re.search(r"""(src|href)\s*=\s*["']?https?:""", page)
    assert "<link" not in page and "@import" not in page
    rep = detect(read_csv(SAMPLE))
    assert f'"extra":{rep.annual_extra}' in page
    assert f'"pct":{rep.pct_up}' in page
    assert "window.__render" in page and "Synthetic sample data." in page


def test_debit_credit_columns(tmp_path):
    p = tmp_path / "x.csv"
    p.write_text("Posted Date,Payee,Debit,Credit\n01/05/2025,TUNEBOX,10.99,\n02/05/2025,TUNEBOX,10.99,\n"
                 "03/05/2025,TUNEBOX,11.99,\n03/06/2025,PAYROLL,,2500\n")
    txns = read_csv(p)
    assert len(txns) == 3 and txns[-1].amount == 11.99
    assert render_html(detect(txns), "x.csv").count("Tunebox") >= 1
