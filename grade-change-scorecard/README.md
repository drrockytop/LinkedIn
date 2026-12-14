# Grade Change Scorecard

![Grade Change Scorecard dashboard running on the synthetic sample](docs/dashboard.jpg)

Every time a paper machine switches grades, it makes paper nobody can sell until basis weight and moisture settle on the new target. Grade Change Scorecard reads a week of scanner data, times every grade change to on-spec, and compares each change with the best run of the **same** change on the **same** machine. The gap is off-spec paper the machine has already shown it can avoid.

It is for paper machine superintendents, process engineers, production managers and shift leads who want a short list for the morning meeting: which change to look at, and which run to learn from.

Workbench #7. Advisory only: it reads a file and prints a report. It does not touch the control system.

## Quickstart

```bash
git clone https://github.com/drrockytop/LinkedIn
cd LinkedIn/grade-change-scorecard && pip install .
grade-scorecard sample
```

No API key, no internet, no dependencies beyond Python 3.9+. (Without installing: `python -m gradescore sample` from this folder.)

## The dashboard

```bash
grade-scorecard sample --html dashboard.html
```

Open `dashboard.html` in any browser. It replays the week with a sweeping cursor, lights up each grade change as it happens, then reveals the scorecard and lands on the avoidable tons. Hit **Replay** to watch again. The page is one self-contained file with no external requests, built from the same numbers as the text report.

## Your own data

```bash
grade-scorecard run my_scanner_log.csv --grades my_grades.csv --csv changes.csv --html dashboard.html
```

- **Scanner log**: `timestamp, grade, basis_weight_gsm, moisture_pct`, plus optional `machine` and `crew`. One row per scanner average (2 to 5 minutes works well). `grade` is the grade the machine is making or changing to, as your order system or QCS logs it.
- **Grade table**: `grade, bw_target, bw_tol, moisture_target, moisture_tol, tons_per_hour`.

A change starts at the first row with the new grade. It ends when basis weight **and** moisture have both held inside the new grade's tolerance for 10 minutes (`SETTLE_MIN` in `core.py`). Off-spec tons are minutes times the new grade's tons per hour. Avoidable tons for a run are its minutes beyond the best run of the same pair; pairs seen only once have no comparison and count zero.

## Sample output

```
GRADE CHANGE SCORECARD  PM3  (synthetic sample)
2026-11-30 06:00 to 2026-12-07 05:58  (7.0 days, 2-min samples)

Grade changes            15
Time to on spec          7.4 h  (avg 29 min per change)
Off-spec paper           327 t during changes, 50 t outside them
Avoidable                102 t (31% of change off-spec)  = each change matched to its own best run

CHANGE PAIRS (ranked by avoidable tons)
  pair               runs    avg   best  worst  avoid t
  LB-150 > LB-186       3    51m    22m    68m     67.4
  LB-127 > LB-150       3    23m    18m    32m     12.0
  LB-186 > LB-150       2    28m    22m    34m      9.0
  ...

FIRST LOOK (top pairs)
  LB-150 > LB-186: best 22 min (Thu 18:00, crew D), slowest 68 min (Tue 03:00, crew B)
    Moisture settled last on 2 of 3 runs. Compare the dryer steam ramp of the best run with the slowest.
```

Full output: [sample_output.txt](sample_output.txt).

## AI mode (optional)

```bash
export ANTHROPIC_API_KEY=...   # never commit it
grade-scorecard sample --ai
```

The offline scorecard runs first. With `--ai`, the computed summary (pairs, minutes, tons, which variable settled last, overshoot) is sent to Claude, which writes a six-line brief for the production meeting: which pairs to discuss, what differs between best and slowest runs, and one question for the crews on each. The raw scanner log is never sent. The model name is the `MODEL` constant in `gradescore/ai.py`. If the key is missing or the call fails, the tool says so and the offline report still stands.

## Limits

- Advisory only. Findings are prompts for a conversation, not control settings. Any change to a grade change procedure goes through your mill's own review and management of change.
- "Best run" is the best in the file you give it. One lucky run can set a high bar; look at the runs before treating the gap as a target.
- Only basis weight and moisture are checked. Caliper, ash, formation, sheet breaks and speed changes are out of scope.
- The first-look rules are simple heuristics (which variable settled last, whether basis weight overshot).
- The bundled data is synthetic: a fictional machine, PM3, with made-up grades. Regenerate it with `python scripts/make_sample.py`.

## Tests

```bash
pip install pytest==8.3.3
python -m pytest -q
```

Built with Claude by Matt Alberts. MIT license.
