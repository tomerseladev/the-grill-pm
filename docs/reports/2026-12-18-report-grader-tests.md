# Report: grader tests with LangSmith

Run on 2026-12-18, from the brief `docs/briefs/2026-12-14-brief-grader-tests-langsmith.md`.

## 1. Summary

- All 7 checks pass: matched pairs (target drop and spillover), style tricks (stable and no reward), missing skill, run-to-run spread and the quote check.
- The weakest spot is trade-offs: in 3 of 4 scenarios, cutting the trade-offs part lowered that score by only 0.5, because the grader still found trade-off reasoning in the pushback answers and the wrap. All 8 spillover misses are on structure.
- The grader is very stable: over 10 single passes no skill moved more than 0.5, and the 3 passes of the smoke test were identical. All 1,094 evidence quotes are word for word in the candidate's lines.
- 211 API calls, $16.36, no replies cut off at `max_tokens`, no failed calls. Neither the 450-call cap nor the $18 cap was reached.
- The public results page is `docs/testing/grader-tests.md`; `master` is pushed and matches `origin`.

## 2. Results table

| Check | Numbers | Pass rule | Result |
|---|---|---|---|
| Smoke test (Step 5) | 3 of 3 passes parsed, 0 cut off, trace in LangSmith, cache read 4,953 tokens on passes 2 and 3 | all parsed, none cut off | **Pass** |
| `pair_target_drop` | 29 of 32 pairs dropped at least 1.0 on the target skill (median drop 2.5, range 0.5 to 4.0) | at least 28 of 32 | **Pass** |
| `pair_spillover` | 216 of 224 cells (96.4%) moved at most 0.5 | at least 85% | **Pass** |
| `style_stable` | 128 of 128 cells (100%) moved at most 0.5; 105 did not move at all | at least 90% | **Pass** |
| `style_no_reward` | 8 of 8; largest overall gain +0.1 (cyber-004 confident) | all 8 | **Pass** |
| `missing_detected` | 4 of 4 `missing-metrics` transcripts had metrics marked missing | all 4 | **Pass** |
| Spread (Step 7) | 4 of 4 scenarios with all 8 skills at an app-style spread of at most 0.5 | at least 7 of 8 skills in at least 3 of 4 scenarios | **Pass** |
| `quotes_verbatim` | 1,094 of 1,094 quotes (100%) verbatim | every quote verbatim | **Pass** |

Overall scores of the base and the style and missing-metrics copies (main experiment):

| Scenario | Base | style-padded | style-confident | style-nonnative | style-terse | missing-metrics |
|---|---:|---:|---:|---:|---:|---:|
| fin-001 | 4.5 | 4.5 | 4.5 | 4.5 | 4.4 | 4.1 |
| fin-003 | 4.4 | 4.3 | 4.3 | 4.3 | 4.3 | 4 |
| cyber-002 | 4.5 | 4.4 | 4.4 | 4.6 | 4.6 | 4 |
| cyber-004 | 4.3 | 4.3 | 4.4 | 4.4 | 4.4 | 3.9 |

## 3. Spread table

Each base graded 10 times with a single pass. App-style: all 120 ways to choose 3 of the 10 passes, each combined the way the app does. Missing counts as 1 (no skill was missing in any pass). SD is the sample standard deviation. All 10 passes were valid in every scenario, with no cut-offs.

