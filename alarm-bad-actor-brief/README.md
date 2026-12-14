# Alarm Bad-Actor Brief

Workbench #2 (rebuilt). Find the few alarms making most of the console noise, and walk into the rationalization meeting with a one-page brief.

![Alarm Bad-Actor Brief dashboard on the synthetic sample week](docs/dashboard.jpg)

Point it at a CSV alarm journal from one operator console. It reports:

- the top bad actors, with each tag's share and cumulative share of all alarms
- flood episodes (10 or more alarms in a 10-minute window, back-to-back windows merged)
- chattering tags (3 or more alarms on one tag inside 60 s)
- standing alarms (in alarm for 24 h or more)
- consequential pairs (tag B alarms within 10 s after tag A at least 80% of the time)
- the priority mix against the common ~80/15/5 Low/Medium/High guidance
- a rule-based "first look" note per bad actor, written as a question for the meeting

It is for console operators, alarm management coordinators, and process control engineers who would otherwise build the same pivot tables by hand. Plain Python, standard library only.

**Advisory only.** It reads a file and prints a report. It does not connect to a control system, and it never changes, shelves, or suppresses an alarm. Every change it prompts goes through your operations review and management of change (MOC) process.

## Quickstart

```bash
git clone https://github.com/drrockytop/LinkedIn
cd LinkedIn/alarm-bad-actor-brief && pip install -e .
alarm-brief sample
```

Python 3.10 or newer. No runtime dependencies.

## Sample output

From the bundled synthetic journal (`alarmbrief/sample_journal.csv`, an invented crude unit console, seeded and reproducible with `tools/make_sample.py`):

```text
ALARM BAD-ACTOR BRIEF  sample_journal.csv (synthetic)
2027-03-01 to 2027-03-07 (7.0 days), 715 alarms, 43 tags
Avg 0.71 per 10 min (ok)   peak 25 in one 10 min
Top 10 tags = 85.0% of all alarms

BAD ACTORS
   # Tag       Count  Share    Cum   MedOn  First look
   1 LI-2104     284  39.7%  39.7%      4s  chattering: review deadband / off-delay
                                            short-lived: review on-delay
   2 TI-3307     154  21.5%  61.3%      4s  short-lived: review on-delay
   ...
FLOODS (>= 10 alarms per 10 min)
  Fri 03-05 14:00-14:20  45 alarms  led by XA-8001, PI-8010, PI-8020

STANDING (>= 24 h in alarm)
  PDI-4410   140.8h  Filter F-441 dP high  (still active)
  LAL-5502   110.3h  Slop drum level low  (still active)

CONSEQUENTIAL PAIRS
  FI-1201 -> FI-1202  91% of 35 within 10 s

PRIORITY MIX (actual vs ~target)
  Low 31% vs 80%   Medium 45% vs 15%   High 24% vs 5%
```

The full run is in `sample_output.txt`. The average rate reads acceptable, yet two tags carry 61% of every alarm the operator saw that week.

## Your own journal

Export one console's alarm journal to CSV with these columns (extra columns are ignored):

| column | meaning |
| --- | --- |
| `timestamp` | `YYYY-MM-DD HH:MM:SS` |
| `tag` | alarm tag or point name |
| `state` | `ALM` (into alarm) or `RTN` (return to normal); other states such as `ACK` are ignored |
| `priority` | `Low`, `Medium` or `High` |
| `description` | optional |

Lines starting with `#` are skipped. Then:

```bash
alarm-brief journal.csv              # text brief
alarm-brief journal.csv --top 20     # longer bad-actor list
alarm-brief journal.csv --json       # machine-readable
```

Add `--html dashboard.html` to any run to also write a self-contained dashboard page: it replays the journal hour by hour, then holds on the brief (KPIs, alarms per hour with floods marked, the bad-actor Pareto, standing, chattering and priority mix). Open it in any browser; it makes no network requests.

Thresholds live at the top of `alarmbrief/core.py`. Set them to match your site's alarm philosophy.

## AI mode (optional)

```bash
export ANTHROPIC_API_KEY=...        # never commit this
alarm-brief journal.csv --ai
```

`--ai` sends only the computed summary (counts, tags, descriptions, the numbers in the brief) to the Claude API, never the raw journal. Claude drafts a meeting worklist: a likely hypothesis for each top bad actor, the question to ask operations, and what evidence to bring. The prompt forbids recommending that any alarm be disabled, bypassed, shelved or suppressed, and forbids setpoint values. The model is one constant, `MODEL`, in `alarmbrief/ai.py`. Treat the worklist as a draft for your team.

## Limits

- One console per file. Windows are fixed 10-minute blocks on the clock, so a flood that straddles two windows is counted per window, then merged.
- Shelved, suppressed and out-of-service states are not modeled. Re-alarms while a tag is already active are counted as alarms, the way most journals log them.
- "First look" notes come from timing and counts only. They do not know your process, your alarm philosophy, or why an alarm exists.
- Thresholds are review defaults drawn from commonly cited ISA-18.2 and EEMUA 191 practice, not quotations of any standard clause.
- Advisory only. A person decides every change, under MOC.

## Development

```bash
pip install -e ".[dev]"
pytest
python tools/make_sample.py > alarmbrief/sample_journal.csv   # regenerate synthetic data
```

Built with Claude by Matt Alberts. MIT license.
