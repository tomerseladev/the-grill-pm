# Brief: test what a public visitor gets in The Grill (PM Edition)

## Kickoff — for Claude Code

You are Claude Code. Read this whole file, then run it start to finish in one go, in this fresh session.

- Do every step in order. When a step changes files in the repo, commit them; steps that only write to the evidence folder outside the repo have no commit. Then go straight on to the next step. Do not stop to ask for approval, confirmation or review.
- Every decision is already made in this file. When a step says "record and move on", do exactly that. Do not wait for the developer.
- Never type a password, a one-time code, or any sign-in detail. Never create an account. If a page asks you to sign in, record that and move on.
- If you are resuming after an interruption, check `git log --oneline -10` in the repo and the files in the evidence folder, find the last step you finished, and continue from the next one.
- Your final deliverable is a report file named `2026-11-25-report-public-access-test.md` in `docs/reports/` (see Step 6). Use exactly that name: date, then the word `report`, then the slug.

- This brief file is a private working note. Never copy it into the repo or commit it.
- Nothing that identifies a person goes into the repo: no screenshots, account names, avatars or email addresses.
- Do not publish anything this brief does not ask for: no releases, tags or GitHub settings changes.

## Background

The Grill (PM Edition) is a product sense mock-interview tool. It runs as a Claude artifact at:

`https://claude.ai/artifact/B9iFzSdxxHZqoypJW85VV3`

The page uses five platform features. Each one can be missing for a given visitor:

| Feature | What it does in the app |
|---|---|
| `sample` | The AI interviewer and the grader. Without it, the Start button stays off and a notice says to sign in. |
| `tts` | The Claude voice. Without it, the app uses the browser's built-in voice. |
| `dictation` | The mic. Without it, the visitor types. |
| `db` + `user` | Saves past sessions to the visitor's account. Without it, sessions save in that browser only. |

The platform docs already say that visitors outside the owner's organization get no `tts` and no `dictation`. **What we don't know** is whether they get `sample` (the interviewer and grader) and `db` (saved history). That's what this brief finds out.

The page reports what it got in two places, inside the artifact's iframe:

1. The status pill (element `#status`), for example: `Ready · voice: browser · mic: off · saves: this browser`, or `Claude not connected`.
2. A machine-readable copy on the iframe's `<body>`: `document.body.dataset.caps`, a JSON string like `{"sample":true,"tts":false,"dictation":false,"db":true,"user":true,"browserVoice":true}`. It appears up to about 10 seconds after load.

Before starting, the developer has done two things that only he can do:

- shared the artifact so that anyone with the link can open it;
- signed in to a second Claude account (not his own and not in his organization) in a Playwright profile folder at `~/.grill-test/outside-profile`.

## Step 1 — Set up

1. Find the local clone of `tomerseladev/the-grill-pm` under the home folder (look for a git repo whose `origin` points at that repo). If none exists, clone it to `~/repos/the-grill-pm`.
2. Check out `master` (this repo's only branch; there is no `main`) and pull.
3. Create `docs/testing/2026-11-25-public-access/` in the repo for the written findings only. Create a separate evidence folder **outside the repo** at `C:\AI Projects\The Grill (PM Edition)\test-evidence\2026-11-25-public-access\` with a `screens/` subfolder. Screenshots, raw JSON results and the test script go in the evidence folder and are never committed: they can show account names, avatars or email addresses.
4. Make sure Python Playwright is installed with a Chromium browser (`pip install playwright` and `python -m playwright install chromium` if needed).
5. Write the test script to the evidence folder as `run_test.py`. It must:
   - open the artifact URL;
   - wait for the page, then search every frame for `#status` (the artifact runs inside an iframe; check all frames, nested ones too);
   - wait up to 15 seconds for `body[data-caps]` in that frame, then read the status text, the caps JSON, whether `#startBtn` is enabled, and whether `#noAI` is visible;
   - take a full-window screenshot;
   - print the results as JSON.
6. No commit for this step: the findings folder gets its file in Step 5.

## Step 2 — Test A: signed-out visitor

1. Run the script in a brand-new, empty browser profile (a fresh Playwright context, no sign-in).
2. Record:
   - the final URL (did it stay on the artifact or redirect to a sign-in page?);
   - whether the artifact rendered at all;
   - the status text, the caps JSON, the Start button state and the notice.
3. Save the screenshot as `screens/a-signed-out.png` and the results as `results-a.json`, both in the evidence folder.
4. If the artifact did not render, record that as the result for Test A and move on.
5. Nothing from this step is committed. Move on.

## Step 3 — Test B: signed-in visitor from outside the organization

1. Launch Playwright with the persistent profile at `~/.grill-test/outside-profile`, in headed mode.
2. Open `https://claude.ai`. If the page shows a sign-in screen, record "Test B not run: no outside account signed in in the profile", save `results-b.json` with that note in the evidence folder and go to Step 5.
3. Otherwise open the artifact URL and record the same fields as Test A. Save `screens/b-loaded.png`.
4. If the platform shows a consent prompt for the page's features, take a screenshot (`screens/b-consent.png`), record its exact wording, and allow it. Allowing a feature prompt for this test page is approved as part of this brief.
5. Save `results-b.json` in the evidence folder.

## Step 4 — Test B continued: run a real drill

Only if Test B loaded the artifact and the Start button is enabled. Otherwise record why it was skipped and go to Step 5.

1. In the iframe: click Mode → `Drill · 5 min`, pick the skill `Success metrics` in the dropdown, set Interviewer voice to `Text only`, and click `Start drill · 5 min`.
2. Wait for the interviewer's opening question (an "Interviewer" bubble that asks about a metric). Allow up to 60 seconds.
3. Type this answer in `#input` and press Enter: `My main metric is weekly active reporters, and I would watch the false report rate so the security team is not flooded.`
4. Wait up to 60 seconds for an interviewer reply. Record its text.
5. Click `#nextBtn` (Finish drill). Wait up to 3 minutes for the report.
6. Record the score in `#rOverall` and the text in `#rMeta`. Screenshot `screens/b-report.png`.
7. Click `#againBtn`, reload the page, wait for it to load, and record whether the drill shows in "Your progress" (`#hist`). This shows whether history is saved to the account.
8. Record every error shown on the page and every console error from the artifact frame.
9. Save `results-b-drill.json` in the evidence folder.

## Step 5 — Write up the findings

Create `docs/testing/2026-11-25-public-access/README.md` with:

- a table, one row per viewer (signed-out, outside signed-in), one column per feature (`sample`, `tts`, `dictation`, `db`, `user`, browser voice): yes / no / not tested;
- what that viewer can actually do: start a session? hear a voice? talk? see their history?
- no screenshots, names, avatars or email addresses. Refer to the second account only as "an outside signed-in account".

Use plain words. Commit: `docs: public access findings`. Push `master`.

## Step 6 — Report

Write `docs/reports/2026-11-25-report-public-access-test.md` (create the `docs/reports/` folder if it does not exist; never put reports in the repo root). Commit and push it. It is meant to be pasted back into a chat for review, so use this structure:

1. **Summary** — three to five lines: what a public visitor gets, in plain words.
2. **Results table** — the same table as the README.
3. **Test A details** — the URL, what rendered, the status text, the caps JSON.
4. **Test B details** — the same (no names, avatars or emails), plus the consent prompt wording, the interviewer's reply, the drill score, and whether history survived a reload.
5. **Errors** — every page and console error, verbatim.
6. **Skipped steps** — what was skipped and why.
7. **Commits** — hashes and messages.
