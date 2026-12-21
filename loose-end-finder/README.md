# Loose End Finder

![Loose End Finder dashboard running on the synthetic sample](docs/dashboard.jpg)

A problem in a shift log ends one of two ways. Somebody writes that it was fixed, or everybody stops writing about it. Loose End Finder reads the log, follows each problem from shift to shift, and lists the second kind: written up, never closed, never mentioned again.

It is for shift supervisors, unit engineers, reliability and maintenance planners, and anyone else who inherits a logbook.

Workbench #9. Advisory only: it reads a file and prints a list. It does not replace a shift handover, a work order system or a walk to the equipment.

## Quickstart

```bash
git clone https://github.com/drrockytop/LinkedIn
cd LinkedIn/loose-end-finder && pip install .
loose-ends sample
```

No API key, no internet, no dependencies beyond Python 3.9+. (Without installing: `python -m looseends sample` from this folder.)

## The dashboard

```bash
loose-ends sample --html dashboard.html
```

Open `dashboard.html` in any browser. It replays the log shift by shift. Each problem is a line with a dot for every write-up. It ends in a tick when someone closed it, or trails off as a dashed line when nobody did. Hit **Replay** to watch again. The page is one self-contained file with no external requests, built from the same numbers as the text report. It contains lines from your log, so share it the way you would share the log.

## Your own log

```bash
loose-ends run my_log.csv --csv problems.csv --html dashboard.html
```

The CSV needs two columns, `timestamp` (like `2026-11-16 06:40`) and `entry` (free text). Other columns are ignored.

| Option | Default | What it does |
| --- | --- | --- |
| `--quiet N` | 6 | shifts with no mention before an open problem counts as gone quiet |
| `--shift-hours H` | 12 | shift length |
| `--day-start H` | 6 | hour the first shift of the day starts |

## Sample output

```
Problems written up      32
Closed in writing        18  (typically 2 shifts after the first write-up)
Still being talked about 3
NEVER CLOSED, GONE QUIET 11  (34%)  no mention for 6+ shifts

LOOSE ENDS (most written up first, not a risk ranking)
  P-204A   leak         7 write-ups, silent 38 shifts  last: "Will monitor."
  E-310    plugging     5 write-ups, silent 33 shifts  last: "Passed to days."
  LV-2215  sticking     4 write-ups, silent 28 shifts  last: "Will monitor."
  ...

LAST WORDS BEFORE SILENCE
    5  will monitor
    3  passed to someone else
    2  work order written
    1  waiting on parts
```

Full output: [sample_output.txt](sample_output.txt).

## How it decides

1. It finds equipment tags (`P-204A`, `p204a`, `FT-1107`) and words for trouble: leak, vibration, plugging, sticking, passing, bad reading, high amps, running hot, or a general fault. Tag plus kind of trouble is one problem.
2. Later entries about the same tag and trouble join it. A routine mention ("sampled at P-204A discharge") does not.
3. It closes when an entry says so: replaced, repaired, back in service, reads normal, no leak. A sentence that also says "still", "not", "needs", "will" or "waiting" does not close anything. A written work order does not either: that is a request, not a fix.
4. An open problem with no mention for six shifts is a loose end.

When the wording is unclear the problem stays open. A false loose end costs one question at handover. A false closure hides a problem. The word lists are at the top of `looseends/core.py`; add the words your crews use.

## AI mode (optional)

```bash
export ANTHROPIC_API_KEY=...   # never commit it
loose-ends sample --ai
```

Rules match words. With `--ai`, Claude re-reads each loose end, says whether an entry probably did close it in words the rules missed, and writes one question for the next handover on the rest. **This sends the log lines of up to 12 loose ends to the Claude API**, including any names in them, so check your site's rules first. Nothing else from the log is sent. The model name is the `MODEL` constant in `looseends/ai.py`. If the key is missing or the call fails, the tool says so and the offline report still stands.

## Limits

- Advisory only. Silence in a log does not prove a problem is still there, or that it is gone. The fix may be in the work order system. Go and look.
- The ranking is by number of write-ups. It is not a risk ranking and must not be used to set safety priorities.
- Lines without an equipment tag are not tracked ("the pump by the tank is noisy").
- English only, and the rules know common plant phrasing. Expect misses on local slang and shorthand.
- It is a check on the log, not on people. It does not read or report who wrote what.
- The bundled log is synthetic: an invented unit with invented tags and entries. The rules and the sample have the same author, so the clean sample result is not an accuracy score. Regenerate it with `python scripts/make_sample.py`.

## Tests

```bash
pip install pytest==8.3.3
python -m pytest -q
```

Built with Claude by Matt Alberts. MIT license.
