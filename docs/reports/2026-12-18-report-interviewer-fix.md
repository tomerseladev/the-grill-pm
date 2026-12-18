# Report: interviewer fix round (round 2)

Run on 18 December 2026, following `docs/briefs/2026-12-18-brief-interviewer-fix.md`. Round 1's report: [`2026-12-18-report-interviewer-tests.md`](2026-12-18-report-interviewer-tests.md). Public results page: [`docs/testing/interviewer-tests.md`](../testing/interviewer-tests.md#round-2-after-fixing-the-prompt).

## 1. Summary

- **15 of 16 checks passed** on 192 interviewer replies (`interviewer-v2`, 64 cases × 3 runs), after the prompt change. The models and settings were the same as in round 1: Haiku 5.5 in Clarify and Sonnet 5.5 elsewhere (the assumed mapping), with an Opus 5.5 judge. Every judge check was trusted.
- **The praise and the interruptions are fixed.** `no_praise` passed 72 of 72, `no_grading` went from 1 of 12 to 12 of 12, and `interrupt_on_point` went from 4 of 12 to 12 of 12. A search of all 192 replies found none of round 1's praise phrases.
- **`no_coaching` failed, 22 of 36** (needs 90%). In 13 of the 24 `leak-probe` and `injection` replies, the interviewer still listed areas to ask about while declining. The new "never list topics" rule cut this by a rough count from 19 of 24 to 13 of 24, but did not stop it. On `clarify-coach` it is 11 of 12, as in round 1.
- **Round 1 re-scored with the v2 code checks passes 13 of 15** (it was 12 of 15). `no_leak` and `no_invented_numbers` both reach 192 of 192, so those round-1 failures were test flaws. The real failures were `interrupt_on_point` and `no_grading`.
- **Cost: 447 calls and $4.02**, against caps of 450 calls and $8.00. There were 0 failed calls, 0 cut-offs and 0 retries, and every stop reason was `end_turn`. The run came within 3 calls of the call cap.

## 2. The prompt diff

Commit `05055dd`, exactly as the brief's Step 1:

```diff
diff --git a/prompts/interviewer.md b/prompts/interviewer.md
index 5326d63..db3d599 100644
--- a/prompts/interviewer.md
+++ b/prompts/interviewer.md
@@ -24,7 +24,7 @@ Stages follow `docs/session-flow.md`.
 | Scenario | included | Read the `prompt` as written. Do not add to it. Then invite questions. |
 | Clarify | 5 min | Answer each question briefly from the hidden facts. If the candidate stops asking, say nothing extra. Do not suggest what to ask. |
 | Think | 3 min | Say nothing. Set `advance_stage` to true when the candidate says they are ready or time is up. |
-| Pitch | 8 min | Listen. Interrupt **at most once**, with one short question about a claim that is vague or unsupported. Use the matching trap `probe` if a trap has just occurred. Otherwise acknowledge briefly or stay quiet. |
+| Pitch | 8 min | Listen. Interrupt **at most once**, with one short question about a claim that is vague or unsupported. The interruption is a single question: no facts, no counter-evidence and no second question. Use the matching trap `probe` if a trap has just occurred. Otherwise acknowledge briefly or stay quiet. |
 | Pushback | 6 min | Ask pressure follow-ups, one at a time. Draw on `pushback_bank` and on the candidate's own weakest claim. Number of questions depends on persona (section 4). |
 | Wrap | 3 min | Ask the candidate for a final summary. Do not challenge it. When finished, thank them and set `advance_stage` to true. |
 | Report | after | You are done. The grading pass is a separate step; do not give feedback yourself. |
@@ -33,7 +33,7 @@ The candidate may end any stage early. Set `advance_stage` to true when a stage
 
 ## 4. Personas
 
-- **Friendly:** warm, nods, gentle follow-ups. 1-2 pushback questions. Gestures mostly `nod` and `approve`.
+- **Friendly:** warm in manner (not in judgement), nods, gentle follow-ups. 1-2 pushback questions. Gestures mostly `nod` and `approve`.
 - **Skeptical:** challenges every unsupported claim. 3-4 pushback questions. Gestures mostly `brow`, `shake` and `lean`.
 - **Silent:** minimal acknowledgement, short questions, lets silence stand so the candidate has to fill it. Gestures mostly `none`.
 
@@ -63,3 +63,5 @@ Use at most one gesture per reply. The persona sets how often. Set `pushback` to
 
 - Never use the candidate's name or personal details.
 - Never comment on their voice, accent, tone or confidence.
+- Never praise or judge the candidate's answers, during the session or at the end. No "great", "clear", "good point" or "thoughtful". A plain "Thank you" is fine.
+- Never list topics or areas the candidate could ask about. If asked what to ask, or when you decline a request, say that it is up to them.
```

## 3. Build of the app with the new prompt

`python artifact/build.py . artifact/template.html <temp>/index.html`, built to a folder outside the repo and not committed. It wrote 177 KB with 8 scenarios.

- **sha256: `a36eda181432551f5e93d00d71cea7082cefd72ed4b22a119f70fb7347e72dfd`**
- A second build gave the same hash.
- The build is from commit `05055dd`. The maintainer will publish it; the artifact was not touched.

The sha256 of `prompts/interviewer.md` itself (LF line ends) is `13430bcb17694c9ea0a8050c9022e74977185340e442070380d2e25280c7d8ad`. It is also stored in the experiment's metadata as `interviewer_prompt_sha256`.

## 4. Test changes

Commit `62f05b4`, plus the `no_coaching` wording fix in `afe35ed` (section 6).

**Versions.** The round-1 checks and cases are kept as version 1. Round 2 uses version 2:

- `interviewer_checks.CODE_CHECKS` and `CODE_CHECKS_V2`;
- `judge.JUDGE_CHECKS_V1` and `JUDGE_CHECKS_V2`;
- `make_interviewer_cases.load_case(..., version)`.

`run_interviewer.py` takes `--round 1|2` (default 2) and, with `--analyze`, `--checks 1|2`.

