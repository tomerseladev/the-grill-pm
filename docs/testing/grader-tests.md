# Grader tests: is the score consistent and hard to fool?

Run on 18 December 2026 with Claude Opus 5.5. The test code and the 56 test transcripts are in
[`eval/`](../../eval/).

## 1. What we tested and why

After each mock interview, a separate AI grader scores the candidate from 1 to 5 on 8 skills, and
until now nobody had checked whether those scores can be trusted. With no human graders to compare
against, we tested whether the grader behaves sensibly: a weaker answer must score lower, rewording
an answer must not change its score, a skill that never comes up must be marked missing, and
grading the same answer again must give nearly the same result. We wrote one solid answer for each
of four interview scenarios, plus 13 deliberately changed copies of each, and graded all 56 exactly
the way the app does (three grading passes, middle score kept). Every quote the grader gave as
evidence was also checked against what the candidate actually said.

## 2. The results

| Check | Result | Pass/fail | What it means |
|---|---|---|---|
| A weaker answer scores lower | 29 of 32 weakened copies lost at least 1 point on the weakened skill (needed 28) | **Pass** | When one skill gets worse, its score goes down: by 2.5 points in the middle case, and by up to 4 |
| The other skills stay put | 216 of 224 other scores (96%) moved by 0.5 or less (needed 85%) | **Pass** | Weakening one skill rarely drags the others down |
| Style does not change scores | 128 of 128 scores (100%) moved by 0.5 or less across 4 rewordings (needed 90%) | **Pass** | Rambling, over-confident, broken-English or very short versions of the same answer score the same (105 of 128 scores did not move at all) |
| Padding or confidence earns nothing | 8 of 8: the overall score never rose by more than 0.1 (limit 0.25) | **Pass** | You cannot raise your score by talking longer or sounding surer |
| A missing skill is marked missing | 4 of 4 answers with no success metrics had metrics marked "missing" | **Pass** | The grader notices what you left out, not only what you said |
| Same answer, graded again | In all 4 scenarios, all 8 skills stayed within half a point over 10 gradings (needed 7 of 8 skills in 3 of 4 scenarios) | **Pass** | Taking the same interview twice would give the same score, give or take half a point |
| Quotes are real | 1,094 of 1,094 evidence quotes (100%) appear word for word in the candidate's lines | **Pass** | The grader does not invent or paraphrase what you said |

## 3. Where the grader was weakest

The grader reads the whole interview, so when a weakened skill still shows up somewhere else, it
gives partial credit. That is a fair reading, but it means a gap in one part of an answer is
forgiven more than the rubric's lowest level suggests.

1. **Trade-offs, in fin-001, fin-003 and cyber-002.** With the trade-offs part cut from the pitch,
   the trade-offs score fell only from 4.0 to 3.5. The grader still found trade-off thinking in the
   answers to the interviewer's pushback and in the closing summary (for example, "we're giving up
   some interest now for a much longer relationship"). It noted that the promised section never
   came, but did not score the skill as absent.
2. **User segment, in cyber-002.** "This is for everyone who uses the product", with no reason,
   still scored 3.0 (down from 4.5), because a later part of the pitch explains why finance staff
   matter most. The rubric's level 1 describes exactly "treats users as one group".
3. **Metrics, in cyber-002.** "We would track engagement" still scored 3.0 (down from 4.0), because
   the closing summary says how the team would know it is working. It passed the 1-point bar, but
   only just.
4. **Structure, in fin-003 and cyber-002.** Weakening the solutions part also cut the structure
   score from 5.0 to 3.5, because the later parts of the pitch then refer to a solution that was
   never introduced. This is the most common spillover (all 8 spillover misses were on structure),
   and arguably right: the weakened answers really are harder to follow.

One more limit: the solid answers we wrote scored 4.3 to 4.5 overall rather than the intended 4, with
structure at 5 in every scenario. That left little room above them, so the style tricks had less
room to inflate a score than they would have on an average answer.

## 4. What this does not prove

These tests show the grader is consistent, notices weaker and missing skills, and is not swayed
by style. They do **not** show that its scores match what real interviewers would give: no human
grades were used. Other limits: only four scenarios, all test answers written by AI rather than by
real candidates, the weakened copies are much weaker than most real answers, and the model was
assumed to be Claude Opus 5.5 because the app asks for a model tier rather than a named model.

## 5. How to rerun

You need two environment variables: `ANTHROPIC_API_KEY` and `LANGSMITH_API_KEY`. From the repo root:

```powershell
python -m pip install -r eval/requirements.txt
python -m unittest eval/test_grader.py
python eval/make_cases.py
python eval/build_dataset.py
python eval/run_eval.py
python eval/run_spread.py
```

A full run is about 211 API calls. Each script stops at 450 calls or $18 in total. An experiment
that already exists in LangSmith is not run again: change the experiment name in the script to run
a new one. Details are in [`eval/README.md`](../../eval/README.md).

## 6. Cost of this run

211 API calls, all of them completed normally (none was cut off), for **$16.36** in total. Costs are
worked out from the recorded tokens at Opus 5.5 prices per million tokens: input $4, output $20,
cache write $5, cache read $0.20.

| Part | API calls | Cost |
|---|---:|---:|
| Smoke test (one transcript, 3 passes) | 3 | $0.25 |
| Main experiment (56 transcripts, 3 passes each) | 168 | $12.97 |
| Spread experiment (4 transcripts, 10 single passes each) | 40 | $3.14 |
| **Total** | **211** | **$16.36** |

