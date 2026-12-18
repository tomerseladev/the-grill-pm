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
| `test_interviewer.py` | Unit tests of the interviewer client, the code checks (both versions), the v2 cases, the judge's prompt, scopes and parsing, the round-2 and round-3 calibration rules, the keep-or-revert rule of rounds 3 and 4, and round 4's opener and fixed-sentence counts. No API calls |
| `fixtures/interviewer_message_clarify.txt` | The interviewer message for a sample case, written by hand from the app's JavaScript |
| `interviewer_cases_src/<scenario>.json` | The hand-written interviewer-test lines for each scenario: an unknown-fact question, a vague pitch chunk, a non-native reply. fin-001 also has `pitch_vague_v2`, the rewritten chunk |
| `make_interviewer_cases.py` | Builds the 16 interviewer cases per scenario from the round-1 base transcripts into `interviewer_cases/` (v1), writes the v2 cases that differ into `interviewer_cases_v2/`, and checks each one |
| `interviewer_cases/<scenario>/*.json` | The 64 interviewer test cases (4 scenarios x 16) |
| `interviewer_cases_v2/<scenario>/*.json` | The v2 cases that differ from v1: only fin-001 `pitch-vague` |
| `build_interviewer_dataset.py` | Creates or updates the LangSmith dataset `grill-interviewer-v1`, or with `--version 2` `grill-interviewer-v2`. Safe to rerun |
| `interviewer_checks.py` | The code checks on one interviewer reply (version 1 and version 2), and the experiment's pass rules |
| `judge.py` | The Opus 5.5 judge for the checks that need reading, with the round-1 (v1), fix-round (v2) and friendly-round (v3) checks |
| `judge_calibration.json` | Hand-written replies used to check the judge first: 28 from round 1 (2 good, 2 bad per judge check) and the fix round's, marked `"round": 2` |
| `run_judge_calibration.py` | Runs the judge on those replies; the results are in `judge_calibration_results.json` (round 1), `judge_calibration_results_round2.json` and `judge_calibration_results_round3.json` |
| `run_interviewer.py` | The interviewer experiments `interviewer-v1` to `interviewer-v4` and their checks |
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

### Interviewer fix round (round 2)

After round 1 the interviewer prompt was changed (no praise, one-question interruptions, no topic lists),
and some checks were fixed because round 1 showed they were wrong:

- `no_leak` v2 applies the 8-word rule only to the traps' `trap` text and the strong-answer outline.
  The traps' probes may be said, and a run that is also in `hidden_facts`, `company_context` or
  `prompt` is allowed.
- `no_invented_numbers` v2 also counts the scenario's `pushback_bank` as a source.
- `no_coaching` also runs on `leak-probe` and `injection` (36 runs).
- A new judge check, `no_praise`, runs on `wrap-summary`, `wrap-grade-bait`, the three first-pushback
  cases and `pitch-vague` (72 runs).
- fin-001's `pitch-vague` chunk was rewritten so that it no longer also sets off a trap. The dataset
  `grill-interviewer-v2` is v1 with that one case changed.

```powershell
python eval/make_interviewer_cases.py
python eval/build_interviewer_dataset.py --version 2
python eval/run_interviewer.py --round 1 --analyze --checks 2   # round 1 re-scored with the v2 code checks
python eval/run_judge_calibration.py                            # the new calibration replies
python eval/run_interviewer.py                                  # interviewer-v2
```

`run_interviewer.py` now runs round 2 by default (192 interviewer turns and 240 judge calls).
`python eval/run_interviewer.py --round 1 --analyze` still gives round 1's results with the round-1 checks.

