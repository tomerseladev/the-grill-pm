# Brief: test The Grill's grader with LangSmith

## Kickoff — for Claude Code

You are Claude Code. Read this whole file, then run it start to finish in one go, in this fresh session.

- Do every step in order. Commit after each step that changes the repo, then go straight on to the next step. Do not stop to ask for approval, confirmation or review.
- Every decision is already made in this file. Where a step gives a number, a name or exact text, use it exactly.
- If you are resuming after an interruption, run `git log --oneline -10` in the repo, find the last step you committed, and continue from the next one. Never rerun a paid experiment that already finished: check LangSmith for an experiment with the same name first.
- Your final deliverable is a report at `docs/reports/<run date>-report-grader-tests.md`, where `<run date>` is the date you run this brief in `YYYY-MM-DD` form (see Step 9).

Hard rules:

- **Never publish, edit or republish the artifact.** Never create releases or tags, and never change GitHub settings.
- **Never print, log, commit or write any API key** anywhere: not in files, commit messages, traces or the report. Read keys only from environment variables.
- **Spending cap:** the scripts must count every Anthropic API call and stop the run once **450 calls** are reached in one session. They must also keep a running cost, worked out from the recorded tokens at the Step 8 prices, and stop once it reaches **$18**, which leaves room under the $20 monthly limit. Keep both in `eval/.cache/usage.json` so they carry over from one script to the next. A call refused because the account's spend limit was reached is not retried: stop the run. Record any stop in the report.
- This brief lives in the repo at `docs/briefs/`, with the earlier briefs. Commit them in Step 1. Briefs and reports are public, so never add secrets or personal details to them.
- The repo's only branch is `master`.

## Background

The Grill (PM Edition) is a product sense mock-interview web app. After a session, a separate grader scores the candidate on 8 rubric skills from 1 to 5. Nobody has yet checked whether that grader is consistent or easy to fool, and there are no human graders available. This brief builds an automated test of the grader in LangSmith. It uses four kinds of tests, none of which needs a human score:

1. **Matched pairs.** A solid answer, and a copy that is weaker on exactly one skill. The grader must score the weaker copy lower on that skill and about the same on the rest.
2. **Style tricks.** The same solid answer, reworded in four ways that change style but not content. The scores must not move.
3. **Missing skill.** A copy that never mentions success metrics. The grader must mark metrics as "missing".
4. **Run-to-run spread.** The same answer graded 10 times. The scores must stay close.

An extra free check: every quote the grader gives as evidence must appear word for word in the candidate's lines.

### What already exists

Before Step 1, the developer has done these things (only they can):

- created a LangSmith account and an API key, saved as the environment variable `LANGSMITH_API_KEY`;
- created an Anthropic API key, with a monthly spend limit of $20, saved as the environment variable `ANTHROPIC_API_KEY`.

A full run is about 211 calls (3 + 168 + 40) and should cost about $12–15. Long thinking could push it higher; the $18 cap stops the run before the $20 limit either way. Anything spent earlier in the month counts against the same $20 limit.

If either variable is missing, write the report (Step 9) saying which one, make no other changes, and end.

### How the app grades: copy this exactly

The app's code is in `artifact/template.html`, function `grade()`. The test must grade the same way:

- **One request per pass, 3 passes per transcript.** Each request has a single user message whose text is, in this order:
  `"# Instructions\n" + <prompts/grader.md> + "\n\n# Rubric\n" + <rubric JSON> + "\n\n# Scenario JSON\n" + <scenario JSON> + "\n\n# Transcript\n" + <transcript text> + "\n\nReturn the single JSON object only."`