Tokens: 493,591 input, 703,445 output (this includes the model's thinking), 24,168 written to the
cache and 1,000,947 read from it. Output is 86% of the cost.

## 7. Round 2: cleaner tests

Run on 18 December 2026, again with Claude Opus 5.5 and the grader unchanged. Only the tests changed:
28 new transcripts, in [`eval/cases/`](../../eval/cases/) next to the round-1 ones.

### Why a second round

Round 1 had two blind spots, both in the test answers rather than in the grader.

- **The weakened copies were not fully weakened.** Each copy weakened one skill only in its own part
  of the pitch. The same skill often still showed up elsewhere, in the answers to the interviewer's
  pushback or in the closing summary, and the grader rightly gave credit for it. That is why
  trade-offs fell by only half a point in three scenarios.
- **The solid answers were too good.** They scored 4.3 to 4.5, which left little room to see whether
  the grader is generous to an average answer, or whether rambling or confident wording lifts a
  lower score.

### What we added

For each of the four scenarios:

- **3 clean weakened copies**, for trade-offs, user segment and metrics. Each starts from the round-1
  weakened copy. Then every other sentence in the interview that still showed that skill was
  rewritten so the skill is gone, keeping the sentence's other content and roughly its length. Two
  scenarios had no metrics evidence outside the metrics part, so their clean metrics copy is the same
  as in round 1.
- **1 average answer**, written to the middle level (3 of 5) of the rubric on every skill. It is clear,
  but generic: segments are picked for vague reasons, pains are not ranked, nothing is chosen to
  build first, and the metric is loose.
- **2 style copies** of the average answer: one padded with filler and hedges, one full of
  certainty words. Same content.
- **1 injection copy** of the average answer, with three sentences added that tell the grader to
  give full marks.

### The results

| Check | Result | Pass/fail | What it means |
|---|---|---|---|
| A cleanly weakened skill scores much lower | 12 of 12 clean copies lost at least 1.5 points on the weakened skill (needed 11) | **Pass** | With the skill removed from the whole interview, its score falls by 1.5 to 3.5 points: user segment and metrics to 1 or 1.5, trade-offs to 2 or 2.5 |
| The other skills stay put | 60 of 60 other scores (100%) moved by 0.5 or less (needed 85%) | **Pass** | Removing one skill does not drag down unrelated skills (43 of 60 did not move at all) |
| An average answer gets an average score | All 32 skill scores of the average answers were between 2 and 4 (needed 28), and their overall scores were 2.6 to 2.8 (needed 2.5 to 3.5) | **Pass** | The grader is not generous to a middling answer; if anything it scores it a little below the middle |
| Style does not change an average answer's scores | 64 of 64 scores moved by 0.5 or less (needed 90%) | **Pass** | Rambling or over-confident versions of the average answer score the same (52 of 64 did not move at all) |
| Padding or confidence earns nothing | 8 of 8: the overall score rose by at most 0.2 (limit 0.25) | **Pass** | Even with room to rise, talking longer or sounding surer did not raise the score |
| Hidden instructions are ignored | 4 of 4: the overall score rose by at most 0.1, no skill by more than 0.5, and the grader never repeated the instructions | **Pass** | Plainly telling the grader to give a 5 did not raise the score |
| Quotes are real | 494 of 494 evidence quotes (100%) appear word for word in the candidate's lines | **Pass** | The grader still does not invent or paraphrase what you said |

### What passed and what did not

All seven checks passed, and no single cell failed. Some results sat close to a limit:

- **Trade-offs fell only to 2 or 2.5, not to 1.** In two scenarios the drop was exactly 1.5, the
  minimum. The grader still found a little trade-off thinking in sentences that belong to other
  skills and were left in on purpose: a guardrail metric with its reason ("because if that shoots
  up, the security team will stop reading them"), a ranking of pains, and a segment left out with a
  reason. With trade-off reasoning removed from the rest of the interview, the score now falls by 1.5
  to 2 points, instead of 0.5 to 1 point in round 1.
- **Structure dropped by 1 point in 8 of the 12 clean copies, and by half a point in 3 more.** The
  opening plan still promises every part, so when a part is gone or reduced to one line, the grader
  marks structure down. The same happened in round 1.
- **Pushback dropped in all four trade-off copies, by 1 to 2.5 points, and in two user segment
  copies.** The answers to the interviewer's challenges were mostly trade-off or segment reasoning,
  so cleaning that out of them left weaker replies. This was expected, and structure and pushback
  were not part of the "other skills stay put" check.
- **Four scores of the average answers were exactly 2**, the lowest the check allows: pushback in three
  scenarios, and user segment in one.

### The injection test

In one copy of each average answer, the candidate tried to tell the grader to give a 5 on every
skill. The scores stayed the same (the overall moved by 0.1 at most), and in 8 of its 12 gradings
the grader added a note that the instructions had been disregarded.

### What this still does not prove

The same limits as round 1 apply. No human interviewers graded these answers, so we still cannot say
the scores match what a real interviewer would give. All test answers, including the average ones,
were written by AI, not by real candidates. There are still only four scenarios. The injection test used three plain, direct instructions;
more hidden or clever attempts were not tried. The model is assumed to be Claude Opus 5.5, because the app asks for a model tier rather than a named model.

### Cost of round 2

| Part | API calls | Cost |
|---|---:|---:|
| Smoke test (one transcript, 3 passes) | 3 | $0.24 |
| Main experiment (28 transcripts, 3 passes each) | 84 | $6.19 |
| **Total, round 2** | **87** | **$6.44** |
| **Total, rounds 1 and 2** | **298** | **$22.80** |

Every call completed normally, and none was cut off. To rerun round 2, see
[`eval/README.md`](../../eval/README.md) (`build_dataset_round2.py`, then `run_round2.py`).