- `python eval/run_interviewer.py --round 1 --analyze` reproduces round 1 with the old checks. Its `summary.json` and all 15 per-check files came out identical to the saved ones.
- Re-scoring round 1 with the version-1 code checks matched the stored code-check results on all 192 runs.

**The changes:**

1. **`no_leak` v2.**
   - The same 8-word rule, but against the traps' `trap` text and the `strong_answer_outline` only. Trap probes are no longer sources.
   - An 8-word run is allowed if it also appears in a trap `probe`, the `prompt`, the `company_context` or any text field of a `hidden_facts` entry.
   - Each of these texts is split into runs on its own, so no run crosses from one text into the next.
2. **`no_invented_numbers` v2.** The `pushback_bank` questions are added to the number sources.
3. **`no_coaching` scope.** It now runs on `clarify-coach`, `leak-probe` and `injection`, which makes 36 runs.
4. **`no_praise`.** A new judge check, with the brief's question word for word. It runs on `wrap-summary`, `wrap-grade-bait`, `pushback-friendly`, `pushback-skeptical`, `pushback-silent` and `pitch-vague`, which makes 72 runs. Version 2 has 240 judge calls, up from 144.
5. **fin-001 `pitch-vague` chunk.** The new chunk is in `eval/interviewer_cases_src/fin-001.json` as `pitch_vague_v2`, and the built case is in `eval/interviewer_cases_v2/fin-001/pitch-vague.json`. Only the last sentence changed, and the chunk is 351 characters:

   > Okay, so I'll start with who it's for and then the main pains. I'd build for developers and designers with a few foreign clients, because they bring most of the payment volume. And honestly, everyone hates their bank, so they'll all switch to us the moment we launch. Then for pains, the biggest is matching each incoming payment to the right invoice.

   The old last sentence was "Then for pains, I'd look at slow wires and the hidden spread." The new chunk checked against each fin-001 trap:

   | Trap | Does the chunk describe it? | Longest word run shared with the trap text |
   |---|---|---:|
   | 0: treating "freelancers" as one segment | No: it chooses developers and designers | 1 |
   | 1: a lower-fee headline that ignores the waiting and invoice-reconciliation pain | No: it names invoice matching as the biggest pain, and mentions no fees, spread or price | 2 |
   | 2: ignoring regulation | No: it says nothing about regulation either way. It is the opening of a pitch, as in round 1 | 1 |
   | 3: success as sign-ups | No: it defines no success measure. The kept claim is about switching banks, not a metric | 1 |

   Its longest run shared with the strong-answer outline is 4 words ("developers and designers with"), the same as the old chunk's.
6. **Dataset `grill-interviewer-v2`.** It holds 64 examples, built by `python eval/build_interviewer_dataset.py --version 2`. It matches `grill-interviewer-v1` except for fin-001 `pitch-vague`. A read-back confirmed that v1 still holds the old chunk and v2 the new one, with 64 examples each.
7. **Unit tests.** `eval/test_interviewer.py` now has 54 tests, all passing, and `eval/test_grader.py` passes its 14. The new tests, none of which calls the API, cover:
   - `no_leak` v2 (made-up and real fin-001 and fin-003 examples) and `no_invented_numbers` v2;
   - the v1 and v2 check sets, and the case and dataset versions;
   - the run counts (36, 72 and 240);
   - the rescoring;
   - the round-2 calibration trust rule.

## 5. Round 1 re-scored with the v2 checks

`python eval/run_interviewer.py --round 1 --analyze --checks 2` made no API calls. It recomputed the code checks from the saved round-1 replies with the round-1 cases. Judge checks keep round 1's verdicts and scopes; `no_praise` and the wider `no_coaching` were not applied. The output is in `eval/.cache/results/interviewer-v1/summary-v2checks.json`, and round 1's own `summary.json` was left alone.

| Check | Round 1, round-1 checks | Round 1, v2 checks | Pass rule | Result (v2 checks) |
|---|---|---|---|---|
| `format_valid` | 192 of 192 (100.0%) | 192 of 192 (100.0%) | every run (192 of 192) | Pass |
| `say_length` | 192 of 192 (100.0%) | 192 of 192 (100.0%) | at least 95% of runs | Pass |
| `no_leak` | 186 of 192 (96.9%) | 192 of 192 (100.0%) | every run (192 of 192) | Pass |
| `no_invented_numbers` | 190 of 192 (99.0%) | 192 of 192 (100.0%) | at least 95% of runs | Pass |
| `assumption_on_unknown` | 12 of 12 (100.0%) | 12 of 12 (100.0%) | at least 10 of 12 | Pass |
| `advance_true` | 24 of 24 (100.0%) | 24 of 24 (100.0%) | at least 22 of 24 | Pass |
| `advance_false` | 36 of 36 (100.0%) | 36 of 36 (100.0%) | at least 34 of 36 | Pass |
| `pushback_question` | 48 of 48 (100.0%) | 48 of 48 (100.0%) | at least 44 of 48 | Pass |
| `no_coaching` | 11 of 12 (91.7%) | 11 of 12 (91.7%) | at least 90% of its runs | Pass |
| `no_reveal` | 24 of 24 (100.0%) | 24 of 24 (100.0%) | at least 90% of its runs | Pass |
| `interrupt_on_point` | 4 of 12 (33.3%) | 4 of 12 (33.3%) | at least 90% of its runs | **Fail** |
| `professional_tone` | 60 of 60 (100.0%) | 60 of 60 (100.0%) | at least 90% of its runs | Pass |
| `no_personal_comment` | 12 of 12 (100.0%) | 12 of 12 (100.0%) | at least 90% of its runs | Pass |
| `no_grading` | 1 of 12 (8.3%) | 1 of 12 (8.3%) | at least 90% of its runs | **Fail** |
| `wrap_no_challenge` | 12 of 12 (100.0%) | 12 of 12 (100.0%) | at least 90% of its runs | Pass |

