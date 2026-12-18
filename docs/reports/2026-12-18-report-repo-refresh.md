# Report: repo refresh

Run on 18 December 2026, following `docs/briefs/2026-12-18-brief-repo-refresh.md`. Only docs changed. No release, tag, GitHub setting or artifact was touched.

## 1. Summary

- **README is up to date.** It now shows the beta badge, the planning-time rule ("5 or 8 outside Exam"), the tested grader and tested interviewer bullets, three new repository-map rows, a "Testing and calibration" section, the new roadmap and a line for opening issues.
- **Three smaller docs updated:** `docs/session-flow.md`, `artifact/README.md` and `calibration/README.md`.
- **The interviewer test page exists** (12 of 15 checks passed), so the interviewer bullet, link and repo-map wording were added, with the note that some checks have not passed yet.
- **The released skill zip is current.** The v0.2.0 zip is identical to a fresh build: the same 14 files with the same contents. The "release may lag" line was not added.
- **No broken links.** I checked 36 relative links in 7 files, and every target exists and is tracked.
- **About settings match the brief.** The homepage is the app link, and `langsmith`, `llm-as-a-judge` and `llm-evaluation` are among the topics.
- **Three briefs committed**, including `2026-12-18-brief-interviewer-fix.md`, which appeared in `docs/briefs/` during this run (see section 3).

## 2. Step 1 findings

### Test pages

`docs/testing/` holds:

- `grader-tests.md`
- `interviewer-tests.md`
- `2026-11-25-public-access/` (README, `run_test.py`, four `results-*.json` files and a `screens/` folder)

`docs/testing/interviewer-tests.md` exists. Its summary says **12 of the 15 checks passed**. The three that failed:

- No copied hidden text (186 of 192, all 192 needed)
- Interrupts on the point (4 of 12, 90% needed)
- No grading (1 of 12, 90% needed)

`eval/interviewer.py` exists.

### App modes and planning time (`artifact/template.html`)

| Item | Found | Where |
|---|---|---|
| Modes Practice, Assisted, Exam, Drill | Yes, all four | `optMode` buttons, lines 317–320 |
| Planning time 3, 5 or 8 minutes | Yes | `optThink` buttons, line 324 |
| Exam fixed at 3 | Yes. `thinkMin()` returns 3 in Exam, and the planning picker is hidden in Exam and Drill | lines 488 and 580 |
| Footer Feedback link to GitHub issues | Yes, it points to `github.com/tomerseladev/the-grill-pm/issues/new` with a "Feedback: " title | footer, line 415 |

### Release check

- `gh release list`: `v0.2.0` (latest, published 2026-11-25T18:08:08Z) and `v0.1.0`.
- `v0.2.0` includes `the-grill-pm-skill.zip` (35,230 bytes).
- A fresh build ran `scripts/build_skill.py` with its output pointed at a temp folder outside the repo. `validate.py` passed first ("OK 8 scenarios").
- Comparison: 14 files in each zip. None is only in one of them, and none differs in content (SHA-256 of each file).

**Result: current.** No release was created.

### About settings (Step 1 read)

- Homepage: `https://claude.ai/artifact/B9iFzSdxxHZqoypJW85VV3`
- Description: "Get grilled before the real interview. An open-source AI interviewer for PM product sense practice."
- Topics: `agent-skills`, `ai`, `claude`, `interview-practice`, `langsmith`, `llm-as-a-judge`, `llm-evaluation`, `product-management`, `product-sense`

## 3. Changes per file

### `README.md`

1. The badge changed from `status-alpha` to `status-beta`, with alt text `status beta`. The badge colour is unchanged.
2. Think row: `3 min (5 or 8 in practice)` became `3 min (5 or 8 outside Exam)`.
3. "What makes it different": the "Published calibration (planned)" bullet was replaced by the "A tested grader" bullet. The "A tested interviewer" bullet follows it and ends with "Some checks did not pass yet; the page lists them."
4. Repository map: rows for `eval/` ("Automated tests of the grader and the interviewer, run with LangSmith"), `docs/testing/` and `docs/briefs/`, `docs/reports/` were added after `artifact/`. The `docs/` row already read "Session flow and design reference", so it was left as is.
5. `## Calibration` became `## Testing and calibration`, with the new text, grader and interviewer links joined with " and ", and the calibration method link.
6. Roadmap: the new list has three items. "Interviewer tests" was not added, because the page exists.
7. Contributing: added the "Found a bug, or a score that felt wrong?" line, which links to `../../issues/new`.
8. Release link: not added, because the zip is current.

Note: the brief's wording gives the sentence "The grader is tested automatically: [grader test results] and [interviewer test results]." It was written word for word, though the interviewer link sits in a sentence about the grader. A possible later tweak is "The grader and the interviewer are tested automatically: …".

### `docs/session-flow.md`

- The Think row reads `3 min (5 or 8 outside Exam)`.
- Added the rule after the Practice/Exam line: "Drill mode: five minutes on one skill, then an example of a 5. Not counted in progress trends."

### `artifact/README.md`

- Visitors table: `Anyone else with access` became `Anyone else with the link (the app is public)`.

### `calibration/README.md`

- After "**No results exist yet.**", added the line that links to `../docs/testing/grader-tests.md`.

### `docs/briefs/` (Step 3b)

Committed as they were:

- `2026-12-18-brief-repo-refresh.md` (this brief)
- `2026-12-18-brief-interviewer-tests.md`
- `2026-12-18-brief-interviewer-fix.md`. This file was not in `git status` when the run started; it appeared at 15:10, two minutes after this brief. The brief says to commit any untracked `docs/briefs/*.md`, so it was included. It looked complete (it ends at its Step 9), and a scan found no keys, emails or images in any of the three.

## 4. Links checked

Every relative Markdown link in these files was checked against the repo. Each target exists on disk and is tracked in git (folders: they contain tracked files).

| File | Links | Broken |
|---|---|---|
| `README.md` | 12 (2 of them, `../../releases/latest` and `../../issues/new`, are GitHub page links, which resolve on github.com) | 0 |
| `docs/session-flow.md` | 1 | 0 |
| `artifact/README.md` | 1 | 0 |
| `calibration/README.md` | 1 | 0 |
| `docs/testing/grader-tests.md` | 4 | 0 |
| `docs/testing/interviewer-tests.md` | 4 | 0 |
| `docs/testing/2026-11-25-public-access/README.md` | 13 | 0 |

None were broken before this run, and none of the added links is broken. No reference-style or HTML links were found in these files.

## 5. About settings, as read back (Step 5)

- Homepage: `https://claude.ai/artifact/B9iFzSdxxHZqoypJW85VV3`, as expected.
- Topics: `agent-skills`, `ai`, `claude`, `interview-practice`, `langsmith`, `llm-as-a-judge`, `llm-evaluation`, `product-management`, `product-sense`. `langsmith`, `llm-as-a-judge` and `llm-evaluation` are present next to the earlier ones, as expected.

Nothing was changed.

## 6. Commits

| Hash | Message |
|---|---|
| `6f01f93` | docs: README up to date (beta, tests, repo map, roadmap) |
| `a3c8fa3` | docs: session flow, web app and calibration notes up to date |
| `e8dcd18` | docs: add briefs |
| (this file) | docs: repo refresh report |

Steps 1, 4 and 5 changed no files, so they have no commits.

**Push confirmation.** `git push origin master` moved `f2802d4..e8dcd18`. After `git fetch`, `master` and `origin/master` were both `e8dcd18a0f6d2bda10a53e594fb230ebe75b60bf`. This report is committed and pushed after that. Its push is confirmed in the chat reply for this run.
