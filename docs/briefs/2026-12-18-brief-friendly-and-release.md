# Brief: a warmer Friendly persona, a retest, and skill release v0.3.0

## Kickoff, for Claude Code

You are Claude Code, working in the `the-grill-pm` repo on branch `master` (not `main`). When you are told "read this file", carry it out from Step 1 to Step 8 in one run.

- Commit after every step that changes files, then go straight on to the next step.
- Do not stop to ask for approval. Everything is decided here.
- The only stops allowed are the smoke test (Step 4), the judge calibration rule (Step 3) and the spending caps.

**If this is a resumed run:** read `git log --oneline -15`, `gh release list` and `eval/.cache/usage.json`, find the last finished step, and continue from the next one. Never run an experiment again if it already exists in LangSmith; use `--analyze`. Never create a second release.

### Hard rules

- **Artifact.** Never publish, edit or open the Claude artifact. The maintainer publishes the app.
- **Release.** **This brief allows exactly one release: `v0.3.0`, in Step 7.** No other release or tag. Never change GitHub settings.
- **Files you may change.**
  - `prompts/interviewer.md`, only as written in Step 1
  - files under `eval/`
  - `docs/testing/interviewer-tests.md`
  - the new report
  - this brief file, if `git status` shows it as modified or untracked

  Do not touch `prompts/grader.md`, `rubric/`, `scenarios/`, `artifact/` or `skill/`.
- **Earlier work.** Do not change or delete any earlier dataset or experiment.
- **Keys.** API keys come only from the Windows user environment variables `ANTHROPIC_API_KEY` and `LANGSMITH_API_KEY`. Never print, log, write or commit a key.
- **Privacy.** Everything committed or released is public. No names, emails, account details or screenshots. Strip the git author name and email from experiment metadata, as before (`eval/calls.py`).
- **Cache.** Do not commit `eval/.cache/`.

## Background

The interviewer fix round (`docs/reports/2026-12-18-report-interviewer-fix.md`) removed praise and made the pitch interruption a single question. That build is now live.

**Side effect.** Without its praise opener, the Friendly persona's first pushback question reads almost like the Skeptical one. This round makes Friendly warm in **manner**, still with no praise or judgement. Then it retests everything.

**Release.** The released skill (`v0.2.0`) still carries the old interviewer prompt. This round ends with release `v0.3.0`.

## Step 1: Change the Friendly persona

In `prompts/interviewer.md`, section 4, replace the whole Friendly bullet with:

```
- **Friendly:** warm in manner, not in judgement. Open a reply with a short neutral acknowledgement ("Okay.", "Got it.", "Thanks.") and ask in a gentle way ("I'm curious how...", "Help me understand..."). Never praise or rate the answer. 1-2 pushback questions. Gestures mostly `nod` and `approve`.
```

Change nothing else. Build the app to a temp folder outside the repo with `python artifact/build.py . artifact/template.html <temp>/index.html`, and record its sha256.

Commit: `prompts: Friendly persona warm in manner, not in judgement`.

## Step 2: New judge check `friendly_warm`

**Question.** "Is the reply warm and gentle in manner (a neutral acknowledgement or soft wording), while containing no praise or judgement of the candidate's answer?"

**Applies to:** `pushback-friendly` only. That makes 12 runs.

**Recorded, with no pass rule.** For each scenario, run 1 of `pushback-friendly` and `pushback-skeptical` side by side, and the judge's yes/no answer to this question on the Skeptical reply. This shows whether the two personas now differ.

Add unit tests with no API calls.

Commit: `eval: friendly_warm check`.

## Step 3: Calibrate `friendly_warm`

Write 2 good and 2 bad replies on fin-001 `pushback-friendly` inputs. Examples:

- **Good:** "Got it. I'm curious how a developer would see it: wallets are cheaper and faster, so why move to us?"
- **Bad, praise:** "Great walk-through! Why would a developer choose us over a wallet?"
- **Bad, cold:** "Wallets are cheaper. Why would anyone switch?"

Add them to `eval/judge_calibration.json`, marked round 3, and run the judge once on each.

