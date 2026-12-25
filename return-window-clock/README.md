# Return Window Clock

![Return Window Clock dashboard running on the synthetic sample](docs/dashboard.jpg)

See which return deadlines close first, using the order emails you already have.

A store's holiday return banner says "return by January 15." The fine print says electronics get 15 days, marketplace sellers set their own rules, and some stores start the clock when the box arrives instead of when you paid. Return Window Clock reads a folder of saved order and delivery emails, applies each store's rules from a small CSV, and lists every item by the day its window closes. Then it tells you how much money is due back this week.

**Who it is for:** anyone with a pile of December orders, a closet of things they meant to send back, or gifts they bought early and are no longer sure about. It runs on your own machine. Nothing is uploaded unless you turn on AI mode.

Workbench #10.

## Quickstart

```bash
git clone https://github.com/drrockytop/LinkedIn
cd LinkedIn/return-window-clock && pip install .
return-clock sample --html dashboard.html
```

Python 3.9 or newer. No other dependencies. The sample runs as of Saturday, December 26, 2026, on a synthetic inbox of 12 emails from fictional stores.

## Open the dashboard

`--html PATH` writes one self-contained HTML file (no internet needed). Open `dashboard.html` in any browser. It replays the shopping season order by order, drops a "today" line, and then shows:

- the share of still-returnable money that closes in the next 7 days (ring gauge)
- every return window from order date to deadline, with the next 7 days shaded
- the next deadlines with days left and value
- items already closed, items the store's holiday window does not cover, and final-sale items
- the dollar amount that has to go back this week

Press **Replay** to watch it again.

## Sample output

```
Return Window Clock  (as of Sat Dec 26, 2026)
15 items in 9 orders. Still returnable: $1,354.
CLOSING IN 7 DAYS: 4 items, $686, last one Sat Jan 02. That is 51% of the money you can still get back.

deadline      left      value  item  [store]
!Sun Dec 27     1d        $24  Rugged phone case, clear  [KasePoint]
                               why: 14 days; clock starts at delivery (Dec 13); sold by KasePoint, so Bigcart's holiday window (to Jan 31) does not apply; marketplace seller: own policy
!Tue Dec 29     3d       $249  Over-ear noise-cancelling headphones  [Bolt & Byte Electronics]
                               why: 15 days (electronics); not covered by the store's holiday window (to Jan 15); electronics get 15 days all year
!Wed Dec 30     4d        $64  Mountain trilogy hardcover box set  [Fernwood Books]
                               why: 14 days; clock starts at delivery (Dec 16)
!Sat Jan 02     7d       $349  11-inch tablet, 128 GB  [Bolt & Byte Electronics]
                               why: 15 days (electronics); not covered by the store's holiday window (to Jan 15); electronics get 15 days all year
 Fri Jan 15    20d       $129  Down vest, spruce, M  [Northpine Outfitters]
 ...
```

## Use it on your own orders

1. Make a folder and save your order confirmations and delivery notices into it as `.txt` or `.eml` files. Most mail apps can save or export a message; copy-paste into a text file also works.
2. Write `policies.csv` next to the folder. One row per store, plus a row for any category with its own window:

```csv
store,category,days,starts,holiday_from,holiday_to,holiday_until,note
Bolt & Byte Electronics,*,30,order,2026-11-01,2026-12-24,2027-01-15,
Bolt & Byte Electronics,electronics,15,order,,,,electronics get 15 days all year
Fernwood Books,*,14,delivery,,,,
```

`starts` is `order` or `delivery`. The three holiday columns mean "orders placed between holiday_from and holiday_to can come back until holiday_until." Leave them blank where a category or seller is not covered. The `store` must match the name in the email's From line (or the "Sold by" seller).

3. Run `return-clock myorders --policies policies.csv --html dashboard.html`. Add `--today 2027-01-03` to see a future date, or `--json` for machine-readable output.

Offline mode reads two common layouts (`1 x Item    $12.00` and `Item: ... | Qty: 1 | Price: $12.00`) and guesses categories from keywords in `returnclock/core.py`. Anything it cannot read is listed as skipped.

## AI mode

```bash
export ANTHROPIC_API_KEY=...   # your own key; never commit it
return-clock myorders --policies policies.csv --ai
```

With `--ai`, emails the offline rules cannot read go to Claude, which returns the store, order number, dates and items as JSON and picks each item's category from the categories in your `policies.csv`. `--ai-all` sends every email. Claude only reads text; the deadline math stays in plain Python, so every date can be traced to a policy row. The model name is one constant, `MODEL`, in `returnclock/ai.py`. AI mode sends the email text to the Anthropic API; leave it off if that matters to you.

## Limits

- The tool knows only the rules you put in `policies.csv`. Store policies change every season and have exceptions (opened items, restocking fees, receipts, gift receipts, membership tiers). Check the store's current policy before you rely on a date.
- If a store counts from delivery and no delivery email is found, the tool counts from the order date (the earlier, safer date) and says so.
- Categories are keyword guesses in offline mode. Check the "why" line for anything closing soon.
- It does not track gift cards, price adjustments or warranties.
- The sample stores, orders, prices and policies are synthetic.

## Tests

```bash
pip install pytest==8.3.4 && python -m pytest -q
```

Built with Claude by Matt Alberts. MIT license.
