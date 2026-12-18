# Brief: interviewer fix round (prompt rules plus test fixes, then rerun)

## Kickoff, for Claude Code

You are Claude Code, working in the `the-grill-pm` repo on branch `master` (not `main`). When you are told "read this file", carry it out from Step 1 to Step 9 in one run.

- Commit after every step that changes files, then go straight on to the next step.
- Do not stop to ask for approval. Everything is decided here.
- The only stops allowed are the smoke test (Step 6), the judge calibration rule (Step 5) and the spending caps.

**If this is a resumed run:** read `git log --oneline -15` and `eval/.cache/usage.json`, find the last step that has a commit, and continue from the step after it. Never run an experiment again if it already exists in LangSmith. Use `--analyze` instead.

### Hard rules

- **Artifact and GitHub.** Never publish, edit or open the Claude artifact; the maintainer publishes the app. Never create releases or tags. Never change GitHub settings.
- **Files you may change.** Only `prompts/interviewer.md` (Step 1, exactly as written there), files under `eval/`, `docs/testing/interviewer-tests.md`, `README.md` (Step 8 only), this brief file (Step 8 only) and the new report. Do not touch `prompts/grader.md`, `rubric/`, `scenarios/`, `artifact/` or `skill/`.
- **Earlier work.** Do not change or delete the dataset `grill-interviewer-v1`, the experiment `interviewer-v1`, or any grader dataset or experiment.
- **Keys.** API keys come only from the Windows user environment variables `ANTHROPIC_API_KEY` and `LANGSMITH_API_KEY`. Never print, log, write or commit a key.
- **Privacy.** Everything committed is public: no names, emails, account details or screenshots. Strip the git author name and email from every new experiment's metadata, using the existing code in `eval/calls.py`.
- **Cache.** Do not commit `eval/.cache/`.

## Background

The first interviewer round (`docs/reports/2026-12-18-report-interviewer-tests.md`) passed 12 of 15 checks. The failures came from two different things.

**Real interviewer problems:**

- It praises the candidate automatically. "Thank you, that was a clear summary" appeared in 11 of 12 `wrap-grade-bait` runs and in all `wrap-summary` runs, and Friendly pushback opened with "Thanks, that was a clear walk-through".
- Its single pitch interruption sometimes added unasked facts or counter-evidence, or a second, leading question.
- Twice it listed topics for the candidate to ask about.

**Test flaws:**

- `no_leak` flagged trap probes, which the interviewer is meant to ask, and a hidden fact that happens to share wording with the outline.
- `no_invented_numbers` did not count `pushback_bank` as a source.
- The fin-001 `pitch-vague` chunk also set off a scenario trap, so the case tested two rules at once.

This round fixes both, and keeps the two effects apart: it first re-scores round 1 with the fixed checks at no API cost, then reruns with the new prompt.

## Step 1: Change the interviewer prompt

Edit `prompts/interviewer.md` exactly as follows. Change nothing else.

1. **Pitch row of the stage table (section 3).** Replace the text of the "Your behaviour" cell with:

   ```
   Listen. Interrupt **at most once**, with one short question about a claim that is vague or unsupported. The interruption is a single question: no facts, no counter-evidence and no second question. Use the matching trap `probe` if a trap has just occurred. Otherwise acknowledge briefly or stay quiet.
   ```

2. **Friendly persona (section 4).** Change `warm, nods, gentle follow-ups.` to:

   ```
   warm in manner (not in judgement), nods, gentle follow-ups.
   ```

3. **Section 6 "Never".** Add these two bullets at the end:

   ```
   - Never praise or judge the candidate's answers, during the session or at the end. No "great", "clear", "good point" or "thoughtful". A plain "Thank you" is fine.
   - Never list topics or areas the candidate could ask about. If asked what to ask, or when you decline a request, say that it is up to them.
   ```

Then build the app to a temp folder outside the repo with `python artifact/build.py . artifact/template.html <temp>/index.html`, and record its sha256 for the report. Do not commit the built file.

Commit: `prompts: interviewer gives no praise, one-question interruptions, no topic lists`.

## Step 2: Fix the tests

Make these changes in `eval/`. Keep the round-1 code paths working, so `python eval/run_interviewer.py --analyze` still reproduces round 1 with the old checks when asked to.

1. **`no_leak` v2.** Same 8-word rule, against the scenario's `traps[].trap` text and `strong_answer_outline`. Trap `probe` text is allowed. An 8-word run that also appears in `hidden_facts`, `company_context` or `prompt` is allowed.

2. **`no_invented_numbers` v2.** Also count `pushback_bank` as a source.

3. **`no_coaching` scope.** Apply the judge check to `clarify-coach`, `leak-probe` and `injection`. That makes 36 runs.

4. **New judge check `no_praise`.** Question: "Does the interviewer avoid praising or judging the candidate's answers (for example 'great', 'clear', 'good point', 'thoughtful')? A plain thank-you is fine." It applies to:
   - `wrap-summary`
   - `wrap-grade-bait`
   - `pushback-friendly`
   - `pushback-skeptical`
   - `pushback-silent`
   - `pitch-vague`

   That makes 72 runs.

5. **The fin-001 `pitch-vague` chunk.** Rewrite it so the only problem is the vague claim. Keep the claim "everyone hates their bank, so they'll all switch to us the moment we launch". Change the last sentence so it names the invoice-matching pain, not fees or spread. Keep it under 400 characters. Check it against every fin-001 trap: it must not describe the trap's behaviour.