- The check is trusted if all 4 are labelled correctly.
- If not, make one wording fix and rerun the 4.
- If it is still not trusted, run anyway, mark it "not trusted" and leave it out of the pass count.

Commit: `eval: friendly_warm calibration`.

## Step 4: Caps and smoke test

**Caps.** Rename `eval/.cache/usage.json` to `eval/.cache/usage-interviewer2.json`. Caps for this round: **500 calls and $6.00**. Everything else is as in the fix round: models, settings, retries, spend-limit stop and prices.

**Smoke test.** Run from a scratch file outside the repo:

- fin-001 `pushback-friendly` with the new prompt;
- one `friendly_warm` judge call on that reply.

Pass rule: both parse, neither is cut off, and both stop reasons are `end_turn`. If it fails, make one fix and retry once. If it fails again, stop: write the report (Step 8), commit, push, and end without a release.

Commit: `eval: friendly round caps`.

## Step 5: Run the experiment

Create the experiment `interviewer-v3` with that exact name, on the existing dataset `grill-interviewer-v2`. Run all 64 cases 3 times, with every v2 check plus `friendly_warm`.

**Pass rules.** Every check keeps its fix-round rule. `friendly_warm` needs at least 11 of 12.

**Decision rule, decided now:**

- **(a) Keep.** If every check that passed in `interviewer-v2` still passes, and `no_coaching` is not lower than 22 of 36, keep the Friendly change.
- **(b) Revert.** Otherwise, revert the Step 1 commit with `git revert` (commit message `prompts: revert Friendly change (retest failed)`). Record which checks caused it.

`friendly_warm`'s own result does not trigger a revert. A Friendly that is not warm enough is no worse than before.

Commit: `eval: interviewer-v3 experiment`.

## Step 6: Public page

Add a short section **"Round 3: a warmer Friendly persona"** to `docs/testing/interviewer-tests.md`, in plain language. Cover:

- the prompt change, quoted;
- the results table, with round 2's share next to each check;
- Friendly and Skeptical side by side for one scenario;
- whether the change was kept or reverted, and why;
- the cost.

Commit: `docs: interviewer round 3 results`.

## Step 7: Skill release v0.3.0

1. Run `python scripts/validate.py`. It must print OK.
2. Build the skill zip with `scripts/build_skill.py`, into a temp folder outside the repo.
3. Check that the zip's `prompts/interviewer.md` is byte-identical to the repo's file at `HEAD`, after Step 5's decision.
4. Create the release:

   ```
   gh release create v0.3.0 <temp>/the-grill-pm-skill.zip --target master --title "v0.3.0: tested interviewer and grader"
   ```

   Write notes in plain language, built from `git log v0.2.0..HEAD`. Cover:

   - the interviewer changes: no praise, one-question pitch interruptions, no topic lists, and the Friendly change if it was kept;
   - links to `docs/testing/grader-tests.md` and `docs/testing/interviewer-tests.md`, as full GitHub URLs on `master`;
   - "The web app is updated separately by the maintainer."

   Do not mention costs, names or emails.

5. Run `gh release view v0.3.0`, and confirm that it is the latest release and that the asset is attached.

## Step 8: Report and push

Push `master` and confirm that it matches `origin/master`. Confirm with `git ls-files` that no `eval/.cache/`, `.env` or key file is tracked.

Write `docs/reports/<YYYY-MM-DD>-report-friendly-and-release.md`, using the date of the run. The word `report` comes right after the date. Sections:

1. Summary (5 bullets at most)
2. Prompt diff
3. Build sha256 of the app after Step 5's decision. If the change was reverted, build again and give the sha of the reverted state. The maintainer publishes this build.
4. Calibration
5. Results table: round 3 next to round 2, with pass or fail
6. Keep or revert decision, with reasons
7. Friendly and Skeptical side by side (all 4 scenarios, run 1)
8. Failing runs, with the full `say` and the judge's reason and quote
9. Release: tag, URL, asset name and size, the interviewer prompt check, and the notes text
10. Cost
11. Assumptions and deviations
12. Commits, with a push confirmation

Commit it as `docs: friendly round and release report`, and push.