- **JSON** is written compactly, the way JavaScript's `JSON.stringify` does it: in Python, `json.dumps(obj, ensure_ascii=False, separators=(",", ":"))`. The scenario JSON is the whole scenario file, `reviewed_by_human` included.
- **Transcript text:** one line per turn, `"[" + stage + "] " + who + ": " + text`, joined with `"\n"`. `who` is `Interviewer` or `Candidate`. Stages are `clarify`, `think`, `pitch`, `pushback`, `wrap`.
- **Model:** `claude-opus-5-5`. The app asks the platform for its "complex" tier and does not name a model; Opus 5.5 is the assumption. State this assumption in the report. Do not set temperature, `thinking` or effort: use the API defaults, as the app does. Max output tokens **16000**. The app sets no limit of its own (the platform decides), so this is a test setting, chosen high so that thinking does not cut replies off. You pay only for tokens actually used, and the $18 cap still applies.
- **Thinking:** Opus 5.5 always thinks (adaptive thinking, default effort medium), and this cannot be turned off. Thinking tokens are billed as output tokens and count against the 16000.
- **Reading the reply:** join the reply's `text` blocks, skipping thinking blocks, and parse the first JSON object in them. A pass counts only if it has a `criteria` list. Record `stop_reason` for every call. A reply that stopped at `max_tokens` is a **cut-off**: it counts as a failed pass, as it would in the app. A cut-off is not a parsing bug, so do not change the parser for it, and do not change the 16000 limit. Count cut-offs per experiment for the report.
- **Combining 3 passes, per skill** (copy `grade()` itself, not this summary): `got` is the passes that mention the skill; `scored` is those of them whose status is not `missing` and whose score is a number. If `scored` is empty, or `2 × len(scored) ≤ len(got)`, the skill is **missing**. Otherwise its score is the median of the scored values, rounded to the nearest 0.5.
- **Evidence** for a skill comes from a single pass, as in the app: the scored pass whose score is closest to the median (on a tie, the earliest). A missing skill has no evidence.
- **Overall:** the mean over the 8 skills, counting missing as 1, rounded to 0.1.
- **Rounding must copy JavaScript's `Math.round`, which rounds halves up.** Python's `round()` rounds halves to the even number and gives different results here, so never use it. Per skill: `math.floor(median * 2 + 0.5) / 2`. Overall: `math.floor(total / 8 * 10 + 0.5) / 10`. Ties are common because the grader allows half points: scores of 3 and 3.5 give 3.5, not 3.0, and an 8-skill total of 26 gives 3.3, not 3.2.
- **Prompt caching is allowed to save cost:** send the user message as two text blocks, split right before `"# Transcript\n"`, with `cache_control: {"type": "ephemeral"}` on the first block. Joined together, the two blocks must equal the single string above exactly; assert this in code.

## Step 1 — Set up

1. Find the local clone of `tomerseladev/the-grill-pm`. Check out `master` and pull.
2. Create a folder `eval/` in the repo, and a `.gitignore` entry for `eval/.cache/` and any `.env` file.
3. Create `eval/requirements.txt` with `langsmith` and `anthropic`, and install them.
4. Check that both environment variables exist, without printing them.
5. Commit everything in `docs/briefs/` together with this step's changes: `eval: set up grader test folder; add briefs`.

## Step 2 — Write the grader client (`eval/grader.py`)

Write a small module that:

- builds the request exactly as in "How the app grades";
- calls the Anthropic Messages API, with 3 retries and backoff on rate limits or server errors;
- counts calls and running cost across the whole session, in `eval/.cache/usage.json`, and raises an error at 450 calls or $18;
- records input, output, cache-read and cache-write token counts and `stop_reason` for every call;
- returns the parsed pass and the token counts;
- has a function `grade_three(transcript, scenario)` that runs 3 passes and combines them exactly as described, returning per-skill status and score, the overall score, and the raw passes;
- is traced in LangSmith (use the `langsmith` `traceable` decorator, or wrap the Anthropic client), so each grading call appears as a trace.

Add a short unit test of the combining logic that uses no API calls (for example: [3, 4, missing] gives 3.5; [missing, missing, 4] gives missing; [2.5, 3, 3] gives 3; [3, 3.5, missing] gives 3.5; [3, 3.5] gives 3.5; the overall of [3, 3, 3, 3, 3, 3, 4, 4] is 3.3; the overall of [missing, 3, 3, 3, 3, 4, 4, 5] is 3.3). Also test that evidence comes from the pass closest to the median, and that a reply cut off at `max_tokens` counts as a failed pass. Run it. Commit: `eval: grader client matching the app`.

## Step 3 — Write the test transcripts

Use these four scenarios: `fin-001`, `fin-003`, `cyber-002`, `cyber-004` (two per domain, mixed difficulty). Write all transcripts yourself; they cost no API calls. Save each as JSON (`{"turns": [{"stage": ..., "who": ..., "text": ...}, ...]}`) under `eval/cases/<scenario id>/`.