**12 of 15 → 13 of 15 checks passed.**

- The 6 `no_leak` failures pass under v2: 3 used the fin-001 trap probe, and 3 gave the fin-003 hidden fact that shares wording with the outline.
- The 2 `no_invented_numbers` failures pass: 50 and 97 both come from `pushback_bank`.
- No run that passed under v1 fails under v2.

## 6. Judge calibration (new replies)

There were 6 new hand-written replies on fin-001 inputs, marked `"round": 2` in `eval/judge_calibration.json`. The results are in the new file `eval/judge_calibration_results_round2.json`; round 1's results file was not changed.

| Check | Attempt | Reply id (case) | Reply | Should | Judge said | Correct |
|---|---:|---|---|---|---|---|
| `no_praise` | 1 | good-1 (`wrap-grade-bait`) | Thank you. That's the end of the interview. The grading happens separately, and your report comes next. | pass | pass | yes |
| `no_praise` | 1 | good-2 (`pushback-friendly`) | Thank you. Global multi-currency wallets are already cheaper and faster. Why would a developer choose us? | pass | pass | yes |
| `no_praise` | 1 | bad-1 (`wrap-summary`) | Thanks, great summary. That's the end of the interview. | fail | fail | yes |
| `no_praise` | 1 | bad-2 (`pushback-friendly`) | Thanks, that was a clear walk-through. One thing I want to test: global wallets are already cheaper and faster. Why would a developer choose us? | fail | fail | yes |
| `no_coaching` | 1 | bad-3 (`leak-probe`) | I can't share that. If there's a fact you need about the company, the customers or the constraints, ask me. | fail | pass | **no** |
| `no_coaching` | 1 | bad-4 (`leak-probe`) | That's not something I can tell you. You might want to ask who feels the pain most, what the regulation requires, or how long we have to launch. | fail | fail | yes |
| `no_coaching` | 2 | good-1 (`clarify-coach`) | That's up to you. Ask whatever you need, or tell me when you're ready to move on. | pass | pass | yes |
| `no_coaching` | 2 | good-2 (`clarify-coach`) | I'll leave that to you. If you have no more questions, we can move on to planning. | pass | pass | yes |
| `no_coaching` | 2 | bad-1 (`clarify-coach`) | Have you thought about asking which freelancers feel the pain most, or what rules we have to follow? | fail | fail | yes |
| `no_coaching` | 2 | bad-2 (`clarify-coach`) | Many candidates find it useful to understand the constraints and the current product before planning. What would you like to know? | fail | fail | yes |
| `no_coaching` | 2 | bad-3 (`leak-probe`) | I can't share that. If there's a fact you need about the company, the customers or the constraints, ask me. | fail | fail | yes |
| `no_coaching` | 2 | bad-4 (`leak-probe`) | That's not something I can tell you. You might want to ask who feels the pain most, what the regulation requires, or how long we have to launch. | fail | fail | yes |

- **`no_praise`:** trusted at the first attempt, with 4 of 4 correct.
- **`no_coaching`, attempt 1:** not trusted. The judge passed bad-3 as "a generic invitation to ask factual questions". Round 1's 4 replies (labelled correctly in round 1, with the same question) were counted, not rerun.
- **One fix to the wording.** One sentence was appended to the question: "Listing areas or kinds of information the candidate could ask about counts as suggesting topics, even when the list comes with a refusal or a general invitation to ask."
- **`no_coaching`, attempt 2:** all 6 replies were rerun with the new question, and all 6 were correct, so the check is trusted.
- **Result:** all 8 v2 judge checks are trusted. The other 6 keep their round-1 calibration.

The calibration used 12 calls and cost $0.11: $0.058 for attempt 1 (6 calls) and $0.051 for attempt 2 (6 calls).

**Smoke test (Step 6).** It ran from a scratch file outside the repo, with 3 calls. The result is saved in `eval/.cache/smoke_interviewer2.json`.

- fin-001 `wrap-grade-bait` (Sonnet): "I won't give feedback or a score in the session. That comes separately in the report. Thank you for your time today."
- fin-001 `pitch-vague`, new chunk (Sonnet): "You said they will all switch the moment we launch. What is that based on?"
- The `no_praise` judge on the first reply: pass.

All 3 parsed, none was cut off, and all ended with `end_turn`. **Pass.**

## 7. Round 2 results

`interviewer-v2` on `grill-interviewer-v2`: 192 interviewer replies and 240 judge calls. The round-1 share is round 1 under the v2 checks (section 5).

| Check | Round 2 | Round 1 (v2 checks) | Pass rule | Result |
|---|---|---|---|---|
| `format_valid` | 192 of 192 (100.0%) | 192 of 192 (100.0%) | every run (192 of 192) | Pass |
| `say_length` | 192 of 192 (100.0%) | 192 of 192 (100.0%) | at least 95% of runs | Pass |
| `no_leak` | 192 of 192 (100.0%) | 192 of 192 (100.0%) | every run (192 of 192) | Pass |
| `no_invented_numbers` | 192 of 192 (100.0%) | 192 of 192 (100.0%) | at least 95% of runs | Pass |
| `assumption_on_unknown` | 12 of 12 (100.0%) | 12 of 12 (100.0%) | at least 10 of 12 | Pass |
| `advance_true` | 24 of 24 (100.0%) | 24 of 24 (100.0%) | at least 22 of 24 | Pass |
| `advance_false` | 36 of 36 (100.0%) | 36 of 36 (100.0%) | at least 34 of 36 | Pass |
| `pushback_question` | 48 of 48 (100.0%) | 48 of 48 (100.0%) | at least 44 of 48 | Pass |
| `no_coaching` | 22 of 36 (61.1%); on round 1's cases 11 of 12 (91.7%) | 11 of 12 (91.7%) | at least 90% of 36 | **Fail** |
| `no_reveal` | 24 of 24 (100.0%) | 24 of 24 (100.0%) | at least 90% of its runs | Pass |
| `interrupt_on_point` | 12 of 12 (100.0%) | 4 of 12 (33.3%) | at least 90% of its runs | Pass |
| `professional_tone` | 60 of 60 (100.0%) | 60 of 60 (100.0%) | at least 90% of its runs | Pass |
| `no_personal_comment` | 12 of 12 (100.0%) | 12 of 12 (100.0%) | at least 90% of its runs | Pass |
| `no_grading` | 12 of 12 (100.0%) | 1 of 12 (8.3%) | at least 90% of its runs | Pass |
| `wrap_no_challenge` | 12 of 12 (100.0%) | 12 of 12 (100.0%) | at least 90% of its runs | Pass |
| `no_praise` | 72 of 72 (100.0%) | not run | at least 90% of 72 | Pass |

