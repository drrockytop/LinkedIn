# Repair Bay Backtrace

![Repair Bay Backtrace dashboard on the synthetic Line A sample](docs/dashboard.jpg)

Trace end-of-line repair notes back to the station that most likely caused them, and flag the defects that keep repeating.

In a vehicle assembly plant, the repair bay, water test, roll and brake, and final audit all write free-text notes: "LH fr wheel nut no torque mark", "w/s leaking at upper RH corner", "IP harn conn n/s". The notes say what was fixed. They rarely say which station needs to hear about it, and a repeat can run for a shift before anyone connects the dots.

Repair Bay Backtrace reads a repair log CSV and prints a one-page brief:

- each note mapped to a responsible station, with a confidence level
- a Pareto of repair notes by responsible station
- repeat defects (the same station and part several times inside a window of units), marked ACTIVE if still happening at the end of the log
- a review queue of notes the rules could not place

It is for quality engineers, area managers, and repair-bay leads who want the feedback loop to the line to be faster than the next daily quality meeting.

## Quickstart

```bash
git clone https://github.com/drrockytop/LinkedIn
cd LinkedIn/repair-bay-backtrace && pip install -e .
backtrace sample
```

No API key and no third-party packages are needed. Python 3.9 or newer. (`python -m backtrace sample` also works without installing.)

Run it on your own log:

```bash
backtrace run my_repairs.csv --csv classified.csv
```

The CSV needs columns `seq`, `shift`, `found_at`, `note` (a `timestamp` column is optional). `seq` is the build sequence or any whole-number unit counter.

## Dashboard

Add `--html dashboard.html` to any run to also write a self-contained dashboard page. It replays the log unit by unit, dropping each note into its station lane so repeat clusters stand out, then holds on the brief: notes traced, repeat defects, the station Pareto, match confidence, the review queue, and the one repeat to feed back now. Open it in any browser; it makes no network requests.

```bash
backtrace sample --html dashboard.html
```

## Sample output

Real output from `backtrace sample` on the bundled synthetic log (`backtrace/data/repair_log_sample.csv`):

```
REPAIR BAY BACKTRACE | Line A synthetic sample
80 repair notes across units 10410-10638 (229 units)
Mapped to a station: 71 of 80 (high 66, medium 4, low 1)

RESPONSIBLE STATION PARETO
  code station                           notes  share   cum
  T3   Trim 3 - Glass and seals             10    14%   14%  ######
  C2   Chassis 2 - Suspension                9    13%   27%  #####
  C3   Chassis 3 - Wheels and tires          8    11%   38%  #####
  B1   Body - Closure fit                    7    10%   48%  ####
  T1   Trim 1 - IP and harness               7    10%   58%  ####
  T2   Trim 2 - Door line                    7    10%   68%  ####
  F1   Final 1 - Fluid fill                  6     8%   76%  ###
  F2   Final 2 - Seats and console           6     8%   85%  ###
  P1   Paint - Topcoat                       6     8%   93%  ###
  C1   Chassis 1 - Brake and fuel lines      5     7%  100%  ###

REPEAT DEFECTS (3+ hits inside 30 units)
  ACTIVE C3  wheel nut / no torque mark      6x  units 10603-10638  last B shift
  quiet  T3  door seal / not seated          4x  units 10420-10446  last A shift
  -> Feed back now: C3 (wheel nut)

REVIEW QUEUE (10 notes the rules could not place with confidence)
  10421  --   backup camera no image
  10447  --   ABS light on at start
  10463  --   loose clip rattling somewhere RR
  10464  C2?  wind noise RH side over 50
  10477  --   LH headlamp aim high
  10517  --   pulls right at 40 mph
  10550  --   scratch on LH quarter, light
  10579  --   missing owner manual
  10600  --   grease smear on headliner
  10604  --   trim scuff on b-pillar

Advisory only. Station mapping is a starting point for the quality feedback
conversation. It does not replace containment, root cause work, or your
plant's quality procedures.
```

The sample log is synthetic. "Line A", its stations and every note were made up for this demo (`scripts/make_sample.py` regenerates it with a fixed seed).

## How it works

Offline mode (default) is plain rules in `backtrace/rules.py`:

1. Shop shorthand is expanded (`lh` to left, `conn` to connector, `n/s` to not seated, `w/s` to windshield, and so on).
2. Each station has part words and defect words. A note scores highest for the station whose part word it contains, plus a defect word. The longest match wins, so "door seal not seated" goes to Glass and seals, not Closure fit.
3. Confidence: high = part and defect matched, medium = part only (or a paint defect that names its own station), low = defect only, none = nothing matched.
4. Repeats group notes by station and part, so "loose" and "no torque mark" on the same wheel nut count together. A group is a repeat when it hits 3 times inside 30 consecutive units, and ACTIVE when its last hit is in the final 20 units of the log. All three numbers are constants at the top of `rules.py`.

To use it on a real line, replace the station map and word lists in `rules.py` with your own. That file is the only part that knows anything about a plant.

## AI mode (optional)

```bash
export ANTHROPIC_API_KEY=...   # your own key; never commit it
backtrace sample --ai
```

With `--ai`, only the review-queue notes (up to 60) are sent to Claude with your station list. Claude must answer with a station code from that list or UNKNOWN. Codes outside the list, bad indexes, and malformed replies are discarded, and placed notes are tagged `ai` so you can see which calls came from the model. The model name is the `MODEL` constant in `backtrace/ai.py`. The call uses the Python standard library, so there is nothing extra to install. If the key is missing or the API fails, the report still prints in offline mode.

## Tests

```bash
pip install -e ".[dev]"
pytest
```

## Limits

- Advisory only. This tool reads a file and prints a report. It does not hold units, trigger containment, or change any system. A person decides what gets fed back and to whom.
- Rule matching is keyword-based. Notes about symptoms without a part ("pulls right", "squeak behind dash") land in the review queue on purpose.
- "Responsible station" is the station most likely to have installed the part named in the note. Supplier defects, handling damage, and design issues need a person to sort out.
- Unit count assumes `seq` has no gaps for units that were built but had no repair.
- Notes sent in AI mode leave your machine. Check your plant's data rules before using it on real logs.

Built with Claude by Matt Alberts.