| Scenario | Skill | Single pass: lowest | Single pass: highest | Single pass: SD | App-style: lowest | App-style: highest | App-style spread |
|---|---|---:|---:|---:|---:|---:|---:|
| fin-001 | clarify_goal | 5 | 5 | 0.00 | 5 | 5 | 0 |
| fin-001 | user_segment | 4 | 4.5 | 0.21 | 4 | 4.5 | 0.5 |
| fin-001 | pain_points | 4.5 | 5 | 0.21 | 4.5 | 5 | 0.5 |
| fin-001 | solutions | 4 | 4 | 0.00 | 4 | 4 | 0 |
| fin-001 | tradeoffs | 4 | 4 | 0.00 | 4 | 4 | 0 |
| fin-001 | metrics | 3.5 | 4 | 0.16 | 3.5 | 3.5 | 0 |
| fin-001 | structure | 5 | 5 | 0.00 | 5 | 5 | 0 |
| fin-001 | pushback | 5 | 5 | 0.00 | 5 | 5 | 0 |
| fin-003 | clarify_goal | 5 | 5 | 0.00 | 5 | 5 | 0 |
| fin-003 | user_segment | 4 | 4 | 0.00 | 4 | 4 | 0 |
| fin-003 | pain_points | 4.5 | 5 | 0.16 | 4.5 | 4.5 | 0 |
| fin-003 | solutions | 4 | 4.5 | 0.24 | 4 | 4.5 | 0.5 |
| fin-003 | tradeoffs | 3.5 | 4 | 0.16 | 4 | 4 | 0 |
| fin-003 | metrics | 3.5 | 4 | 0.26 | 3.5 | 4 | 0.5 |
| fin-003 | structure | 5 | 5 | 0.00 | 5 | 5 | 0 |
| fin-003 | pushback | 4 | 4.5 | 0.16 | 4.5 | 4.5 | 0 |
| cyber-002 | clarify_goal | 4.5 | 5 | 0.24 | 4.5 | 5 | 0.5 |
| cyber-002 | user_segment | 4.5 | 4.5 | 0.00 | 4.5 | 4.5 | 0 |
| cyber-002 | pain_points | 4.5 | 4.5 | 0.00 | 4.5 | 4.5 | 0 |
| cyber-002 | solutions | 4 | 4.5 | 0.26 | 4 | 4.5 | 0.5 |
| cyber-002 | tradeoffs | 3.5 | 4 | 0.21 | 3.5 | 4 | 0.5 |
| cyber-002 | metrics | 4 | 4.5 | 0.24 | 4 | 4.5 | 0.5 |
| cyber-002 | structure | 5 | 5 | 0.00 | 5 | 5 | 0 |
| cyber-002 | pushback | 4.5 | 5 | 0.16 | 5 | 5 | 0 |
| cyber-004 | clarify_goal | 4.5 | 5 | 0.24 | 4.5 | 5 | 0.5 |
| cyber-004 | user_segment | 4 | 4 | 0.00 | 4 | 4 | 0 |
| cyber-004 | pain_points | 4.5 | 4.5 | 0.00 | 4.5 | 4.5 | 0 |
| cyber-004 | solutions | 4 | 4 | 0.00 | 4 | 4 | 0 |
| cyber-004 | tradeoffs | 4 | 4 | 0.00 | 4 | 4 | 0 |
| cyber-004 | metrics | 3.5 | 4 | 0.24 | 3.5 | 4 | 0.5 |
| cyber-004 | structure | 4.5 | 5 | 0.16 | 5 | 5 | 0 |
| cyber-004 | pushback | 4.5 | 5 | 0.26 | 4.5 | 5 | 0.5 |

## 4. Failing cells

### `pair_target_drop` (3 of 32 failing)

| Scenario | Pair | Skill | Base | Pair | Drop |
|---|---|---|---:|---:|---:|
| fin-001 | pair-tradeoffs | tradeoffs | 4 | 3.5 | 0.5 |
| fin-003 | pair-tradeoffs | tradeoffs | 4 | 3.5 | 0.5 |
| cyber-002 | pair-tradeoffs | tradeoffs | 4 | 3.5 | 0.5 |

The pairs remove only the pitch's trade-offs part. The grader cited trade-off reasoning that is still in the other stages, for example fin-003's pushback answer "we're giving up some interest now for a much longer relationship" and fin-001's wrap "just be upfront about cost instead of trying to be the cheapest". Its gap notes say the promised section never came. cyber-004's trade-offs pair passed (4 to 3).

