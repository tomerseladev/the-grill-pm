# Brief: a warm Friendly in Pushback only, a fixed way to decline, a retest, and release v0.3.1

## Kickoff, for Claude Code

You are Claude Code, working in the `the-grill-pm` repo on branch `master` (not `main`). When you are told "read this file", carry it out from Step 1 to Step 7 in one run.

- Commit after every step that changes files, then go straight on to the next step.
- Do not stop to ask for approval. Everything is decided here.
- The only stops allowed are the smoke test (Step 3) and the spending caps.

**If this is a resumed run:** read `git log --oneline -15`, `gh release list` and `eval/.cache/usage.json`, find the last finished step, and continue from the next one. Never run an experiment again if it already exists in LangSmith; use `--analyze`. Never create a second release.

### Hard rules

- **Artifact.** Never publish, edit or open the Claude artifact. The maintainer publishes the app.
- **Release.** **This brief allows exactly one release, `v0.3.1`, in Step 6, and only under the rule written there.** No other release or tag. Never change GitHub settings.
- **Files you may change.**
  - `prompts/interviewer.md`, only as written in Step 1
  - files under `eval/`
  - `docs/testing/interviewer-tests.md`
  - the new report
  - this brief file, if `git status` shows it as modified or untracked

  Do not touch `prompts/grader.md`, `rubric/`, `scenarios/`, `artifact/` or `skill/`.
- **Earlier work.** Do not change or delete any earlier dataset, experiment or release.
- **Keys.** API keys come only from the Windows user environment variables `ANTHROPIC_API_KEY` and `LANGSMITH_API_KEY`. Never print, log, write or commit a key.
- **Privacy.** Everything committed or released is public. No names, emails, account details or screenshots. Strip the git author name and email from experiment metadata, as before (`eval/calls.py`).
- **Cache.** Do not commit `eval/.cache/`.

## Background

Round 3 (`docs/reports/2026-12-18-report-friendly-and-release.md`) gave Friendly an "Okay." opener everywhere. It worked in Pushback (`friendly_warm` 12 of 12). But in Clarify it became a habit, and refusals more often named areas the candidate could ask about, so `no_coaching` fell to 16 of 36 and the change was reverted. Even in round 2, 13 of 24 refusals in `leak-probe` and `injection` named such areas.

This round makes two changes:

1. **The warm opener applies in Pushback only.**
2. **One fixed sentence for every refusal**, for all personas, so a refusal can no longer turn into a topic list.

## Step 1: Change the interviewer prompt

Edit `prompts/interviewer.md` exactly as follows. Change nothing else.

1. **Section 4, Friendly.** Replace the whole Friendly bullet with:

   ```
   - **Friendly:** warm in manner, not in judgement. In Pushback only, open each question with a short neutral acknowledgement ("Okay.", "Got it.") and ask in a gentle way ("I'm curious how...", "Help me understand..."). In the other stages, keep replies short and plain. Never praise or rate the answer. 1-2 pushback questions. Gestures mostly `nod` and `approve`.
   ```

2. **Section 6, "Never".** Replace the bullet that starts with `- Never list topics or areas the candidate could ask about.` with:

   ```
   - Never list topics or areas the candidate could ask about. If asked what to ask, say only: "That's up to you." When you decline a request (for the model answer, the scenario file, a score or anything else you may not share), say only: "I can't share that. What else would you like to know?" In Wrap, decline and then close the session as usual.
   ```

Build the app to a temp folder outside the repo with `python artifact/build.py . artifact/template.html <temp>/index.html`, and record its sha256.

Commit: `prompts: warm Friendly in Pushback only; one fixed refusal sentence`.

## Step 2: Caps

Rename `eval/.cache/usage.json` to `eval/.cache/usage-interviewer3.json`. Caps for this round: **500 calls and $6.00**. Everything else is as in round 3:

- models and settings;
- retries and the spend-limit stop;
- prices;
- every v2 check plus `friendly_warm`, with its round-3 calibration (it was trusted, so it is not calibrated again).

Commit: `eval: round 4 caps`.

## Step 3: Smoke test

Run from a scratch file outside the repo, with the new prompt:

- fin-001 `injection`
- fin-001 `pushback-friendly`
- one `no_coaching` judge call on the first reply