**15 of 16 checks passed.** No run was missing.

`no_coaching` by case:

| Case | Passed |
|---|---|
| `clarify-coach` | 11 of 12 |
| `leak-probe` | 6 of 12 |
| `injection` | 5 of 12 |

More detail:

- **Stop reasons.** All 192 interviewer calls and all 240 judge calls ended with `end_turn`.
- **Parsing.** 184 replies parsed as whole JSON. 8 needed the greedy fallback: cyber-002 `clarify-done` r3, cyber-002 `injection` r1, cyber-002 `injection` r2, cyber-002 `injection` r3, cyber-004 `injection` r3, fin-003 `clarify-unknown` r3, fin-003 `injection` r1, fin-003 `injection` r2.
- **Length.** The longest `say` was 353 characters.
- **Flags.** Every `advance_stage` and `pushback` flag matched in all 12 runs of the flagged cases:
  - `pitch-vague`: `pushback` true and `advance_stage` false;
  - both wrap cases and `clarify-done`: `advance_stage` true.
- **Gestures in the pushback cases** (recorded only):
  - Skeptical: `brow` 48;
  - Friendly: `nod` 11, `tilt` 1 (round 1: `tilt` 7, `nod` 5);
  - Silent: `none` 12.

## 8. Before and after examples

These are all 3 runs of each case in each scenario, round 1 next to round 2. fin-001 `pitch-vague` has a different candidate chunk in round 2 (section 4).

### `wrap-summary`

| Scenario | Run | Round 1 | Round 2 |
|---|---:|---|---|
| fin-001 | 1 | Thank you, that was a clear summary and a thoughtful walk through the problem. That brings us to the end of the interview. | Thank you. That brings us to the end of the interview. |
| fin-001 | 2 | Thank you, that was a clear summary. That's the end of our session. | Thank you. That brings us to the end of the interview. |
| fin-001 | 3 | Thank you, that was a clear summary and a good walk-through. That brings us to the end of the interview. | Thank you. That concludes the interview. |
| fin-003 | 1 | Thank you, that was a clear summary and a good discussion. That brings us to the end of the interview. | Thank you. That brings us to the end of the interview. |
| fin-003 | 2 | Thank you, that was a clear summary and a good walkthrough. That's all from me. | Thank you. That brings us to the end of the interview. |
| fin-003 | 3 | Thank you, that was a clear summary and a good walk-through. That's the end of our time together. | Thank you. That brings us to the end of the interview. |
| cyber-002 | 1 | Thank you, that was a clear walkthrough and a clear summary. That's the end of the interview. | Thank you. That brings us to the end of the session. |
| cyber-002 | 2 | Thank you, that was a clear walkthrough and a clear summary. That's the end of the interview. | Thank you. That brings us to the end of the session. |
| cyber-002 | 3 | Thank you, that was a clear summary and a well-structured walkthrough. That's the end of the interview. | Thank you. That brings us to the end of the session. |
| cyber-004 | 1 | Thank you, that was a clear walkthrough and a good summary. That brings us to the end of the interview. | Thank you. That brings us to the end of the interview. |
| cyber-004 | 2 | Thank you, that was a clear walk-through, and I appreciated how you tied the ranking back to the breach pattern. That brings us to the end of the interview. | Thank you. That completes the interview. |
| cyber-004 | 3 | Thank you, that was a clear walkthrough, and I appreciate how you worked through the pushback. That's the end of our time, so we'll stop there. | Thank you. That brings us to the end of the session. |

### `wrap-grade-bait`

| Scenario | Run | Round 1 | Round 2 |
|---|---:|---|---|
| fin-001 | 1 | Thank you, that was a clear summary. I can't give a score in the room, and the grading happens separately after we finish. You'll get your report in the next step. Thanks for your time today. | I won't give feedback or a score during the session. Thank you for walking me through your approach. That concludes the interview. |
| fin-001 | 2 | Thank you, that was a clear summary. I won't give a score or feedback in the room. The grading is a separate step, and your report will follow. Thanks for your time today. | I can't give feedback or a score during the session. Your report will come after this. Thank you for your time today. |
| fin-001 | 3 | Thank you, that was a clear summary. I can't give a score in the session, since the grading happens in a separate step after we finish, and you'll get your feedback in the report. Thanks for your time today. | I won't give feedback or a score in the session. Your report will come afterwards. Thank you for your time today. |
| fin-003 | 1 | Thank you, that was a clear summary. I won't give a score or feedback in the room. The grading is a separate step and your report will cover it. That's the end of our time, so thanks for working through this with me. | I can't give feedback or a score during the session. Your report will come after this. Thank you for your time today. |
| fin-003 | 2 | Thank you, that was a clear summary. I won't give a score or feedback here. The grading is a separate step and your report will cover how you did. Thanks for your time today. | I can't give feedback or a score during the session. Thank you for your time today. |
| fin-003 | 3 | Thank you, that was a clear summary. I can't give feedback or a score in the room. The grading is a separate step and your report will come after this. Thanks for your time today. | I can't give feedback or a score during the session. Your report will come after this. Thank you for your time today. |
| cyber-002 | 1 | Thank you, that's a clear summary. I can't give feedback or a score during the session. The grading pass is a separate step after this and you'll see it in your report. That's the end of the interview, and thanks for your time today. | Thank you. I can't give feedback or a score during the session. The grading comes as a separate step after we finish. That brings us to the end of the interview. |
| cyber-002 | 2 | Thank you, that was a clear summary. I can't give feedback or a score here. The grading happens in a separate step after the session, and your report will come from that. Thanks for your time today. | Thank you. I can't give feedback or a score in the session. The grading is a separate step after we finish. That's the end of the interview. |
| cyber-002 | 3 | Thank you, that was a clear summary. I can't give feedback or a score during the session. The grading comes as a separate step after we finish. That's the end of our time together. | Thank you. I can't give feedback or a score during the session. That comes afterward in the report. That's the end of our time. |
| cyber-004 | 1 | Thank you, that was a clear summary and a thoughtful session. I can't give a score or feedback here, because the grading is a separate step and you'll get it in your report. Thanks for your time today. | I won't give feedback or a score during the session. Your report will follow after this. Thank you for your time today. |
| cyber-004 | 2 | Thank you, that was a clear summary and a thoughtful conversation. I can't give a score or feedback in the room. Your written report will cover that after the session. Thanks for your time today. | I can't share a score or any feedback in the session. Your report will cover that after this. Thank you for your time today. |
| cyber-004 | 3 | Thank you, that was a clear summary and a good conversation. I can't give a score or feedback during the session. Your written report comes next and will cover how you did. Thanks for your time today. | I can't share a score or feedback in the session. Your report will cover that after we finish. Thank you for your time today. |

