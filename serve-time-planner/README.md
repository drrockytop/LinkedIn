# Serve Time Planner

Back-schedule a big home meal from the time you want to eat. You list each dish's steps, and the planner works backward from serving time the way a plant scheduler works backward from a due date, while respecting the limits that actually break holiday dinners:

- **Oven racks**: a turkey that fills both racks blocks everything else.
- **Oven temperature**: two dishes can share the oven only if their temperatures are within 25F (adjustable).
- **Burners**: four by default.
- **Hands**: one cook can only peel, mash, or carve one thing at a time.

It prints a step-by-step timeline, an oven setpoint schedule (when to preheat, raise, lower, turn off), and findings: dishes that must start before you are up, dishes that will sit too long, and items cooking at a compromise temperature.

For anyone hosting Thanksgiving, Christmas, or any dinner where "it all has to come out at once."

## Quickstart

```bash
git clone https://github.com/drrockytop/LinkedIn.git
cd LinkedIn/serve-time-planner
python3 -m servetime plan sample
```

Python 3.10+ and nothing else. The sample is a synthetic 8-dish holiday menu.

## Sample output

```
SERVE TIME PLAN  serve 17:00  kitchen opens 09:00
2 oven racks, 4 burners, 1 cook(s)

TIME          WHERE        DISH: STEP
12:00-12:20   hands        Stuffing: Assemble
12:05-12:20   oven 425F    Pumpkin pie: Bake hot
12:20-13:05   oven 350F    Pumpkin pie: Bake low
12:20-13:05   oven 350F    Stuffing: Bake covered
12:45-13:05   hands        Roast turkey: Season and truss
13:05-15:05   -            Pumpkin pie: Cool
13:05-16:05   oven 325F x2 Roast turkey: Roast
14:45-15:00   burner       Cranberry sauce: Simmer
15:00-17:00   -            Cranberry sauce: Chill
15:50-16:10   hands        Mashed potatoes: Peel and cut
16:05-16:45   -            Roast turkey: Rest under foil
16:10-16:35   burner       Mashed potatoes: Boil
16:15-16:30   hands        Green bean casserole: Assemble
16:30-17:00   oven 350F    Green bean casserole: Bake
16:35-16:45   hands        Mashed potatoes: Mash
16:45-17:00   oven 375F    Dinner rolls: Bake
16:45-17:00   burner       Gravy: Whisk and simmer
16:45-17:00   hands        Roast turkey: Carve

OVEN
11:50         preheat to 425F
12:20         lower to 350F
13:05         lower to 325F
16:05         raise to 350F, allow heat-up
17:00         off

FINDINGS
WARN  Stuffing: done at 13:05 and waits 235 min; it holds about 20. Plan
      to rewarm or keep warm.
INFO  Dinner rolls: 'Bake' wants 375F but shares the oven at 350F from
      16:45. Check doneness early or late.

0 issue(s), 1 warning(s), 1 note(s)
```

The planner found the real problem with this menu: the turkey needs both racks from 13:05 to 16:05, and the last half hour before dinner is already full with green beans and rolls. Stuffing has nowhere to go but before the turkey, so it is done hours early. The fix is a decision for the cook: make it ahead and rewarm it, bake it in a second oven, or shrink the turkey's footprint.

## Your own meal

Write a CSV, one row per step, steps in cooking order within each dish:

```
dish,step,minutes,resource,temp_f,racks,hold_min
Roast turkey,Roast,180,oven,325,2,15
Roast turkey,Rest under foil,40,passive,,,
Dinner rolls,Bake,15,oven,375,1,10
```

| Column | Meaning |
|---|---|
| resource | `oven`, `burner`, `hands` (active work), or `passive` (rest, cool, chill, rise) |
| temp_f | oven temperature in Fahrenheit, oven steps only |
| racks | oven racks the step uses, default 1 |
| hold_min | how long the finished dish can wait before serving, set once per dish, default 15 |

```bash
python3 -m servetime plan my_meal.csv --serve 18:30 --start 08:00 --racks 2 --burners 4 --cooks 2
```

Options: `--tolerance 25` (degrees F two dishes may differ and still share the oven), `--json` for machine-readable output, `--strict` to exit 1 when any ISSUE is found.

Times are rounded up to 5-minute slots.

## From recipe text to CSV

`parse` turns pasted recipes into a starting CSV. Put each dish title on its own line (add `(hold 20 min)` if you know it), with numbered or bulleted steps under it.

```bash
python3 -m servetime parse sample -o steps.csv          # offline rules
python3 -m servetime parse my_recipes.txt -o steps.csv --ai   # Claude
```

The offline parser uses keyword and pattern rules: it reads times ("20 to 25 minutes", "1 hour 30 minutes"), oven temperatures (carried forward from "Preheat oven to 425F"), and words like bake, simmer, rest, and chill to pick the resource. Lines with no time are skipped and listed. Always review the CSV before planning.

## AI mode

`parse --ai` sends your recipe text to the Claude API and asks for the same CSV columns. Claude handles messier text: steps with no explicit resource, hold times it can estimate, recipes written as paragraphs. Every row is checked by the same validator the offline mode uses before anything is written, and the scheduling itself never uses AI.

```bash
export ANTHROPIC_API_KEY=your-key-here
python3 -m servetime parse my_recipes.txt -o steps.csv --ai
```

The model name is the `MODEL` constant in `servetime/ai.py`. The key is read from the environment only and is never written to disk.

## Tests

```bash
pip install -e ".[dev]"
python3 -m pytest
```

26 tests cover rack and temperature sharing, burner and cook limits, passive steps staying attached to the step before them, hold warnings, kitchen-start issues, the oven timeline, the parser, AI reply validation, and the CLI.

## Limits

- It plans; it does not cook. Times come from your recipes, and real ovens run hot or cold.
- Hold times are about quality, not food safety. Follow food-safety guidance for how long cooked food may sit out, and check internal temperatures with a thermometer.
- It does not add heat-up time when the oven must be raised between dishes; the timeline flags each raise so you can plan for it.
- Two dishes at a shared temperature may need more or less time. The INFO notes call these out.
- Dependencies across dishes (gravy needing turkey drippings) are not modeled. Put such steps in the same dish if order matters.
- One oven only. A second oven, slow cooker, or air fryer is not modeled; leave those dishes out of the CSV or list their steps as `passive`.
- All sample data is synthetic.

## License

MIT. See LICENSE.

Built with Claude by Matt Alberts