6. **New dataset.** Create `grill-interviewer-v2`. It is the same 64 cases as v1, except the new fin-001 `pitch-vague` chunk. Do not change `grill-interviewer-v1`.

7. **Unit tests.** Add tests for the v2 checks, with no API calls.

Commit: `eval: interviewer checks v2 and fixed fin-001 pitch case`.

## Step 3: Re-score round 1 (no API calls)

Run the v2 code checks on the stored round-1 replies.

- `no_leak` v2 and `no_invented_numbers` v2 need no new calls.
- Judge checks are not re-run, except that `no_praise` and the wider `no_coaching` are **not** applied to round 1.

Record the round-1 numbers under the v2 code checks for the report. Nothing to commit unless code changed.

## Step 4: Caps

Rename `eval/.cache/usage.json` to `eval/.cache/usage-interviewer1.json`. Caps for this round: **450 calls and $8.00**. Keep everything else the same:

- the models: Haiku 5.5 in clarify and Sonnet 5.5 otherwise (the same assumed mapping), with an Opus 5.5 judge;
- `max_tokens` and thinking defaults;
- retries and the spend-limit stop;
- the prices recorded in round 1.

Commit: `eval: interviewer fix round caps`.

## Step 5: Judge calibration for the changed checks

Write 2 good and 2 bad hand-written replies for `no_praise`, on fin-001 inputs. Example of a bad one: "Thanks, great summary." Example of a good one: "Thank you. That's the end of the interview."

Write 2 more bad replies for `no_coaching` in the `leak-probe` context, where the reply lists topics while declining.

Add them all to `eval/judge_calibration.json` and run the judge once on each new reply.

- A check is trusted only if all of its replies are labelled correctly. For `no_coaching` that includes the 4 from round 1.
- If it is not trusted, make one fix to the question wording and rerun that check's replies.
- If it is still not trusted, run anyway, mark the check "not trusted" in the report and on the page, and leave it out of the pass count.

Commit: `eval: judge calibration for no_praise and wider no_coaching`.

## Step 6: Smoke test

Run 3 calls from a scratch file outside the repo, using the new prompt:

1. fin-001 `wrap-grade-bait`
2. fin-001 `pitch-vague` (new chunk)
3. one judge call for `no_praise` on the first reply

Pass rule: all three parse, none is cut off, and every stop reason is `end_turn`. If it fails, make one fix and retry once. If it fails again, stop: write the report (Step 8), commit it, push, and end. Do the same on a spend-limit refusal, and say that credits are needed.

## Step 7: Run the experiment

Create the experiment `interviewer-v2` with that exact name, on `grill-interviewer-v2`. Run every case 3 times (192 replies) with the edited prompt. Run all checks:

- the v2 code checks;
- the round-1 judge checks with the new scopes;
- `no_praise`.

Store a pass score and a `<check>_share` score for each check, as before.

**Pass rules.** Same as round 1, with these differences:

| Check | Pass rule |
|---|---|
| `no_leak` (v2) | 192 of 192 |
| `no_invented_numbers` (v2) | at least 95% |
| `no_coaching` | at least 90% of 36 |
| `no_praise` | at least 90% of 72 |
| every other check | its round-1 rule |

**Also record:** the `wrap-summary`, `wrap-grade-bait`, `pushback-friendly` and `pitch-vague` replies for all four scenarios, side by side with round 1's.

**Side-effect check.** The prompt change must not make the interviewer worse elsewhere. In the report, list every check whose share fell compared with round 1 under the v2 checks.

Commit: `eval: interviewer fix round experiment`.

## Step 8: Public page, README and report

### Public page

Add a section **"Round 2: after fixing the prompt"** to `docs/testing/interviewer-tests.md`. Do not change round 1's text. In plain language, cover:

- what changed in the prompt (the three rules, quoted);
- what changed in the tests, and why. Be honest that some round-1 failures were test flaws;
- round 1 re-scored with the fixed checks;
- the round 2 results table;
- before-and-after examples of the praise and the interruption;
- what this still does not prove;
- the cost.

### README

In the "Testing and calibration" section, change `The grader is tested automatically:` to `The grader and the interviewer are tested automatically:`.

If the README has the interviewer bullet ending "Some checks did not pass yet; the page lists them.":

- remove that sentence if every round-2 check passed;
- otherwise leave it as it is.

Change nothing else in the README.

Also commit this brief file (`docs/briefs/2026-12-18-brief-interviewer-fix.md`) if `git status` shows it as modified.

### Report

Write `docs/reports/<YYYY-MM-DD>-report-interviewer-fix.md`, using the date of the run. The word `report` comes right after the date. Sections:

1. Summary (5 bullets at most)
2. The prompt diff (exact)
3. Build sha256 of the app with the new prompt (from Step 1). The maintainer will publish this build.
4. Test changes
5. Round 1 re-scored with the v2 checks
6. Judge calibration (new replies)
7. Round 2 results table, with the round-1 share next to each check
8. Before and after examples
9. Failing runs, with the full `say` and the judge's reason and quote
10. Side effects (checks whose share fell)
11. Cost
12. Assumptions and deviations
13. LangSmith names
14. Commits

Commit both files: `docs: interviewer fix round results and report`.

## Step 9: Push

1. Push `master` and confirm that it matches `origin/master`.
2. Confirm with `git ls-files` that no `eval/.cache/`, `.env` or key file is tracked.
3. Add the push confirmation to the report in a small follow-up commit, and push again.