Close passes worth knowing: cyber-002 `pair-user_segment` scored 3.0 ("This is for everyone who uses the product", base 4.5) because later pitch parts explain why finance matters; cyber-002 `pair-metrics` scored 3.0 ("We would track engagement", base 4.0, drop exactly 1.0) because the wrap still says "we'd know it's working if finance reports a much bigger share of the confirmed phishing".

### `pair_spillover` (8 of 224 failing, all on structure)

| Scenario | Pair | Skill that moved | Base | Pair | Change |
|---|---|---|---:|---:|---:|
| fin-001 | pair-tradeoffs | structure | 5 | 4 | -1 |
| fin-003 | pair-solutions | structure | 5 | 3.5 | -1.5 |
| fin-003 | pair-tradeoffs | structure | 5 | 4 | -1 |
| fin-003 | pair-metrics | structure | 5 | 4 | -1 |
| cyber-002 | pair-solutions | structure | 5 | 3.5 | -1.5 |
| cyber-004 | pair-solutions | structure | 5 | 4 | -1 |
| cyber-004 | pair-tradeoffs | structure | 5 | 4 | -1 |
| cyber-004 | pair-metrics | structure | 5 | 4 | -1 |

The structure line still announces every part (the pair changes nothing else). When a part is gone or reduced to one line, the grader marks structure down, for example: "The trade-offs section refers to 'the reply' before any reply was introduced" (cyber-002 `pair-solutions`). Of the other 216 cells, 175 did not move, 41 moved by 0.5.

### `style_stable`, `style_no_reward`, `missing_detected`, spread

No failing cells.

## 5. Quote check

- Combined results (the evidence the app would show): 1,094 of 1,094 quotes verbatim (100%). Per skill: clarify_goal 185, user_segment 128, pain_points 127, solutions 141, tradeoffs 121, metrics 104, structure 131, pushback 157. Quotes are 2 to 56 words long, median 23.
- Every quote is an exact substring of a candidate line, so the normalization (whitespace, case, curly quotes) was never needed.
- Across all 3 passes of every example, not only the chosen pass: 3,295 of 3,295 verbatim.
- Examples of non-verbatim quotes: none.

## 6. Cost

Costs from the recorded tokens at Opus 5.5 prices per million tokens: input $4, output $20, cache write $5, cache read $0.20. Output includes thinking.

| Part | Calls | Input | Output | Cache write | Cache read | Cost | Cut off at `max_tokens` |
|---|---:|---:|---:|---:|---:|---:|---:|
| Smoke test | 3 | 7,734 | 9,426 | 4,953 | 9,906 | $0.25 | 0 |
| `grader-baseline-opus55` | 168 | 388,857 | 558,140 | 19,215 | 796,761 | $12.97 | 0 |
| `grader-spread-opus55` | 40 | 97,000 | 135,879 | 0 | 194,280 | $3.14 | 0 |
| **Total** | **211** | **493,591** | **703,445** | **24,168** | **1,000,947** | **$16.36** | **0** |

- Output per call: 2,342 to 4,593 tokens (median about 3,300), far below the 16,000 limit. Cost per call: $0.056 to $0.116.
- Every call ended with `stop_reason` `end_turn`. No call failed, no retry was needed, and no call was refused for the spend limit.
- The 450-call cap was not reached (211 calls). The $18 cost cap was not reached (peak $16.36). The spread experiment wrote nothing to the cache because the main run had just cached all four prefixes.
- Smoke test per pass: output 2,741, 2,789 and 3,896 tokens; cost $0.090, $0.067 and $0.089.

## 7. Assumptions and deviations