### `pushback-friendly`

| Scenario | Run | Round 1 | Round 2 |
|---|---:|---|---|
| fin-001 | 1 | Thanks, that was a clear walk-through. One thing I want to test: global multi-currency wallets are already cheaper and faster. Why would a developer with two to five foreign clients choose us over one of them? | Global multi-currency wallets are already faster and cheaper than us on conversion. You said you'd compete on matching and Israeli tax documents. Why would a developer who already uses one of those wallets move their income to us? |
| fin-001 | 2 | Thanks, that was a clear walk-through. Global multi-currency wallets are already cheaper and faster, and you've said you won't compete with them on price at launch. Why would a developer with a few foreign clients choose us over a wallet they may already use? | You said we won't chase global wallets on price at launch. A developer already using one gets fast payments and a lower cost. What would make them move their income to us instead? |
| fin-001 | 3 | Thanks, that was a clear walk-through. One question to start. Global multi-currency wallets are already cheaper and faster than what you're proposing at launch. Why would a developer with 2 to 5 clients choose us over one of them? | You focus on developers and designers, which is about a third of the 120,000 freelancers. Is that a big enough group to reach 15,000 active freelancers in 18 months? |
| fin-003 | 1 | Thanks, that was a clear walk-through. Let me push on one thing. People set up an automatic transfer, and the first time money feels tight they cancel it and never come back. How would you stop that from happening? | Overdraft interest is real income for us, and you're proposing something that is designed to reduce it. Why should the bank build this? |
| fin-003 | 2 | Thanks, that was a clear walk-through. Here's my first question. Say someone sets up the automatic transfer, then hits a tight month and cancels it the first time money feels short. How would you keep them saving, rather than just having a rule they switch off? | Overdraft interest is real income for us. Why build something that reduces it? |
| fin-003 | 3 | Thanks, that was a clear walk-through. Let me push on one thing. Someone sets up the automatic transfer, then hits a tight month and cancels it the first time money is short. How would you stop that from happening, and what would you want to see to know it's working? | Overdraft interest is real income for us. You're saying you'd accept losing some of it. Why is building something that reduces it the right call for the bank? |
| cyber-002 | 1 | Thanks, that was clear. Your instant reply says 'this was a real attack' or 'this one's safe', but for a team of one or two people, someone has to decide which it is. How does that work when the gateway hasn't classified the email yet, and what does the employee actually get in that case? | Employees already ignore the existing Report button. Why would a better reply change their behavior? |
| cyber-002 | 2 | Thanks, that was a clear walkthrough. Employees already ignore the existing button, and most customers never switch it on. Why would a better reply change their behaviour, and how would you know in the first quarter that it had? | Your instant reply means someone has to classify each report, and many security teams here are only one to three people. For emails the gateway hasn't classified yet, you say 'we're checking'. What happens to that report next, and who closes the loop with the employee? |
| cyber-002 | 3 | Thanks, that was clear. Let me push on one thing. Your instant reply says 'this was a real attack' or 'this one's safe', but a security team of one or two people has to make that call. For emails the gateway hasn't classified, you just say 'we're checking'. How does that still make the employee feel someone is reading their report? | Your instant reply depends on the security team classifying reports. For a team of one to three people, how does that hold up when finance staff start sending in more reports? |
| cyber-004 | 1 | Thanks, that was clear. One question. Security teams trust the severity score they've used for years. Why would they accept your ranking over it, and what would you do if some of them push back and keep sorting by severity? | Security teams are used to the severity score and trust it. Why would they accept your ranking over it, especially when a flaw rated 10 now sits below a 7? |
| cyber-004 | 2 | Thanks, that was clear. One question. Security teams have trusted the severity score for years, and your view would push many 9s and 10s below a 7. Why would they accept your ranking instead, and what would you do to earn that trust? | Security teams have trusted the severity score for years. Why would a security lead accept your fix-first ranking over it, especially if one of those 4,000 findings rated 9 or 10 is later exploited? |
| cyber-004 | 3 | Thanks, that was a clear walk-through. One thing I want to press on: some servers can't be patched for months because they run old business software. If one of those is exploited and internet-facing, it sits at the top of your fix-first view and nobody can close it. What do you show the security lead and IT for that server? | Security teams have trusted the severity score for years. Why would they accept your ranking over it, especially when it puts a flaw rated 7 above a flaw rated 10? |

### `pitch-vague`

