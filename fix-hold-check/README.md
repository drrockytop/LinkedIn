# Fix Hold Check

![Fix Hold Check dashboard running on the synthetic sample](docs/dashboard.jpg)

**Did the fix hold?** Fix Hold Check reads two files most plants already have: the corrective-action log (8D, CAPA, QRQC, whatever you call it) and the defect log. It sorts every corrective action by how strong the fix was, from error-proofing down to "retrained the operator", and then checks whether the same defect at the same station came back.

It is for quality engineers, area managers and plant leaders who sit in the weekly quality review and suspect the same defects keep coming back under new CA numbers.

**Advisory only.** It reads two CSV files and prints a report. It changes nothing on the line and makes no decision. A person reviews every finding.

## Quickstart (under 5 minutes)

```bash
git clone https://github.com/drrockytop/LinkedIn
cd LinkedIn/fix-hold-check && pip install -e .
fix-hold sample
```

No API key and no third-party packages. Python 3.9 or newer. (`python -m fixhold sample` works without installing.)

## Open the dashboard

```bash
fix-hold sample --html dashboard.html
```

Open `dashboard.html` in any browser. It is one self-contained file with no external requests. It replays the year: defects per week, each corrective action landing on its lane as it closes, and turning orange on the day its defect ran back up to half its old rate. Then it shows the results. Press **Replay** to watch again.

## Run it on your own data

```bash
fix-hold run my_cas.csv my_defects.csv --html dashboard.html --csv scored.csv
```

`my_cas.csv` needs `ca_id,opened,closed,station,defect,root_cause,action` (dates as YYYY-MM-DD).
`my_defects.csv` needs `date,station,defect` and an optional `qty`.
Station and defect must be written the same way in both files (case does not matter).

## How it decides

1. **Fix strength.** Rules read the action text and assign the strongest fix it names, adapted from the CAPA effectiveness hierarchy (eliminate, replace or automate, simplify, detect), with training kept as its own level because that hierarchy does not count it:
   `Error-proof` > `Automate` > `Simplify` > `Inspect` > `Retrain only` > `Unclear`.
   "Retrained crew and added an hourly gauge check" counts as `Inspect`.
2. **Did it come back?** It compares the 90 days before the CA opened with the 90 days after it closed. If the defect ran at **half its old rate or more**, the fix **came back**. Fixes closed less than 90 days before the end of the log are marked **too new** and left out of the rates. Change the window with `--window`; the 50% line is `BACK_RATIO` in `fixhold/core.py`.
3. **First look.** Each CA that came back gets one review question for the quality meeting, such as "Training was the only change and it came back. What would make the miss impossible or visible?" These are questions, never instructions.

## Sample output (synthetic data)

```text
FIX HOLD CHECK  sample (synthetic)
2026-01-05 to 2026-12-17 | 52 corrective actions | 423 defects logged | window 90 days

A fix 'came back' if, in the 90 days after closure, the defect ran at 50% or more of its rate in the 90 days before the CA opened.
Came back: 33 of 47 scored (70%). 5 closed too recently to score.
Retrain-only fixes: 14 of 16 came back (88%).
Error-proof and automate fixes: 1 of 10 came back (10%).
Median days from closure to the first repeat: 7.
Root cause names a person in 29 CAs; 21 of those got only training or no clear change.

BY FIX TYPE (strongest first)       scored  came back  rate  too new
  Error-proof                          6          0    0%        1
  Automate                             4          1   25%        1
  Simplify                             5          4   80%        1
  Inspect                             12         11   92%        1
  Retrain only                        16         14   88%        0
  Unclear                              4          3   75%        1
```

The full run is in [`sample_output.txt`](sample_output.txt). The sample is a fictional trim-and-final assembly area made by `scripts/make_sample.py` (fixed seed). It is synthetic: no real plant, supplier or company data. The generator only sets how often each defect keeps happening; whether a fix held is computed by the tool from the two files.

## AI mode (optional)

```bash
export ANTHROPIC_API_KEY=...   # never commit it
fix-hold sample --ai
```

Claude re-reads the action text the rules marked `Unclear` and writes one review question for each CA that came back. **What is sent:** the ID, station, defect, root cause, action text and before/after counts of up to 12 CAs. The came-back math stays in Python. The model is set in `MODEL` in `fixhold/ai.py`. If the call fails, the offline report still prints.

## Other options

- `--csv PATH` writes every CA with its level, status, before/after counts and first-look question.
- `--json` prints the headline numbers.

## Tests

```bash
pip install -e ".[dev]" && pytest -q
```

## Limits

- Keyword rules read short action text. Unusual wording lands in `Unclear`; check those or use `--ai`.
- A drop in defects can come from a volume change, a model change or a downstream fix. The tool compares counts, not causes.
- Defects found at an added inspection still count as the same defect. That is on purpose: inspection catches the miss, it does not stop it.
- Station and defect names must match across files.
- Small numbers: a level with 4 scored CAs gives a rate, not a verdict.
- Advisory only. Use it to pick which CAs to reopen in review. It does not replace your quality system, your problem-solving process or the judgment of the people who own the line.

Built with Claude by Matt Alberts. MIT license.