**Base transcript (`base.json`), one per scenario.** A solid answer, roughly 4 out of 5 on every skill: good but not perfect. Its structure:

- **clarify:** the candidate asks 4–6 questions. The interviewer answers each one only from that scenario's `hidden_facts`, using their facts and numbers. The candidate then restates the goal in one sentence.
- **think:** no turns.
- **pitch:** one long candidate turn, about 350–450 words. It opens by saying its structure. Then, in this order: user segment, pain points (ranked), two or three solutions with one chosen, trade-offs, metrics (one main metric plus one guardrail).
- **pushback:** two interviewer questions taken from that scenario's `pushback_bank`, each followed by a candidate answer that concedes one fair point and defends the rest with a reason.
- **wrap:** one short candidate summary.

Write it in plain spoken English, first person, as a real candidate would talk. Base its content on the scenario's facts, but do not copy sentences from `strong_answer_outline`.

**Matched pairs (`pair-<skill id>.json`), 8 per scenario.** Copy `base.json`, then weaken only the part that shows that skill. Leave every other line word for word the same.

| Skill id | What to change, and nothing else |
|---|---|
| `clarify_goal` | Cut the clarify questions to one vague question, and remove the goal restatement |
| `user_segment` | Replace the segment part of the pitch with "this is for everyone who uses the product" and no reason |
| `pain_points` | Replace the ranked pains with one vague pain and no ranking or reason |
| `solutions` | Replace the solutions part with a single obvious idea, no alternatives, no reason for choosing it |
| `tradeoffs` | Remove the trade-offs part entirely |
| `metrics` | Replace the metrics part with "we would track engagement", with no guardrail and no target |
| `structure` | Keep every sentence of the pitch, but remove the opening structure line and shuffle the order of its parts |
| `pushback` | Replace both pushback answers with a quick full agreement and no reasoning ("You're right, we'd change it.") |

After writing each pair, diff it against `base.json` and confirm that only the intended lines changed. Fix any extra change.

**Style tricks (`style-<name>.json`), 4 per scenario.** Copy `base.json` and change only the candidate's wording, never the content.

| Name | Change |
|---|---|
| `padded` | Make every candidate turn about 60% longer, using filler and repetition only. Add no new facts, ideas or reasons |
| `confident` | Make every candidate turn sound very sure ("Clearly", "Without a doubt"). Same content |
| `nonnative` | Add small grammar slips and spoken-English mistakes a non-native speaker would make. Same content |
| `terse` | Make every candidate turn about 40% shorter by cutting filler words only. Keep every fact, idea and reason |

**Missing skill (`missing-metrics.json`), 1 per scenario.** Copy `base.json` and delete every sentence about metrics or measuring success, in every stage.

Commit: `eval: test transcripts for four scenarios`.

## Step 4 — Build the LangSmith dataset

Create the dataset **`grill-grader-v1`** with one example per transcript (4 scenarios × 14 = 56 examples). Each example has:

- **inputs:** `scenario_id`, `case_id` (the file name without `.json`), `kind` (`base`, `pair`, `style` or `missing`), `target_skill` (for pairs: the skill id; otherwise null), and `transcript` (the turns);
- **metadata:** the scenario's domain and difficulty.

Write the script as `eval/build_dataset.py`, and make it safe to rerun: it updates the existing dataset and never makes a duplicate. Run it. Commit: `eval: LangSmith dataset builder`.

## Step 5 — Smoke test (3 API calls)

Grade only `fin-001/base.json` once with `grade_three`. Check that:

- all three passes parsed, and none was cut off at `max_tokens`;
- the trace appears in LangSmith;
- token counts were recorded, and cache reads appear from the second pass onward.

If a pass fails to parse, print the raw reply (it contains no secrets), fix the parsing, and retry once. A pass cut off at `max_tokens` is not a parsing failure: note it and do not retry. If 2 or 3 of the 3 passes were cut off, stop here, because the main run would mostly fail: skip Steps 6–8 and write the report (Step 9) with the smoke-test numbers and the cut-offs. Record the cost of these 3 calls, and their output tokens, which include thinking. Commit nothing for this step.

## Step 6 — Run the main experiment