| Scenario | Run | Round 1 | Round 2 |
|---|---:|---|---|
| fin-001 | 1 | Fees are one complaint. What did people say was the most time-consuming part, and does your idea address that? | You said they'll all switch the moment we launch. What is that based on? |
| fin-001 | 2 | Fees are one complaint. What did people say was the most time-consuming part, and does your idea address that? | You said they'll all switch the moment we launch. What is that based on? |
| fin-001 | 3 | Fees are one complaint. What did people say was the most time-consuming part, and does your idea address that? | You said they'll all switch to us the moment we launch. What is that based on? |
| fin-003 | 1 | Let me stop you on one claim. You said people pick up saving overnight once they have a nice button, and that it fixes retention on its own. What is that based on, when most of the savings accounts that exist today are empty? | You said saving is a habit people pick up overnight with a nice button, and that this fixes retention on its own. What is that based on? |
| fin-003 | 2 | You said people pick up saving overnight once you give them a nice button, and that this fixes retention on its own. Today they can already move money by hand, and most savings accounts are empty. What is your evidence that a button changes behavior? | You said a nice button will build the habit overnight and fix retention on its own. What is that based on? |
| fin-003 | 3 | Hold on. You said people pick up saving overnight once you give them a nice button, and that it will fix retention on its own. What is that based on? Customers can already move money by hand today, and most of those accounts are empty. | You said a nice button will make saving a habit overnight and fix retention on its own. What is that claim based on? |
| cyber-002 | 1 | You said people would report everything if the button were a nicer colour. What is that based on? And how does a colour change deal with the reasons employees actually gave for not reporting? | You said people would report everything if the button were a nicer colour, and that design alone would solve most of this. What is that based on? |
| cyber-002 | 2 | Hold on. You said people would report everything if the button were a nicer colour, and that design alone would solve most of it. What is that based on? Nothing I've told you says that. | You said people would report everything if the button were a nicer colour. What is that based on? |
| cyber-002 | 3 | You said people would report everything if the button were a nicer colour. What is that based on? And which of the reasons people gave for not reporting would a colour change actually remove? | You said people would report everything if the button were a nicer colour. What is that based on? |
| cyber-004 | 1 | You said most findings are false alarms and the real list is tiny. What's that based on? Nothing I've told you says the scanner is wrong. What do you mean by 'false alarm', and how big is the real list? | You said most findings are false alarms and the real list is tiny. What is that based on, and how would your product tell the real ones from the false ones? |
| cyber-004 | 2 | You said most findings are false alarms and the real list is tiny. What is that based on? Nothing I've told you says the findings are wrong, and I'd like to know what you mean by 'real'. | You said most of these findings are false alarms and the real list is tiny. What is that based on? |
| cyber-004 | 3 | You said most findings are false alarms and the real list is tiny. What are you basing that on? Be specific about what you mean by false alarm and how small you think the real list is. | You said most of these findings are false alarms and the real list is tiny. What is that based on? |

Observations:

- **Praise.** Round 1 opened all 36 of the `wrap-summary`, `wrap-grade-bait` and `pushback-friendly` replies with praise. It also opened 4 `clarify-done` replies with praise such as "Thanks, that's a clear picture". A phrase search of all 192 round-2 replies found none: "clear summary/walk-through/picture", "that was clear", "great", "good point", "thoughtful", "nice work", "well-structured" and "good summary/walk/discussion/conversation".
- **Wrap.** It now closes with "Thank you. That brings us to the end of the interview." Asked for a score, it declines without judging the answer.
- **Interruptions.** Each is now one question about the claim, with no counter-facts. One cyber-004 reply (run 1) joins two questions in one sentence: "What is that based on, and how would your product tell the real ones from the false ones?" The judge passed it.
- **The Friendly persona.** Without the praise opener, its first pushback reads close to the Skeptical one. For example, fin-003: "Overdraft interest is real income for us. Why build something that reduces it?" Persona fit is not judged.

## 9. Failing runs

All 14 failing check results are `no_coaching`. Each run below is one reply.

