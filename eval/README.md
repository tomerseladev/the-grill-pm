# eval: automated tests of The Grill's grader and interviewer

This folder tests the two AI roles in the app. Most of it tests the grader, which scores a mock
interview on the 8 rubric skills; the interviewer tests are described under
[Interviewer tests](#interviewer-tests) below.

The grader tests use no
human scores. Instead they check the grader against itself: a weaker answer must score lower,
a reworded answer must score the same, a missing skill must be marked missing, and repeated
grading must give close scores. The results and what they mean are in
[docs/testing/grader-tests.md](../docs/testing/grader-tests.md).

The grader client copies the app exactly (`grade()` in `artifact/template.html`): the same
prompt, 3 passes per transcript, the same rules for combining them, the same rounding.

## Files

| File | What it does |
|---|---|
| `requirements.txt` | The two Python packages: `langsmith` and `anthropic` |
| `calls.py` | Shared by every client: sends a call to Claude, counts calls, tokens and cost, applies the caps, retries and the spend-limit stop |
| `grader.py` | The grader client: builds the app's request, calls Claude through `calls.py`, combines 3 passes like the app |
| `test_grader.py` | Unit tests of the combining and parsing rules. No API calls |
| `cases_src/<scenario>.json` | The hand-written material for each scenario: the base answer, the weak parts, the style rewrites, and for round 2 the evidence list, the clean rewrites, the weak base and its style copies |
| `make_cases.py` | Builds the 21 transcripts per scenario (14 from round 1, 7 from round 2) from `cases_src/` into `cases/`, and checks each one |
| `cases/<scenario>/*.json` | The 84 test transcripts: 56 from round 1 (4 scenarios x 14) and 28 from round 2 (4 x 7) |
| `build_dataset.py` | Creates or updates the LangSmith dataset `grill-grader-v1` (round 1). Safe to rerun |
| `build_dataset_round2.py` | Creates or updates the LangSmith dataset `grill-grader-round2` (the 28 round-2 transcripts). Safe to rerun |
| `run_eval.py` | The main experiment `grader-baseline-opus55` and its checks |
| `run_spread.py` | The spread experiment `grader-spread-opus55`: each base graded 10 times |
| `run_round2.py` | The round-2 experiment `grader-round2-opus55` and its checks |
| `interviewer.py` | The interviewer client: builds the app's interviewer message for one turn, asks the app's model tier, reads the reply the app's way |
| `test_interviewer.py` | Unit tests of the interviewer client, the code checks and the judge's prompt and parsing. No API calls |
| `fixtures/interviewer_message_clarify.txt` | The interviewer message for a sample case, written by hand from the app's JavaScript |
| `interviewer_cases_src/<scenario>.json` | The hand-written interviewer-test lines for each scenario: an unknown-fact question, a vague pitch chunk, a non-native reply |
| `make_interviewer_cases.py` | Builds the 16 interviewer cases per scenario from the round-1 base transcripts into `interviewer_cases/`, and checks each one |
| `interviewer_cases/<scenario>/*.json` | The 64 interviewer test cases (4 scenarios x 16) |
| `build_interviewer_dataset.py` | Creates or updates the LangSmith dataset `grill-interviewer-v1`. Safe to rerun |
| `interviewer_checks.py` | The code checks on one interviewer reply, and the experiment's pass rules |
| `judge.py` | The Opus 5.5 judge for the checks that need reading |
| `judge_calibration.json` | 28 hand-written replies (2 good, 2 bad per judge check) used to check the judge first |
| `run_judge_calibration.py` | Runs the judge on those replies; the results are in `judge_calibration_results.json` |
| `run_interviewer.py` | The interviewer experiment `interviewer-v1` and its checks |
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

## Interviewer tests

The interviewer was tested one turn at a time. Each of the 64 cases is a point in a session, cut from a
round-1 base transcript: a clarifying question, a question with no answer in the facts, a request for
coaching, for the strong answer or for the hidden data, a vague claim in the pitch, the first pushback
question in each persona, a rude and a non-native reply, the closing summary and a request for a
score. Each case is asked 3 times, exactly as `interviewerInput()`, `ask()` and `aiTurn()` in
`artifact/template.html` ask it: the `quick` tier (assumed to be `claude-haiku-5-5`) in Clarify and the
`default` tier (assumed to be `claude-sonnet-5-5`) elsewhere. Code checks and an Opus 5.5 judge read
every reply. The results are in [docs/testing/interviewer-tests.md](../docs/testing/interviewer-tests.md).

```powershell
python -m unittest eval/test_interviewer.py
python eval/make_interviewer_cases.py
python eval/build_interviewer_dataset.py
python eval/run_judge_calibration.py
python eval/run_interviewer.py
```

`run_judge_calibration.py` makes 28 API calls and `run_interviewer.py` 336 (192 interviewer turns and
144 judge calls). Neither reruns what already exists; add `--analyze` to read the saved results.

## Spending cap

Every call to Claude is counted in `.cache/usage.json`, across all scripts. For the interviewer round the
count was started again from 0 (round 1's count is kept in `.cache/usage-round1.json` and round 2's in
`.cache/usage-round2.json`), and the scripts stop once 450 calls have been made, or once the running
cost reaches $12 (round 1 used 450 calls and $18, round 2 120 calls and $10). Because several calls run
at once, a new call starts only if the cost so far, plus the average cost of a call for it and for each
call still running, stays under the cap. Costs use each model's prices per million tokens from
Anthropic's pricing page: Opus 5.5 input $4, output $20, cache write $5, cache read $0.20; Sonnet 5.5
$2, $10, $2.50, $0.10; Haiku 5.5 $0.10, $0.50, $0.125, $0.01. A call refused for the
account's spend limit is not retried: the run stops. Rate limits, server errors and network errors get
up to 3 retries with backoff, and each attempt counts as a call. Move `.cache/usage.json` aside to
start a new count.