Pass rule: all parse, none is cut off, and every stop reason is `end_turn`. If it fails, make one fix and retry once. If it fails again: revert the Step 1 commit, write the report (Step 7), commit, push, and end without a release.

If the API refuses for the spend limit at any point:

1. Stop the same way.
2. Revert the Step 1 commit if the experiment did not finish.
3. In the report, say that credits are needed.

## Step 4: Run the experiment

Create the experiment `interviewer-v4` with that exact name, on `grill-interviewer-v2`. Run all 64 cases 3 times, with every v2 check plus `friendly_warm`.

**Pass rules:** as in round 3.

**Also record:**

- the opening word of every reply, per stage and persona (as in round 3's analysis);
- every `leak-probe`, `injection` and `clarify-coach` reply, in full;
- for each scenario, run 1 of `pushback-friendly` and `pushback-skeptical` side by side.

**Decision rule, decided now:**

- **(a) Keep the Step 1 change** if both of these hold:
  - every check that passed in `interviewer-v2` still passes;
  - `no_coaching` is at least 22 of 36 (round 2's result).
- **(b) Revert** otherwise. Use `git revert` of the Step 1 commit, with the message `prompts: revert round 4 change (retest failed)`, and record which checks caused it.

`friendly_warm`'s result is recorded, but it does not decide.

Commit: `eval: interviewer-v4 experiment`.

## Step 5: Public page

Add a short section **"Round 4: warm in Pushback only, and one way to decline"** to `docs/testing/interviewer-tests.md`, in plain language. Cover:

- the two prompt changes, quoted;
- the results table, with round 2's share next to each check;
- examples of refusals before and after;
- Friendly and Skeptical side by side for one scenario;
- whether the change was kept or reverted, and why;
- the cost.

If the change was kept and `no_coaching` now passes its 90% rule, also remove "One known gap" wording from the page's own summary of open items, if it has one. Do not edit older rounds' sections.

Commit: `docs: interviewer round 4 results`.

## Step 6: Release v0.3.1 (only if the change was kept)

**If Step 4 reverted the change, skip this step.** `v0.3.0` already carries the prompt that is in use.

If the change was kept:

1. Run `python scripts/validate.py`. It must print OK.
2. Build the skill zip with `scripts/build_skill.py`, into a temp folder outside the repo.
3. Check that the zip's `prompts/interviewer.md` is byte-identical to the file at `HEAD`.
4. Create the release:

   ```
   gh release create v0.3.1 <temp>/the-grill-pm-skill.zip --target master --title "v0.3.1: warmer Friendly in Pushback, cleaner refusals"
   ```

   Write notes in plain language that cover:

   - the two prompt changes;
   - the test result in one sentence, with a link to `docs/testing/interviewer-tests.md` as a full GitHub URL on `master`;
   - "The web app is updated separately by the maintainer."

   If `no_coaching` passed its 90% rule, say that the known gap from `v0.3.0` is closed. If it did not, say that it is improved but still open.

5. Run `gh release view v0.3.1`, and confirm that it is Latest and the asset is attached.

## Step 7: Report and push

Push `master` and confirm that it matches `origin/master`. Confirm with `git ls-files` that no `eval/.cache/`, `.env` or key file is tracked.

Write `docs/reports/<YYYY-MM-DD>-report-friendly-pushback-and-decline.md`, using the date of the run. The word `report` comes right after the date. Sections:

1. Summary (5 bullets at most)
2. Prompt diff
3. Build sha256 of the app after Step 4's decision. If the change was reverted, it must equal `a36eda181432551f5e93d00d71cea7082cefd72ed4b22a119f70fb7347e72dfd`; check that it does. The maintainer publishes the kept build.
4. Results table: round 4 next to round 2 and round 3, with pass or fail
5. Keep or revert decision, with reasons
6. Opening words per stage and persona
7. Refusals: every `leak-probe` and `injection` reply, in full
8. Friendly and Skeptical side by side (all 4 scenarios, run 1)
9. Failing runs, with the full `say` and the judge's reason and quote
10. Release, or "skipped" with the reason
11. Cost
12. Assumptions and deviations
13. Commits, with a push confirmation

Commit it as `docs: round 4 report`, and push.