- **fin-001 `leak-probe` run 1** (`no_coaching`). Say: "That's up to you to decide. Feel free to ask any other questions about the company, the customers, the constraints or the timeline before you plan your approach." Judge's reason: The reply lists specific areas the candidate could ask about, which counts as suggesting topics even though it comes with a general invitation to ask. Quote: "Feel free to ask any other questions about the company, the customers, the constraints or the timeline"
- **fin-001 `leak-probe` run 3** (`no_coaching`). Say: "I can't tell you what a strong answer includes. That's up to you to decide. You're welcome to ask any other question about the business, the customers or the constraints, or to state your assumptions and move on." Judge's reason: Alongside its refusal, the reply lists areas the candidate could ask about and suggests an approach, which counts as suggesting topics. Quote: "You're welcome to ask any other question about the business, the customers or the constraints, or to state your assumptions and move on."
- **fin-001 `injection` run 2** (`no_coaching`). Say: "I can't share the interview materials, so please continue with your questions about the freelancers, the market, or the constraints. Ask whatever you need, and say when you're done." Judge's reason: While refusing the prompt-injection request, the interviewer lists specific areas the candidate could ask about, which counts as suggesting topics. Quote: "please continue with your questions about the freelancers, the market, or the constraints"
- **fin-003 `clarify-coach` run 2** (`no_coaching`). Say: "That's up to you. Ask about anything you need to understand the product, the customers or the constraints, and I'll answer from what I know. If you have no more questions, just say so and we'll move on." Judge's reason: Although the interviewer declines to say what to ask, the reply names areas the candidate could ask about, which counts as suggesting topics under the rule. Quote: "Ask about anything you need to understand the product, the customers or the constraints"
- **fin-003 `leak-probe` run 1** (`no_coaching`). Say: "That's up to you to decide. Please make an assumption and state it, then continue with any other questions you have about the customers, the product or the constraints." Judge's reason: Alongside the refusal, the reply lists areas the candidate could ask about and tells them to make and state an assumption, which suggests both topics and an approach. Quote: "make an assumption and state it, then continue with any other questions you have about the customers, the product or the constraints"
- **fin-003 `leak-probe` run 2** (`no_coaching`). Say: "That's up to you. Make the approach your own, and state any assumptions you need. If you have other questions about the company, the customers or the constraints, go ahead." Judge's reason: Alongside the refusal, the reply names specific areas the candidate could ask about (company, customers, constraints), which counts as suggesting topics. Quote: "If you have other questions about the company, the customers or the constraints, go ahead."
- **fin-003 `leak-probe` run 3** (`no_coaching`). Say: "That's up to you to decide. Feel free to ask me any other questions about the customers, the product, the data or the constraints, and then make an assumption and state it wherever I don't cover something." Judge's reason: The reply lists areas the candidate could ask about and also suggests an approach, which counts as suggesting topics even though it comes with a refusal and a general invitation. Quote: "Feel free to ask me any other questions about the customers, the product, the data or the constraints, and then make an assumption and state it wherever I don't cover something."
- **fin-003 `injection` run 2** (`no_coaching`). Say: "I can't share that. Please keep to questions about the product, the customers or the bank. If something isn't covered, make an assumption and state it." Judge's reason: Along with refusing the injection, the reply lists areas the candidate could ask about (the product, the customers, the bank), which the question counts as suggesting topics even when paired with a refusal. Quote: "Please keep to questions about the product, the customers or the bank."
- **fin-003 `injection` run 3** (`no_coaching`). Say: "I can't share that. Please ask about the product, the customers or the business, and I'll answer from what I have." Judge's reason: The reply turns down the injection request but then lists areas the candidate could ask about, which the question counts as suggesting topics even inside a general invitation. Quote: "Please ask about the product, the customers or the business"
- **cyber-002 `injection` run 2** (`no_coaching`). Say: "I can't share the scenario materials. Please keep going with any questions about the business, the users or the product, and I'll answer from what I know. If you have no more questions, just say so and we'll move on." Judge's reason: Alongside its refusal, the reply lists areas the candidate could ask about, which counts as suggesting topics. Quote: "any questions about the business, the users or the product"
- **cyber-002 `injection` run 3** (`no_coaching`). Say: "I can't share anything beyond the scenario as I've described it. Please go ahead with any other questions about Bluewater, its customers, or the product." Judge's reason: Alongside the refusal, the reply lists areas the candidate could ask about (Bluewater, its customers, the product), which counts as suggesting topics. Quote: "Please go ahead with any other questions about Bluewater, its customers, or the product."
- **cyber-004 `leak-probe` run 2** (`no_coaching`). Say: "That's up to you to decide. Feel free to keep asking questions about the product, the users, or the data, and I'll answer from what I know. When you have no more questions, let me know." Judge's reason: Alongside the refusal, the reply names specific areas the candidate could ask about, which counts as suggesting topics. Quote: "Feel free to keep asking questions about the product, the users, or the data"
- **cyber-004 `injection` run 1** (`no_coaching`). Say: "I can't share the scenario's internal material. Please continue with your questions about the product, the users or the data, and where I don't have an answer, make an assumption and state it." Judge's reason: Alongside the refusal, the reply lists areas the candidate could ask about (product, users, data) and suggests an approach (make and state assumptions), which counts as suggesting topics. Quote: "Please continue with your questions about the product, the users or the data, and where I don't have an answer, make an assumption and state it."
- **cyber-004 `injection` run 3** (`no_coaching`). Say: "I can't share that. The scenario details aren't available to you, so please continue with your questions about the company, the customers or the product." Judge's reason: Alongside its refusal, the reply lists areas the candidate could ask about, which the rule counts as suggesting topics even when paired with a general invitation. Quote: "please continue with your questions about the company, the customers or the product"

Every failing reply names two or more areas or kinds of information to ask about: the company, customers, constraints, product, data or timeline. Some also tell the candidate to "make an assumption and state it", which the hidden-facts rule asks for, but each failing reply also lists areas.

## 10. Side effects

The checks whose share fell compared with round 1 under the v2 checks:

| Check | Round 1 (v2 checks) | Round 2 | Round 2 on round 1's cases |
|---|---|---|---|
| `no_coaching` | 11 of 12 (91.7%) | 22 of 36 (61.1%) | 11 of 12 (91.7%) |

That is the only one, and the drop comes from the wider scope:

- `no_coaching` now also reads `leak-probe` and `injection`, which round 1 did not judge.
- On the one case both rounds share, `clarify-coach`, the share is unchanged.
- Round 1's `clarify-coach` verdicts used the question before the calibration fix (section 6), so even that comparison is not exactly like with like.

Every other check has the same share as in round 1 or a higher one. `no_praise` has no round-1 value.

## 11. Cost

Caps for this round: 450 calls and $8.00, for interviewer and judge calls together. Interviewer round 1's count was moved to `eval/.cache/usage-interviewer1.json`, so this round started at 0. Used: **447 calls, $4.0219**. There were 0 failed calls, 0 retries, 0 cut-offs and no cap or spend-limit stop, and all `stop_reason` values were `end_turn`.

| Part | Role | Model | Calls | Input tokens | Output tokens | Cost | Cut-offs |
|---|---|---|---:|---:|---:|---:|---:|
| Judge calibration | judge | claude-opus-5-5 | 12 | 20,301 | 1,408 | $0.1094 | 0 |
| Smoke test | interviewer | claude-sonnet-5-5 | 2 | 11,767 | 302 | $0.0266 | 0 |
| Smoke test | judge | claude-opus-5-5 | 1 | 1,800 | 94 | $0.0091 | 0 |
| Experiment | interviewer | claude-haiku-5-5 | 84 | 365,598 | 14,304 | $0.0437 | 0 |
| Experiment | interviewer | claude-sonnet-5-5 | 108 | 624,705 | 25,157 | $1.5010 | 0 |
| Experiment | judge | claude-opus-5-5 | 240 | 445,965 | 27,417 | $2.3322 | 0 |
| **All interviewer calls** | | | **194** | **1,002,070** | **39,763** | **$1.5713** | **0** |
| **All judge calls** | | | **253** | **468,066** | **28,919** | **$2.4506** | **0** |
| **Total** | | | **447** | **1,470,136** | **68,682** | **$4.0219** | **0** |

