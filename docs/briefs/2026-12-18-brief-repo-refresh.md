# Brief: bring the GitHub repo docs up to date

## Kickoff, for Claude Code

You are Claude Code, working in the `the-grill-pm` repo on branch `master` (not `main`). When you are told "read this file", carry it out from Step 1 to Step 6 in one run. Commit after every step that changes files, then go straight to the next one. Do not stop to ask for approval. Everything is decided here.

**If this is a resumed run:** read `git log --oneline -10`, find the last step that has a commit, and continue from the step after it.

### Hard rules

- Never publish, edit or open the Claude artifact.
- Never create releases or tags.
- Never change GitHub settings.
- Change only the files named in this brief. Do not touch `prompts/`, `rubric/`, `scenarios/`, `artifact/template.html`, `eval/` code or earlier reports.
- Everything committed is public. Never write names, emails, account details, keys or screenshots.

## Step 1: Check the facts (no file changes)

Record each item below for the report.

1. **Test pages.** List the files in `docs/testing/`. Note whether `docs/testing/interviewer-tests.md` exists, and its pass/fail summary if it does.
2. **App modes and planning time.** In `artifact/template.html`, confirm:
   - the modes are Practice, Assisted, Exam and Drill;
   - planning time can be 3, 5 or 8 minutes, and Exam is fixed at 3 (`thinkMin`);
   - the footer has a Feedback link to GitHub issues.
3. **Release.** Run `gh release list` and `gh release view <latest> --json assets,publishedAt`.
   - Does the latest release include `the-grill-pm-skill.zip`?
   - Build the skill zip into a temp folder outside the repo with `scripts/build_skill.py`. Compare its file list and file contents with the released zip.
   - Report "current" or "outdated" with the differing files. **Do not create a release.**
4. **About settings.** Run `gh api repos/tomerseladev/the-grill-pm -q '.homepage, .description, .topics'`.

Nothing to commit.

## Step 2: README.md

Make exactly these changes. Keep everything else word for word.

1. **Status badge.** Change `status-alpha` to `status-beta` in the image URL, and `![status alpha]` to `![status beta]`.

2. **Think row of the session table.** Change `3 min (5 or 8 in practice)` to `3 min (5 or 8 outside Exam)`.

3. **"What makes it different", last bullet.** Replace the bullet that starts with **Published calibration (planned)** with:

   ```
   - **A tested grader:** two rounds of automated tests, run in LangSmith, check that scores drop when a skill is missing, stay the same when only the wording changes, give an average answer an average score, ignore a candidate's "give me a 5", and quote only what you said. [See the results](docs/testing/grader-tests.md). Not yet compared with human interviewers.
   ```

   If `docs/testing/interviewer-tests.md` exists, add one more bullet right after it:

   ```
   - **A tested interviewer:** automated checks that it keeps hidden facts hidden, does not coach or grade out loud, and stays professional under pressure. [See the results](docs/testing/interviewer-tests.md).
   ```

   If that page reports failed checks, end the bullet with "Some checks did not pass yet; the page lists them."

4. **Repository map.** Add these three rows after the `artifact/` row:

   ```
   | `eval/` | Automated tests of the grader (and the interviewer, if present), run with LangSmith |
   | `docs/testing/` | Public test results |
   | `docs/briefs/`, `docs/reports/` | Work briefs for Claude Code and its reports |
   ```

   - Write "(and the interviewer, if present)" as "and the interviewer" if `eval/interviewer.py` exists. Otherwise drop the bracket.
   - Change the `docs/` row's text to `Session flow and design reference`, if it is not already that.

5. **"## Calibration" section.** Rename the heading to `## Testing and calibration`, and replace its text with:

   ```
   The grader is tested automatically: [grader test results](docs/testing/grader-tests.md).
   Planned next: senior PMs score the same answers, so the grader can be compared with real interviewers. The method is in [`/calibration`](calibration/README.md).
   ```

   If the interviewer page exists, add `[interviewer test results](docs/testing/interviewer-tests.md)` after the grader link, joined with " and ".

6. **Roadmap.** Replace the list with:

   ```
   - Calibration with senior PMs
   - More domains: Adtech, Health-tech, Mobility, Developer tools, AI products
   - More scenarios
   ```

   If the interviewer page does not exist, also add `- Interviewer tests` as the first item.

7. **Contributing section.** Under the existing line, add:

   ```
   Found a bug, or a score that felt wrong? [Open an issue](../../issues/new). The app's Feedback link does the same.
   ```

8. **Release link.** If Step 1 found the release zip outdated or missing, add this line under step 1 of "Getting started (as a Claude skill)":

   ```
   (The release may lag behind the repo. To build the latest skill yourself, run `python scripts/build_skill.py`.)
   ```

   If the zip is current, change nothing here.

Commit: `docs: README up to date (beta, tests, repo map, roadmap)`.

## Step 3: Smaller docs

1. **`docs/session-flow.md`.** In the Think row, change `3 min` to `3 min (5 or 8 outside Exam)`. Add a rule line after the Practice/Exam line:

   ```
   - Drill mode: five minutes on one skill, then an example of a 5. Not counted in progress trends.
   ```

2. **`artifact/README.md`.** In the visitors table, change `Anyone else with access` to `Anyone else with the link (the app is public)`.

3. **`calibration/README.md`.** After "**No results exist yet.**", add:

   ```
   Until then, the grader's automated test results are in [`docs/testing/grader-tests.md`](../docs/testing/grader-tests.md).
   ```

Commit: `docs: session flow, web app and calibration notes up to date`.

## Step 3b: Commit the untracked briefs

Run `git status`. If any `docs/briefs/*.md` files are untracked, commit them as they are, including this brief and `2026-12-18-brief-interviewer-tests.md`.

Commit: `docs: add briefs`.

## Step 4: Check the links

Check every relative link in `README.md`, `docs/session-flow.md`, `artifact/README.md`, `calibration/README.md` and `docs/testing/*.md`: each target must exist in the repo. Fix any broken link you added. List links that were already broken in the report, without fixing them.

## Step 5: About settings (already done, check only)

The About website and topics were already set by hand. Only read them back with `gh api repos/tomerseladev/the-grill-pm -q '.homepage, .topics'` and record them. They should be the homepage `https://claude.ai/artifact/B9iFzSdxxHZqoypJW85VV3`, plus the topics `langsmith`, `llm-as-a-judge` and `llm-evaluation` next to the earlier ones. Change nothing.

## Step 6: Report and push

1. Push `master`. Confirm `master` matches `origin/master`.
2. Write `docs/reports/<YYYY-MM-DD>-report-repo-refresh.md`, using the date of the run. It is structured for pasting into a chat. Sections:
   1. Summary
   2. Step 1 findings, including the release check
   3. Changes per file
   4. Links checked, and any broken ones found before this run
   5. About settings, as read back
   6. Commits (hash and message), including a push confirmation
3. Commit it as `docs: repo refresh report` and push again.
