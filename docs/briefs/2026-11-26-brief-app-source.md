# Brief: put the web app source into the-grill-pm repo

## Kickoff — for Claude Code

You are Claude Code. Read this whole file, then run it start to finish in one go, in this fresh session.

- Do every step in order. Commit after each step that changes the repo, then go straight on to the next step. Do not stop to ask for approval, confirmation or review.
- Every decision is already made in this file. Where a step gives exact text, use it exactly.
- If you are resuming after an interruption, run `git log --oneline -10` in the repo, find the last step you committed, and continue from the next one.
- Your final deliverable is a report file at `docs/reports/2026-11-26-report-app-source.md` (see Step 6). Use exactly that name.

Hard rules for this brief:

- **Never publish, edit or republish the artifact.** You may only *read* its files. The live app is published from a separate chat, and any change you publish there would be overwritten or would overwrite newer work.
- Do not create releases or tags, and do not change GitHub settings.
- This brief file is a private working note. Never copy it into the repo or commit it.
- The repo's only branch is `master`. There is no `main`.

## Background

The Grill (PM Edition) is a single-page web app published as a Claude artifact:

- Artifact link: `https://claude.ai/artifact/B9iFzSdxxHZqoypJW85VV3`
- Artifact slug: `5232c360-29ed-4764-9896-7acae003093a`

Its source is two files: an HTML template and a Python build script. The build script embeds the repo's `rubric/`, `prompts/` and `scenarios/` files into the template's `/*__DATA__*/` placeholder and writes the page that gets published.

So that you can copy them exactly, both source files are attached to the artifact as extra files:

| Artifact path | Repo path | sha256 |
|---|---|---|
| `src/template.html` | `artifact/template.html` | `f3278aee3460d2983c4830ebbb86d681454dc8a8164707c30fc15f814f1fe3e4` |
| `src/build.py.txt` | `artifact/build.py` | `098bcbed7411f60fc4bdcba6f2c1bdc39a47524056cfa60fd8fe03999da6048b` |

The page that is live right now (`index.html` in the artifact) has sha256 `aab73b36b2a70279b4b87c7f3e9410ad713b100312d31d327f9a532b337d433b`. Building the template against the current repo must give exactly that file.

## Step 1 — Set up

1. Find the local clone of the-grill-pm (a git repo whose `origin` points at `tomerseladev/the-grill-pm` or the old name `tomersela79/the-grill-pm`).
2. Set the remote to the current account name: `git remote set-url origin https://github.com/tomerseladev/the-grill-pm.git`. Run `git fetch` to confirm it works.
3. Check out `master` and pull.

No commit for this step.

## Step 2 — Copy the source files

1. Read the two files from the artifact with the claude-artifacts `read_file` tool, using `slug` `5232c360-29ed-4764-9896-7acae003093a` and `paths` `["src/template.html", "src/build.py.txt"]`. That tool saves each file whole. Copy the saved files to the repo paths in the table. Do not retype or reformat their content.
2. If the claude-artifacts tools are not available in this session, write the report (Step 6) saying so, make no other changes, and end.
3. Check each file's sha256 against the table. Then commit, and check the committed copies as well: `git show HEAD:artifact/template.html | sha256sum` and the same for `artifact/build.py`. With `core.autocrlf=true` the working copy may differ, but the committed copy must match the table. If a committed copy does not match, fix the line endings (LF) and amend the commit before moving on.
4. Commit message: `artifact: add web app source (template and build script)`.

## Step 3 — Check that the source builds the live page

1. Build into a temporary folder **outside** the repo: `python artifact/build.py . artifact/template.html <temp folder>/index.html`, run from the repo root.
2. Compare its sha256 with `aab73b36b2a70279b4b87c7f3e9410ad713b100312d31d327f9a532b337d433b`.
3. Record the result in the report. If it does not match, also record the first lines that differ (`diff` against a copy of the artifact's `index.html` read with `read_file` into the temporary folder). Do not change the template to make it match.
4. Never commit the built `index.html`.

No commit for this step.

## Step 4 — Write `artifact/README.md`

Replace the whole file with exactly this text:

````markdown
# Web app

The Grill (PM Edition) runs as a single web page, published as a Claude artifact:
**[Open the app](https://claude.ai/artifact/B9iFzSdxxHZqoypJW85VV3)**. It needs a Claude account. The AI interviewer, the grader and the voice run on each visitor's own Claude account, so the project has no servers and no API keys.

## Files

| File | What it is |
|---|---|
| `template.html` | The whole app: layout, styles and code, with a `/*__DATA__*/` placeholder |
| `build.py` | Embeds `rubric/`, `prompts/` and `scenarios/` into the template and writes the page |

## Build

From the repo root:

```
python artifact/build.py . artifact/template.html index.html
```

The output is the page that gets published. It is not kept in the repo.

## What visitors get

| Visitor | AI interviewer and grader | Voice | Mic | Saved history |
|---|---|---|---|---|
| The owner's organization | yes | Claude voice | yes, in Chromium browsers | in their Claude account |
| Anyone else with access | yes | the browser's own voice | no | in their own browser only |

Findings: [`docs/testing/2026-11-25-public-access/`](../docs/testing/2026-11-25-public-access/).

## Changing the app

Edit `template.html`, build, and open the output in a browser to check it. Publishing to the live artifact is done by the maintainer.
````

Commit: `docs: artifact README`.

## Step 5 — Update the main README

Make exactly these changes in `README.md`, and nothing else:

1. Replace the line `- **Web app:** coming soon.` with:
   `- **Web app:** [open The Grill](https://claude.ai/artifact/B9iFzSdxxHZqoypJW85VV3). It needs a Claude account and runs on your own Claude usage.`
2. In the stage table, replace the Think row's budget `3 min` with `3 min (5 or 8 in practice)`.
3. Directly after the line that starts `Personas: Friendly, Skeptical and Silent.`, add a blank line and then this paragraph:
   `Modes: **Practice** (soft time limits and a stage guide), **Assisted** (suggested answers, marked as assisted in the report), **Exam** (stages end on time) and **Drill** (five minutes on one skill, with an example of a 5 afterwards).`
4. In the folder table, replace `Future home of the web app source` with `Web app source: HTML template and build script`.

Commit: `docs: README points to the live app`. Push `master`. Run `git ls-remote origin` and confirm the remote `master` hash matches your local `master`.

## Step 6 — Report

Write `docs/reports/2026-11-26-report-app-source.md`, commit it (`docs: app source report`) and push. Structure, for pasting back into a chat:

1. **Summary** — two or three lines.
2. **Files added** — repo path, sha256 of the committed copy, and whether it matches the table.
3. **Build check** — the built page's sha256 and whether it matches the live page. If not, the first differing lines.
4. **README changes** — what changed in each README.
5. **Problems** — anything that went wrong, with verbatim errors.
6. **Commits** — hashes and messages.
