# Trip Gap Check

Workbench #3. Find the gaps and booking mistakes in a trip itinerary before you leave.

You list your bookings (flights, trains, hotels, rental car, dinners and tours) in a small CSV. Trip Gap Check lays out where you sleep each night and flags the mistakes that usually surface at a front desk or a rental counter:

- a night with no lodging, often a hotel booked one day off
- two stays booked for the same night
- a hotel check-in on a night you will be somewhere else (no-show risk)
- connections that are too tight, or that switch airports in the same city
- travel gaps, where you arrive in one city and the next leg leaves from another
- a rental car due back after your flight out has left
- a dinner or tour booked in a city you have already left

It is for anyone planning a multi-stop trip from several confirmation emails. Time zones are handled per booking, so an overnight flight from Atlanta to Lisbon counts as the night it actually covers.

## Quickstart

```bash
git clone https://github.com/drrockytop/LinkedIn
cd LinkedIn/trip-gap-check && pip install -e .
trip-gap-check check sample
```

Python 3.10 or newer. The only runtime dependency is `tzdata` (time zone data for systems that lack it).

## Sample output

From the bundled synthetic trip (`tripgapcheck/sample_trip.csv`, invented bookings):

```text
TRIP GAP CHECK  sample_trip.csv (synthetic)
9 bookings, Fri 09 Apr to Fri 16 Apr, 7 nights
4 issues, 0 to check, 1 info

NIGHTS
  Fri 09 Apr  In transit  flight ATL->LIS
  Sat 10 Apr  Lisbon      Casa Alfama
  Sun 11 Apr  Lisbon      Casa Alfama
  Mon 12 Apr  Lisbon      Casa Alfama
  Tue 13 Apr  Porto       NO BOOKING
  Wed 14 Apr  Porto       Ribeira Guesthouse
  Thu 15 Apr  Porto       Ribeira Guesthouse

FINDINGS
ISSUE Wrong city: Fado dinner
      Booked in Lisbon Tue 13 Apr 20:00, but you will be in
      Porto.
ISSUE No place to sleep Tue 13 Apr
      You will be in Porto with no booking. Ribeira Guesthouse
      check-in is Wed 14 Apr: check the date.
ISSUE Airport change LGW->LHR in 2h30
      Bags, transfer, security again. Allow at least 3h00.
ISSUE Car due back after you leave Porto
      Return Fri 16 Apr 10:00, but flight OPO->LGW departs Fri
      16 Apr 06:10.
INFO  Early arrival in Lisbon
      Land 08:05, check-in 15:00 (6h55 wait). Ask for bag drop
      or early check-in.
```

## Your own trip

Copy `tripgapcheck/sample_trip.csv` and replace the rows. Columns:

| column | meaning |
| --- | --- |
| `kind` | `flight`, `train`, `bus`, `ferry`, `drive`, `hotel`, `car` or `activity` |
| `start`, `end` | local time, `YYYY-MM-DD HH:MM` (hotels: check-in and check-out; cars: pickup and return) |
| `start_tz`, `end_tz` | IANA zone, e.g. `Europe/Lisbon`; `end_tz` defaults to `start_tz` |
| `origin`, `destination` | `City/CODE` for airports and stations (`London/LHR`), plain `City` otherwise |
| `ref`, `notes` | names, flight numbers, anything you want |

Rows whose `kind` starts with `#` are ignored. Then:

```bash
trip-gap-check check my_trip.csv            # text report
trip-gap-check check my_trip.csv --json     # machine-readable
trip-gap-check check my_trip.csv --min-airport-change 240 --strict
```

`--strict` exits with code 1 when any ISSUE is found. Connection thresholds default to 60 minutes at the same airport or station and 180 minutes to change airports in one city.

## AI mode (optional)

Typing the CSV is the slow part. AI mode turns pasted confirmation emails into the CSV for you:

```bash
export ANTHROPIC_API_KEY=...        # never commit this
trip-gap-check parse samples/confirmations_sample.txt -o my_trip.csv
trip-gap-check check my_trip.csv
```

`parse` sends the text file to the Claude API (model set by `MODEL` in `tripgapcheck/ai.py`), asks for rows in the exact column format, and validates every row with the same parser the checker uses. If anything fails to validate, it stops and tells you. The key is read from the environment only and never written anywhere. The checks themselves are always offline and deterministic: AI mode only does data entry.

Review the generated CSV before trusting it. A model can misread a date the same way a person can, and this tool exists to catch exactly that kind of slip.

## Limits

- It checks the bookings you give it. It does not look up flight status, schedules, prices, or real-world travel times between airports.
- "City" matching is by name, so `Lisboa` and `Lisbon` are different cities. Use one spelling.
- Airport-change thresholds are rules of thumb you can adjust, not airline minimum connection times. Separate tickets carry extra risk the tool cannot see.
- Location is inferred from transport legs only. A day trip by car is not tracked as a change of city.
- Personal planning aid only. Confirm anything important with the airline, hotel or rental company.

## Development

```bash
pip install -e ".[dev]"
pytest
```

Built with Claude by Matt Alberts. MIT license.
