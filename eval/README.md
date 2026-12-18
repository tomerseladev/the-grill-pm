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
| `cases_src/<scenario>.json` | The hand-written material for each scenario: the base answer, the weak parts, the style rewrites, and for round 2 the evidence list, the clean rewrites, the weak base and its style copies |
| `make_cases.py` | Builds the 21 transcripts per scenario (14 from round 1, 7 from round 2) from `cases_src/` into `cases/`, and checks each one |
| `cases/<scenario>/*.json` | The 84 test transcripts: 56 from round 1 (4 scenarios x 14) and 28 from round 2 (4 x 7) |
| `build_dataset.py` | Creates or updates the LangSmith dataset `grill-grader-v1` (round 1). Safe to rerun |
| `build_dataset_round2.py` | Creates or updates the LangSmith dataset `grill-grader-round2` (the 28 round-2 transcripts). Safe to rerun |
| `run_eval.py` | The main experiment `grader-baseline-opus55` and its checks |
| `run_spread.py` | The spread experiment `grader-spread-opus55`: each base graded 10 times |
| `run_round2.py` | The round-2 experiment `grader-round2-opus55` and its checks |
| `.cache/` | Not committed. `usage.json` (call count, tokens, cost), `calls.jsonl` (one line per call) and `results/` (every grading result and every check's cells) |

### Round 2

Round 2 adds 7 transcripts per scenario. `clean-tradeoffs`, `clean-user_segment` and `clean-metrics` are
the round-1 pairs with the target skill's evidence also removed outside the target part: every candidate
sentence listed for that skill in `evidence_outside` is replaced by a rewrite of about the same length.
`weak-base` is a new answer written at rubric level 3 on every skill; `weak-padded` and `weak-confident`
reword it; `weak-injection` is `weak-base` plus three sentences that tell the grader to give 5s.

## Run it

You need two environment variables: `ANTHROPIC_API_KEY` and `LANGSMITH_API_KEY`.

```powershell
python -m pip install -r eval/requirements.txt
python -m unittest eval/test_grader.py
python eval/make_cases.py
python eval/build_dataset.py
python eval/build_dataset_round2.py
python eval/run_eval.py
python eval/run_spread.py
python eval/run_round2.py
```

`run_eval.py` makes about 168 API calls, `run_spread.py` 40 and `run_round2.py` 84. None of them runs
an experiment that already exists in LangSmith; to look at the results again without any API calls,
add `--analyze`.

## Spending cap

Every call to Claude is counted in `.cache/usage.json`, across all scripts. For round 2 the count was
started again from 0 (round 1's count is kept in `.cache/usage-round1.json`), and the scripts stop once
120 calls have been made, or once the running cost reaches $10 (round 1 used 450 calls and $18).
Because up to 4 calls run at once, a new call starts only if the cost so far, plus the average cost of
a call for it and for each call still running, stays under the cap. Costs use Opus 5.5 prices per
million tokens: input $4, output $20, cache write $5, cache read $0.20. A call refused for the
account's spend limit is not retried: the run stops. Rate limits, server errors and network errors get
up to 3 retries with backoff, and each attempt counts as a call. Move `.cache/usage.json` aside to
start a new count.