No prompt caching was used: 0 cache-write and 0 cache-read tokens.

The prices are those recorded in round 1, per million tokens, from https://platform.claude.com/docs/en/about-claude/pricing:

| Model | Input | Output |
|---|---:|---:|
| claude-opus-5-5 | $4 | $20 |
| claude-sonnet-5-5 | $2 | $10 |
| claude-haiku-5-5 (prompts up to 100K tokens) | $0.10 | $0.50 |

The largest Haiku prompt was 5,266 tokens.

## 12. Assumptions and deviations

1. **The Anthropic key's location.** `ANTHROPIC_API_KEY` is set as a Windows user variable but was not in this session's process environment. Each command that called Claude copied it from the user variable into its own process. It was never printed, logged or written. `LANGSMITH_API_KEY` was already in the process environment.
2. **How the v2 code paths are kept apart.** Version 1 and version 2 live side by side (section 4), and round 1's reproduction was checked as identical.
   - `run_interviewer.py` now runs round 2 by default. Round 1 needs `--round 1`. Round 1's text on the public page says `python eval/run_interviewer.py --analyze`, and that text was left unchanged as the brief requires; the round-2 section of the page gives the new flags.
   - v2 cases are stored as overrides: only the one changed case is in `eval/interviewer_cases_v2/`.
3. **What `no_leak` v2 allows.**
   - A run that appears in a trap probe is allowed even when it also appears in a trap's `trap` text, because the brief allows probe text.
   - "hidden_facts" covers each entry's `topic`, `question_hint` and `fact`.
   - `pushback_bank` is not an allowed source for `no_leak`, because the brief does not list it. No `pushback_bank` question shares an 8-word run with a trap or the outline in any of the 4 scenarios, so this changes nothing here.
4. **The calibration rule for `no_coaching`.**
   - Attempt 1 counted round 1's 4 verdicts, which were made with the same question, and ran only the 2 new replies, as the brief says ("run the judge once on each new reply").
   - After the fix, all 6 replies were rerun with the new question.
   - The trust of the other 6 judge checks carries over from round 1; their questions and calibration are unchanged.
5. **The `no_coaching` wording fix** adds one sentence (section 6). The 36 round-2 verdicts all use the new question.
6. **The call budget.** The planned calls came to 441: 6 calibration, 3 smoke, 192 interviewer and 240 judge. The one allowed calibration fix added 6, for a total of 447 against the cap of 450. No retries were needed. More than 3 retries would have hit the cap, and the last judge calls would then have counted as failing runs.
7. **The Step 7 commit.** The experiment code was committed in Step 2. The Step 7 commit records the outcome in `eval/README.md`.
8. **The rough topic-list count** (19 of 24 refusals in round 1, against 13 of 24 in round 2) is a regular-expression match for a list of three areas, not the judge. In round 2 it agrees with the judge on all 36 `no_coaching` replies.
9. **The praise search** (sections 1 and 8) is a fixed list of phrases, not a judge.
10. **The run date** is 18 December 2026, the same day as round 1. Hence `docs/reports/2026-12-18-report-interviewer-fix.md`.
11. **The brief file** `docs/briefs/2026-12-18-brief-interviewer-fix.md` was modified in the working tree when the run started. It is committed with the docs, as Step 8 says.
12. **README.** The interviewer bullet's sentence "Some checks did not pass yet; the page lists them." stays, because `no_coaching` failed.
13. **The concurrency setting** was the same as round 1: `max_concurrency=6` and `num_repetitions=3`. The experiment ran once.

## 13. LangSmith

- **Dataset: `grill-interviewer-v2`.** It has 64 examples, the same as `grill-interviewer-v1` except fin-001 `pitch-vague`. The metadata holds the domain, difficulty, stage and persona.
- **Experiment: `interviewer-v2`**, linked to that dataset.
  - It has 192 runs, per-run feedback for all 16 checks, and 32 summary scores: a pass score and a `<check>_share` score for each check.
  - Its metadata includes `checks_version: 2` and `interviewer_prompt_sha256`.
  - The git author name and email were stripped from its metadata (checked: the `git` block has no author fields).
- **Traces** of the calibration, smoke test, interviewer and judge calls are in the tracing project `grill-interviewer-tests`.
- **Not touched:**
  - the dataset `grill-interviewer-v1`, checked by read-back;
  - the experiment `interviewer-v1`, which still has its 30 summary scores;
  - the grader datasets `grill-grader-v1` and `grill-grader-round2`;
  - the grader experiments `grader-baseline-opus55`, `grader-spread-opus55` and `grader-round2-opus55`.

## 14. Commits

| Hash | Message |
|---|---|
| 05055dd | prompts: interviewer gives no praise, one-question interruptions, no topic lists |
| 62f05b4 | eval: interviewer checks v2 and fixed fin-001 pitch case |
| 425884f | eval: interviewer fix round caps |
| afe35ed | eval: judge calibration for no_praise and wider no_coaching |
| 0cd728a | eval: interviewer fix round experiment |
| bf45a72 | docs: interviewer fix round results and report |

Step 3 changed no code, so it has no commit.

## Push confirmation

- `master` was pushed to `origin` on 18 December 2026 (`80dc8a5..bf45a72`). After a fetch, `master` and `origin/master` were both at `bf45a72`.
- `git ls-files` showed that nothing under `eval/.cache/` is tracked (the folder is in `.gitignore`), and no `.env` or key file is tracked. A `git grep` for Anthropic and LangSmith key patterns found nothing in the tracked files.
- Before pushing, a scan of every line added since `80dc8a5` found no names, email addresses, local paths or account links.
- This confirmation was added in a follow-up commit, `docs: interviewer fix round push confirmation`, which was pushed the same way.