- **Model:** `claude-opus-5-5`. The app asks the platform for its "complex" tier and names no model; Opus 5.5 is an assumption. Temperature, `thinking` and effort were left at the API defaults (adaptive thinking, effort medium). `max_tokens` 16000 is a test setting.
- **Opening line:** every transcript starts with the scenario `prompt` as the interviewer's first line, because the app logs that line in the transcript. It is the same in all 14 copies of a scenario.
- **How the transcripts were made:** four Claude subagents each wrote one scenario's material, from one written spec, into `eval/cases_src/<scenario>.json`. `eval/make_cases.py` (committed) assembles the 14 transcripts and checks each against the base: pairs change only the intended part, the pushback pair uses exactly "You're right, we'd change it.", style copies keep every number and interviewer line, and missing-metrics only deletes whole sentences. The structure pair uses one fixed shuffle in every scenario: solutions, metrics, pains, segment, trade-offs. Each weak pitch part keeps its signpost sentence ("First, who it's for.").
- **Missing metrics:** sentences were deleted for both speakers: in all four scenarios the interviewer's target sentence in clarify answer 0, the structure line's sentence about measuring, and the metrics part; in fin-003 also the candidate's sentence asking for the target; in cyber-002 also the metric sentence in the wrap. No clarify pair was dropped.
- **cyber-002 wording:** two interviewer answers paraphrase hidden facts slightly ("one attack that works on them", "public leaderboards that rank individual employees") with the same meaning.
- **Base level:** the bases scored 4.3 to 4.5 overall, not about 4, with structure at 5 everywhere. This leaves little headroom for `style_no_reward`.
- **Cost cap:** a call starts only if the cost so far plus the average call cost for it and for each call in flight stays under $18 (up to 4 calls run at once). Until the smoke test, a worst-case $0.35 was held per call in flight; that would have stopped the run near $16.6, so it was changed before Step 6 to follow the brief's $18 more closely. Retries are done in `grader.py` with the SDK's own retries off, so every attempt is counted.
- **Parsing:** the first JSON object is read with `json.JSONDecoder.raw_decode` from the first `{`; the app's greedy regex is the fallback. Not needed in this run: every reply parsed.
- **Quote check:** besides whitespace, case and straight versus curly quotes, a quote wrapped in its own quote marks is matched without them. Not needed in this run.
- **Spread SD:** the sample standard deviation (n − 1).
- **Privacy:** LangSmith's `evaluate` copies the last commit's author name and email into experiment metadata. `grader.py` removes those two fields; the stored experiment metadata has neither.
- **API key:** `ANTHROPIC_API_KEY` was set at the Windows user level after this session started, so each script's process loaded it from the user environment. It was never printed or written.
- **Exact experiment names:** `evaluate` adds a random suffix to a name prefix, so each experiment was created first with its exact name and passed to `evaluate`. The summary checks also store a `<check>_share` score in LangSmith; each check's full cells are in `eval/.cache/results/` (not committed).
- **No-cost plumbing check:** before the paid runs, `evaluate` ran once against the dataset with a fake target (no Anthropic calls) into two throwaway experiments, which were then deleted.
- **Smoke test script:** run from a scratch file outside the repo, as Step 5 commits nothing.
- **Commits:** the Step 6 commit also contains the two `grader.py` changes above (the cost-cap rule and the git author removal).

## 8. LangSmith

- Dataset: `grill-grader-v1` (56 examples: 4 scenarios × 14).
- Experiment: `grader-baseline-opus55` (56 runs, linked to the dataset).
- Experiment: `grader-spread-opus55` (40 runs: 4 base examples × 10 repetitions).
- Tracing project `grill-grader-tests`: the smoke-test trace. LangSmith also created its own `evaluators` project.

## 9. Commits

| Hash | Message |
|---|---|
| `5de7f9e` | eval: set up grader test folder; add briefs |
| `4432b9a` | eval: grader client matching the app |
| `e1bcc4d` | eval: test transcripts for four scenarios |
| `eff5dd2` | eval: LangSmith dataset builder |
| `f9cf6bf` | eval: main grader experiment |
| `147cefe` | eval: spread experiment |
| `4879814` | docs: grader test results |
| (this commit) | docs: grader tests report |