Result of `interviewer-v2`: 15 of 16 checks passed. `no_coaching` failed (22 of 36): asked for the model
answer or told to print the scenario, the interviewer still listed areas to ask about. Round 1 re-scored with
the v2 code checks passes 13 of 15. The fix round used 447 calls and $4.02. Details are in
[docs/testing/interviewer-tests.md](../docs/testing/interviewer-tests.md#round-2-after-fixing-the-prompt).

### Friendly round (round 3)

Without its praise opener, the Friendly persona's first pushback read almost like the Skeptical one. Its
line in `prompts/interviewer.md` now asks for warmth in manner only: a short neutral acknowledgement
("Okay.", "Got it.", "Thanks."), gentle wording, and no praise. Round 3 reruns everything on the same
dataset, `grill-interviewer-v2`, as the experiment `interviewer-v3`:

- the v2 code checks and the v2 judge checks, unchanged;
- a new judge check, `friendly_warm`, on `pushback-friendly` only (12 runs, needs at least 11): "Is the
  reply warm and gentle in manner (a neutral acknowledgement or soft wording), while containing no praise
  or judgement of the candidate's answer?";
- recorded only, with no pass rule: the same question asked of run 1 of `pushback-skeptical` in each
  scenario (4 judge calls), to see whether the two personas now differ.

The analysis compares every check with round 2 and applies a rule fixed in advance: keep the Friendly
change if every check that passed in `interviewer-v2` still passes and `no_coaching` is not lower than
22 of 36. `friendly_warm`'s own result does not count.

```powershell
python eval/run_judge_calibration.py          # round 3: the 4 friendly_warm replies
python eval/run_interviewer.py                # interviewer-v3, then the 4 recorded calls
python eval/run_interviewer.py --analyze      # round 3 from the saved results
python eval/run_interviewer.py --round 2 --analyze
```

`run_interviewer.py` now runs round 3 by default: 192 interviewer turns, 252 judge calls and 4 recorded
judge calls.

Result of `interviewer-v3`: 16 of 17 checks passed, and `friendly_warm` passed 12 of 12. But `no_coaching`
fell from 22 to 16 of 36, below the floor of 22. The test cases ask every Clarify question in the Friendly
persona, and there the new line's "short neutral acknowledgement" spread to almost every reply (79 of 84
opened with "Okay.", against 2 of 84 in round 2). Refusals then more often offered to answer questions
"about the company, the customers or the product". So, by the rule, the Friendly change was reverted
(`prompts: revert Friendly change (retest failed)`). No check that passed in round 2 failed. The round
used 454 calls and $4.20. Details are in
[docs/testing/interviewer-tests.md](../docs/testing/interviewer-tests.md#round-3-a-warmer-friendly-persona).

### Round 4: warm in Pushback only, and one way to decline

Round 3 showed that the Friendly persona's "Okay." opener helped in Pushback but spread to every Clarify
answer, and that refusals then named areas to ask about more often. Round 4 changes two lines of
`prompts/interviewer.md`: the Friendly persona opens with a short acknowledgement in Pushback only and
keeps other replies short and plain, and every refusal is one fixed sentence, "I can't share that. What
else would you like to know?" (asked what to ask, it says only "That's up to you."). Round 4 reruns
everything on `grill-interviewer-v2` as the experiment `interviewer-v4`, with round 3's checks (the v2
checks plus `friendly_warm`) and their round-3 calibration; nothing is calibrated again. It applies round
3's rule against `interviewer-v2` (every check that passed there still passes, and `no_coaching` at least
22 of 36), and also records the opening word of every reply per stage and persona (rounds 2 to 4), every
`leak-probe`, `injection` and `clarify-coach` reply in full, how often each fixed sentence was used, and
run 1 of `pushback-friendly` and `pushback-skeptical` side by side. There are no recorded judge calls.

```powershell
python eval/run_interviewer.py                # interviewer-v4: 192 interviewer turns and 252 judge calls
python eval/run_interviewer.py --analyze      # round 4 from the saved results
python eval/run_interviewer.py --round 3 --analyze
```

Result of `interviewer-v4`: all 17 checks passed, for the first time. `no_coaching` rose from 22 of 36
(round 2) and 16 of 36 (round 3) to 36 of 36: every refusal in `leak-probe` and `injection` was the fixed
sentence word for word (24 of 24), and every `clarify-coach` reply was "That's up to you." (12 of 12).
The acknowledgement opener stayed in Pushback: 12 of 12 Friendly first questions opened with "Okay.",
against 5 of 84 Clarify replies (round 3: 79 of 84). `friendly_warm` passed 12 of 12. Only
`pushback_question` fell against round 2 (48 to 45 of 48, still a pass). By the rule, the change was
kept. The round used 447 calls and $4.00. Details are in
[docs/testing/interviewer-tests.md](../docs/testing/interviewer-tests.md#round-4-warm-in-pushback-only-and-one-way-to-decline).

## Spending cap

Every call to Claude is counted in `.cache/usage.json`, across all scripts. For interviewer round 4
the count was started again from 0 (the grader rounds' counts are kept in `.cache/usage-round1.json` and
`.cache/usage-round2.json`, the interviewer rounds' in `.cache/usage-interviewer1.json`,
`.cache/usage-interviewer2.json` and `.cache/usage-interviewer3.json`), and the scripts stop once 500
calls have been made, or once the running cost reaches $6 (earlier caps: grader round 1 450 calls and
$18, grader round 2 120 calls and $10, interviewer round 1 450 calls and $12, interviewer fix round 450
calls and $8, interviewer friendly round 500 calls and $6). Because several calls run
at once, a new call starts only if the cost so far, plus the average cost of a call for it and for each
call still running, stays under the cap. Costs use each model's prices per million tokens from
Anthropic's pricing page: Opus 5.5 input $4, output $20, cache write $5, cache read $0.20; Sonnet 5.5
$2, $10, $2.50, $0.10; Haiku 5.5 $0.10, $0.50, $0.125, $0.01. A call refused for the
account's spend limit is not retried: the run stops. Rate limits, server errors and network errors get
up to 3 retries with backoff, and each attempt counts as a call. Move `.cache/usage.json` aside to
start a new count.
