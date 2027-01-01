# Streak Break Finder

![Streak Break Finder dashboard running on the synthetic sample](docs/dashboard.jpg)

Find where your habits actually break, from a simple habit log.

Most habit trackers show a streak and a calendar full of checkmarks. They rarely answer the useful question: after you miss a day, how often do you come back the next day? And after you miss two in a row? Streak Break Finder reads a plain CSV log (one row per habit per day, with an optional note on why you skipped) and tells you:

- how often you were back the next day after one miss, after two in a row, and after three
- how many of your missed days sat inside long breaks (3 or more days in a row)
- which weekday you miss most
- why you missed, sorted from your own notes, and what started each long break

**Who it is for:** anyone who started a habit on January 1 and wants to see where it is likely to slip, or anyone who already keeps a habit log in a spreadsheet or app export. It runs on your own machine. Nothing is uploaded unless you turn on AI mode.

Workbench #12.

## Quickstart

```bash
git clone https://github.com/drrockytop/LinkedIn
cd LinkedIn/streak-break-finder && pip install .
streak-break sample --html dashboard.html
```

Python 3.9 or newer. No other dependencies. The sample is a synthetic log of four made-up habits over eight weeks (Mon Nov 2 to Sun Dec 27, 2026). You can also run it without installing: `python -m streakbreak sample`.

## Open the dashboard

`--html PATH` writes one self-contained HTML file (no internet needed). Open `dashboard.html` in any browser. It replays the log day by day, with a live feed of each miss and its note, and then shows:

- how often you came back the next day after two misses in a row (ring gauge)
- every check-in as a grid, with breaks of 3+ days in orange and labeled with their length
- comeback rates after 1, 2 and 3 misses, against a dashed line for your normal day
- why you missed, ranked, from your notes
- your worst weekday, your longest streaks, and what started the long breaks

Press **Replay** to watch it again.

## Sample output

```
Streak Break Finder  (Mon Nov 2 to Sun Dec 27, 2026 · 56 days · 4 habits)
224 check-ins, 149 done (67%), 75 missed.

AFTER ONE MISS:      back the next day 72% of the time (29 of 40).
AFTER TWO IN A ROW:  back the next day 27% of the time (3 of 11).
AFTER THREE IN A ROW: back the next day 50% of the time (4 of 8).
LONG BREAKS (3+ days): 8 breaks, 39 missed days, 52% of all misses.

habit                   done  longest  current  missed  breaks
Stretch 10 minutes       80%      11d       5d      11       1
Read 20 pages            64%       8d       8d      20       2
Spanish lesson           64%       9d       2d      20       2
Walk 30 minutes          57%      10d       0d      24       3

Worst weekday: Thu, missed 44% of check-ins (average 33%).

Why you missed (from your notes):
   19  Travel
   11  Work ran late
    9  Too tired
    7  Forgot
    6  Social plans
    2  Weather
   16  No note
    5  Unclear

What started the long breaks: Travel started 4 of 8.
```

## Use it on your own log

Save a CSV with these columns (the `note` column is optional):

```csv
date,habit,done,note
2027-01-01,Walk 30 minutes,1,
2027-01-02,Walk 30 minutes,0,rain all day
2027-01-02,Read 20 pages,yes,
```

- `date`: `YYYY-MM-DD` or `MM/DD/YYYY`
- `done`: `1`, `yes`, `y`, `x` or `done` for done; `0`, `no`, `n` or blank for missed
- A day with no row for a habit, between that habit's first and last row, counts as a miss with no note.

Then run `streak-break mylog.csv --html dashboard.html`. Add `--json` for machine-readable output. Most habit apps and any spreadsheet can export to this shape with a little column renaming.

Offline mode sorts notes into reasons with the keyword rules in `streakbreak/core.py` (`REASONS`). Edit that list to match how you write.

## AI mode

```bash
export ANTHROPIC_API_KEY=...   # your own key; never commit it
streak-break mylog.csv --ai
```

With `--ai`, every distinct skip note is sent to Claude in one request, and Claude sorts each one into the same reason list (plus "Other"). It handles notes the keyword rules miss, such as "inlaws in town" or "kid's recital ran long." Claude only reads the notes; the streak and comeback math stays in plain Python. The model name is one constant, `MODEL`, in `streakbreak/ai.py`. AI mode sends your notes to the Anthropic API; leave it off if that matters to you.

## How the numbers work

- A **run** is a stretch of missed days in a row for one habit.
- **Back after one miss** counts every run. It is a comeback when the run was exactly one day long and the next day was done. A run at the very end of the log, where the next day has not happened yet, is left out.
- **Back after two in a row** counts only runs of two or more days, and so on.
- A **long break** is a run of 3 or more days (`LONG_BREAK` in `core.py`).

## Limits

- It describes your log; it does not know why you missed beyond what your notes say. A small log gives small counts, so read "3 of 11" as 3 of 11, not as a law.
- It treats every habit as daily. Habits you do three times a week will look like lots of misses.
- Reason sorting in offline mode is keyword matching. Check the notes behind any surprising count.
- The sample habits, dates and notes are synthetic.

## Tests

```bash
pip install pytest==8.3.4 && python -m pytest -q
```

Built with Claude by Matt Alberts. MIT license.