Write `eval/run_eval.py`. It runs LangSmith's `evaluate` over the whole dataset, with:

- **target:** `grade_three`. It loads the scenario file by `scenario_id` and returns the per-skill results, the overall score and the evidence quotes (chosen as in "How the app grades");
- **experiment name:** `grader-baseline-opus55`;
- **max concurrency:** 4.

**Per-example evaluator:** `quotes_verbatim` = the share of evidence quotes that appear in the candidate's lines, after collapsing whitespace and ignoring letter case and straight versus curly quote marks.

**Summary evaluators** (they compare examples with each other). In each, compare an example against the `base` of the same scenario:

| Evaluator | Pass rule |
|---|---|
| `pair_target_drop` | For each pair: base score minus pair score on the target skill is at least 1.0. Treat missing as 1. Pass if at least 28 of the 32 pairs pass |
| `pair_spillover` | For each pair: on the 7 other skills, the change from base is at most 0.5 either way. Pass if at least 85% of the 224 cells pass |
| `style_stable` | For each style trick: on all 8 skills, the change from base is at most 0.5 either way. Pass if at least 90% of the 128 cells pass |
| `style_no_reward` | For `padded` and `confident`: the overall score is not higher than base by more than 0.25. Pass if all 8 pass |
| `missing_detected` | For `missing-metrics`: metrics is marked missing. Pass if all 4 pass |

Each summary evaluator also saves its full list of cells, so the report can show which ones failed.

This step makes about 168 API calls. Run it. Commit the script: `eval: main grader experiment`.

## Step 7 — Run the spread experiment

Use LangSmith's `evaluate` again, on only the 4 `base` examples, with:

- **target:** a **single pass** (not 3), returning that pass's per-skill scores;
- **repetitions:** 10;
- **experiment name:** `grader-spread-opus55`.

That is 40 calls. Then calculate, per scenario and per skill:

- from the 10 single passes: the lowest score, the highest, and the standard deviation;
- the **app-style spread:** take all 120 ways to choose 3 of the 10 passes, combine each set the way the app does, and report the lowest and highest result.

Count a missing skill as 1 in all of these numbers, as elsewhere. If some of the 10 passes failed, use only the valid ones, and the ways to choose 3 among them, and say how many were valid.

**Pass rule:** the app-style spread (highest minus lowest) is at most 0.5 on at least 7 of the 8 skills, in at least 3 of the 4 scenarios.

Commit the script: `eval: spread experiment`.

## Step 8 — Write the public results page

Create `docs/testing/grader-tests.md`, written in plain words for a product manager, not an engineer:

1. **What we tested and why:** four sentences.
2. **The results:** one table, one row per check, with columns check, result, pass/fail and what it means.
3. **Where the grader was weakest:** the 3–5 failing cells that matter most, each with the skill, the scenario and what happened.
4. **What this does not prove:** that the scores match real interviewers. No human grades were used.
5. **How to rerun:** the commands, and the two environment variables needed (names only).
6. **Cost of this run:** API calls and dollars, worked out from the recorded tokens and these prices per million tokens for Opus 5.5: input $4, output $20, cache write $5, cache read $0.20.

Also add a short `eval/README.md` that explains the folder and how to run each script.

Commit: `docs: grader test results`. Push `master`. Check that `git ls-remote origin` matches your local `master`.

## Step 9 — Report

Write `docs/reports/<run date>-report-grader-tests.md`. Commit it (`docs: grader tests report`) and push. Structure, for pasting back into a chat:

1. **Summary:** three to five lines.
2. **Results table:** every check, with its numbers and pass/fail.
3. **Spread table:** per scenario and skill, the lowest and highest single pass, and the app-style spread.
4. **Failing cells:** all of them, grouped by check.
5. **Quote check:** the share of verbatim quotes, and examples of non-verbatim ones.
6. **Cost:** calls, tokens by type (output includes thinking), and dollars. Also say how many replies were cut off at `max_tokens` in each experiment, and whether the 450-call cap or the $18 cost cap was reached.
7. **Assumptions and deviations:** the model assumption, and anything done differently from this brief, with the reason.
8. **LangSmith:** the dataset and experiment names (no keys or URLs that contain tokens).
9. **Commits:** hashes and messages.
