# eval: automated tests of The Grill's grader

This folder tests the grader that scores a mock interview on the 8 rubric skills. It uses no
human scores. Instead it checks the grader against itself: a weaker answer must score lower,
a reworded answer must score the same, a missing skill must be marked missing, and repeated
grading must give close scores. The results and what they mean are in
[docs/testing/grader-tests.md](../docs/testing/grader-tests.md).

The grader client copies the app exactly (`grade()` in `artifact/template.html`): the same
prompt, 3 passes per transcript, the same rules for combining them, the same rounding.

## Files

| File | What it does |
|---|---|
| `requirements.txt` | The two Python packages: `langsmith` and `anthropic` |
| `grader.py` | The grader client: builds the app's request, calls Claude, counts calls and cost, combines 3 passes like the app |
| `test_grader.py` | Unit tests of the combining and parsing rules. No API calls |
| `cases_src/<scenario>.json` | The hand-written material for each scenario: the base answer, the weak parts, the style rewrites |
| `make_cases.py` | Builds the 14 transcripts per scenario from `cases_src/` into `cases/`, and checks each one against the base |
| `cases/<scenario>/*.json` | The 56 test transcripts (4 scenarios x 14) |
| `build_dataset.py` | Creates or updates the LangSmith dataset `grill-grader-v1`. Safe to rerun |
| `run_eval.py` | The main experiment `grader-baseline-opus55` and its checks |
| `run_spread.py` | The spread experiment `grader-spread-opus55`: each base graded 10 times |
| `.cache/` | Not committed. `usage.json` (call count, tokens, cost), `calls.jsonl` (one line per call) and `results/` (every grading result and every check's cells) |

## Run it

You need two environment variables: `ANTHROPIC_API_KEY` and `LANGSMITH_API_KEY`.

```powershell
python -m pip install -r eval/requirements.txt
python -m unittest eval/test_grader.py
python eval/make_cases.py
python eval/build_dataset.py
python eval/run_eval.py
python eval/run_spread.py
```

`run_eval.py` makes about 168 API calls and `run_spread.py` 40. Neither runs an experiment that
already exists in LangSmith; to look at the results again without any API calls, add `--analyze`.

## Spending cap

Every call to Claude is counted in `.cache/usage.json`, across all scripts. The scripts stop once
450 calls have been made, or once the running cost reaches $18. Because up to 4 calls run at once,
a new call starts only if the cost so far, plus the average cost of a call for it and for each call
still running, stays under $18. Costs use Opus 5.5 prices per million tokens: input $4, output $20,
cache write $5, cache read $0.20. A call refused for the account's spend limit is not retried: the
run stops. Rate limits, server errors and network errors get up to 3 retries with backoff, and each
attempt counts as a call. Delete `.cache/usage.json` to start a new count.
