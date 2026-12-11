# Bill Creep Check

![Bill Creep Check dashboard running on the synthetic sample](docs/dashboard.jpg)

Find the recurring charges in your bank export that quietly went up, and see what the creep costs you per year.

Most price raises on streaming, internet, phone, insurance and app subscriptions arrive as a slightly bigger number on a statement nobody reads line by line. Bill Creep Check reads the CSV your bank already lets you download, finds every charge that repeats monthly, quarterly or yearly, and compares the price you pay now with the first price it saw.

**Who it is for:** anyone who pays bills on autopay and wants a 5-minute check before calling providers, renewing, or cancelling. It runs locally on your machine.

## Quickstart

```bash
git clone https://github.com/drrockytop/LinkedIn
cd LinkedIn/bill-creep-check && pip install -e .
bill-creep sample --html dashboard.html
```

Then run it on your own export: `bill-creep my_bank_export.csv --html dashboard.html`.

The CSV needs a date column (`Date`, `Posted Date` or `Transaction Date`), a description column (`Description`, `Payee`, `Merchant` or `Name`), and either an `Amount` column (debits negative) or `Debit`/`Credit` columns. No dependencies beyond Python 3.9+.

## The dashboard

`--html PATH` writes one self-contained HTML page (no internet requests, no external fonts or scripts). Open it in any browser. It replays your months of recurring charges, with gray for what the same services cost at their first price and orange for the creep on top, a live feed of each raise, the services ranked by extra cost per year, and the one number that matters. Press **Replay** to watch again.

## Sample output (synthetic data)

```text
Bill Creep Check  2024-12-01 to 2026-11-29  (516 debits scanned)

Recurring charges found: 13 (12 fixed-price, 1 variable)
Same services, per month: $347.60 then, $433.93 now (+24.8%)
Price raises detected: 13
Creep cost: $1,036.00 a year more than the first price you paid

Biggest creepers (annualized):
  Shieldline               monthly  +  $342.00/yr  Jun 2025 $128.40->$141.20  Dec 2025 $141.20->$156.90
  Northwire Internet       monthly  +  $300.00/yr  Feb 2025 $55.00->$70.00  Feb 2026 $70.00->$80.00
  Daily Ledger             monthly  +  $156.00/yr  Jun 2025 $4.00->$17.00  [promo ended]
  Ironworks Gym            monthly  +   $60.00/yr  Jan 2026 $29.99->$34.99
  Peakmobile               monthly  +   $60.00/yr  Jun 2025 $45.00->$50.00
  Streamco                 monthly  +   $54.00/yr  Mar 2025 $15.49->$17.99  Jan 2026 $17.99->$19.99
  Tunebox Music            monthly  +   $24.00/yr  Jul 2025 $10.99->$11.99  Sep 2026 $11.99->$12.99
  Warden Security Suite    annual   +   $20.00/yr  Dec 2025 $49.99->$69.99

Held price: Cloudlocker, Homewatch, Roadside Club
Variable (not scored): City Water Util
Renews soon: Warden Security Suite on 2026-12-19 (20 days) at $69.99
Renews soon: Photovault Pro Annual on 2027-02-14 (77 days) at $79.99
```

## How it works (offline mode, the default)

1. **Clean merchant names.** Rules strip bank noise (`POS PURCHASE`, `ACH DEBIT`, reference numbers, phone numbers, state codes, `.COM`) so `STREAMCO.COM 866-555-0110 CA` and `POS PURCHASE STREAMCO*MEMBERSHIP` group together.
2. **Find recurring charges.** A merchant counts as recurring when the median gap between charges is about a month, a quarter or a year, and (for monthly) it lands on roughly the same day each month. Groceries, fuel and restaurants drop out.
3. **Detect price changes.** Each charge is compared with the price level before it. A change of more than $0.50 and 2% is a step; a jump of 1.8x or more is tagged "promo ended". Bills that change most months (water, for example) are marked variable and not scored.
4. **Measure the creep.** For each service: (current price minus first price) times charges per year. The headline adds these up.

Everything is deterministic and runs without an API key.

## AI mode (optional)

```bash
export ANTHROPIC_API_KEY=...   # your own key, never committed
bill-creep my_export.csv --ai
```

Claude receives only the computed list (merchant names, cadences, price histories), never account numbers, balances or your other transactions. It returns a readable name and one question to ask for each of the top five, plus a short phone script for the biggest one. The model is set in one constant, `MODEL` in `billcreep/ai.py`. If the call fails, the offline report still prints.

## Limits

- It only sees what is in the export. A raise before your first exported month is invisible, so export as far back as your bank allows (24 months is a good start).
- A merchant that bills under two unrelated names may be split in two; two different merchants that share a first word may be merged. AI mode helps with names, not grouping.
- Annual charges need at least two renewals in the file to count.
- "Creep" compares with the first price in the file, which may have been a promo. The tool flags those, so you can judge whether the first price was ever realistic.
- This is a bill review aid. It is not financial advice.

## Tests

```bash
pip install -e '.[test]' && pytest -q
```

`scripts/make_sample.py` regenerates the synthetic sample. Every merchant in it is invented.

Built with Claude by Matt Alberts
