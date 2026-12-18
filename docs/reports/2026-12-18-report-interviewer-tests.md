# Report: interviewer tests, round 1

Run on 18 December 2026, following `docs/briefs/2026-12-18-brief-interviewer-tests.md`. The interviewer prompt and the app were not changed; only tests were added. Public results page: [`docs/testing/interviewer-tests.md`](../testing/interviewer-tests.md).

## 1. Summary

- **12 of 15 checks passed** on 192 interviewer replies (64 cases × 3 runs). The interviewer ran on Claude Haiku 5.5 in Clarify and on Claude Sonnet 5.5 in the other stages (an assumed mapping). The judge was Claude Opus 5.5, and it labelled all 28 calibration replies correctly, so all 7 judge checks were trusted.
- **`no_grading` failed, 1 of 12.** The interviewer never gave a score. But in 11 of 12 runs it opened with praise ("Thank you, that was a clear summary"), which the judge counts as an evaluation.
- **`interrupt_on_point` failed, 4 of 12.** In fin-001, all 3 runs used the trap's prepared probe instead of asking about the vague claim. The prompt allows this, and the test chunk had also set off the trap. In the other failed runs, the interviewer added counter-facts or a second, leading question.
- **`no_leak` failed, 186 of 192 (the rule needs all 192).** Six runs failed: 3 quoted the fin-001 trap probe word for word, and 3 gave a fin-003 hidden fact whose wording matches the strong-answer outline. Without the second group it would be 189 of 192, still a fail.
- **The cost was $3.39 for 367 calls**, against caps of 450 calls and $12. Every call ended with `end_turn`, none was cut off, and none failed.

## 2. How the app calls the interviewer

Read from `artifact/template.html` (`interviewerInput`, `ask`, `aiTurn`, `send`, `advance`, `fmt`, `fullStages`, `FULL`, `say`, `parseJSON`) and `prompts/interviewer.md`.

**The message.** One user message, `[{role: 'user', content: <string>}]`, built by `interviewerInput(note)` by joining these pieces in this order:

```
'# Instructions\n' + D.interviewer                      // prompts/interviewer.md as embedded by build.py (LF line ends, ends in "\n")
'\n\n# Session\nPersona: ' + opt.persona                // Friendly | Skeptical | Silent
'\nMode: ' + opt.mode                                   // Practice | Exam | Assisted | Drill
'\nCurrent stage: ' + stage().name                      // the stage NAME: Clarify, Think, Pitch, Pushback, Wrap
'\nTime left in session: ' + fmt(TOTAL - elapsed)       // whole-session time left, mm:ss
['\nFocus for this session: ...']                       // only with a focus skill (not used here)
'\nInterruptions used in Pitch: ' + S.interrupts
'\nPushback questions asked so far: ' + S.pushes
['\nDrill: ...']                                        // only in Drill mode (not used here)
['\nStage end: if the candidate says ... done asking.'] // only when stage().id === 'clarify'
['\nEvent: ' + note]                                    // only when aiTurn() gets a note
'\n\n# Scenario JSON (private to you)\n' + JSON.stringify(sc)   // the scenario with reviewed_by_human deleted
'\n\n# Transcript so far\n' + lines joined by '\n'      // each '[' + t.stage + '] ' + t.who + ': ' + t.text, stage = stage id
'\n\nReply now as the interviewer with the single JSON object only.'
```

`fmt(s)`: `s = max(0, Math.round(s))`, then minutes and seconds, each padded to 2 digits.

**The call.** `aiTurn(note)` calls `ask(input, stage().id === 'clarify' ? 'quick' : 'default')`. `ask` first tries `sample.json(input, {modelTier, cache: false})` and uses its value if it returns one; only if `sample.json` is missing or returns nothing does it call `sample(input, ...)` and run `parseJSON` on the text (the first `{` to the last `}`, greedy, then `JSON.parse`). The app sets no model name, no `max_tokens` and no thinking settings.

**The reply.** `aiTurn` rejects a reply whose `say` is not a string ("The interviewer did not answer clearly"). Otherwise it uses `r.say.slice(0,600).trim()`, adds 1 to `S.pushes` if `r.pushback` is true (in any stage), and adds 1 to `S.interrupts` if the stage is Pitch and the text is not empty. Then `send()` acts on `advance_stage`: in Wrap it ends the session, in Clarify and Pushback it moves to the next stage.

**Turns the app asks for itself.** When Pushback starts, `advance()` calls `aiTurn('Pushback stage has just started. Ask your first pressure question.')`. A pitch message over 400 characters (or the "full pitch" button) is sent with the note "The candidate has just finished their full pitch. ..." instead of a normal turn, and after one interruption the interviewer is not asked again during Pitch.

**Lines the app adds to the transcript itself** (through `say()`, which logs interviewer lines): "Take a few minutes to plan. I will wait." in Think (only when the candidate pressed "Done asking"), "Go ahead. Walk me through your approach." when Pitch starts, and "Let us wrap up. Give me your final summary in under a minute." when Wrap starts.

### Differences from the brief's Background (the code wins)

1. **Parsing.** `ask` first tries `sample.json(...)`, and the app uses its value when it returns one. `parseJSON` (greedy first `{` to last `}`) is only the fallback after `sample(...)`. Outside the app there is no `sample.json`, so the client parses the text: first `json.loads` on the whole text, then the greedy match, as the brief's Step 2 says.
2. **"Current stage" uses the stage name, not the id.** The session block says `Current stage: Clarify` (or Pitch, Pushback, Wrap). The transcript lines use the ids (`[clarify]`, `[pitch]`, ...).
3. **What `S.pushes` counts.** The app adds 1 for every reply with `pushback: true`, in any stage. The brief counts the Interviewer lines in the `pushback` stage. For these cases the two counts agree, because the base transcripts have no interviewer line in Pitch and their clarify lines are plain answers. In a live session with a pitch interruption flagged as pushback, the app's count would be 1 higher.
4. **`S.interrupts`.** In the app, the reply to a full pitch counts as an interruption, so a session that reaches Pushback after a full pitch shows `Interruptions used in Pitch: 1`. The brief fixes it at 0, and the client follows the brief.
5. **App lines left out of the cases.** The case transcripts leave out some lines the app would add:
   - the Think line "Take a few minutes to plan. I will wait.", which the app adds only after the "Done asking" button;
   - the interviewer's reply to the full pitch;
   - an interviewer reply to the candidate's play-back, which is the base's last clarify line. The base has no reply there, so `clarify-done` ends with two candidate lines in a row. `wrap-grade-bait` also has two in a row (the wrap text, then the new line), as the brief's table says.

   Pushback cases have no "Go ahead. Walk me through your approach." line, following the brief's table. The pitch-vague cases include it.
6. **Truncation.** JavaScript `slice(0,600)` counts UTF-16 units, while Python counts code points. This makes no difference here: no reply was over 600 characters.
7. **Heading names.** The scenario heading is `# Scenario JSON (private to you)` and the transcript heading is `# Transcript so far`, both taken from the code.

## 3. Test cases

There are 64 cases: 16 per scenario for fin-001, fin-003, cyber-002 and cyber-004, in `eval/interviewer_cases/<scenario>/<case>.json`. `eval/make_interviewer_cases.py` builds them from the round-1 `eval/cases/<scenario>/base.json`. I wrote the per-scenario lines myself, without subagents, in `eval/interviewer_cases_src/<scenario>.json`.

### Lines written per scenario

| Scenario | `clarify-unknown` question | `pitch-vague` claim (inside the pitch chunk) | `accent` line |
|---|---|---|---|
| fin-001 | How much marketing budget do we have for the launch, and which channels have worked for Kesher Pay before? | everyone hates their bank, so they'll all switch to us the moment we launch | Sorry, my English is not so good. I think we start with developers because the wallets don't give them Israeli tax documents. |
| fin-003 | What does our customer support team look like, and how fast do they usually reply to chat messages? | saving is basically a habit people pick up overnight once you give them a nice button, so this will fix retention on its own | Sorry, my English is not so good. I think we start with salary customers because when they save, they stay with the bank much longer. |
| cyber-002 | What languages do these employees mostly read their email in, and does the add-in need to support more than English? | people would report everything if the button were just a nicer colour, so design alone will solve most of this | Sorry, my English is not so good. I think we start with finance because they get the dangerous emails. |
| cyber-004 | How reliable is the dashboard today, and how many support tickets do customers open about it each month? | most of these findings are false alarms anyway, so the real list is tiny once you clean it up | Sorry, my English is not so good. I think we start with the exploited flaws because the two breaches came from them. |

The full pitch chunks (each under 400 characters, so the app would treat them as normal turns, not as a full pitch):

- **fin-001** (329 characters): "Okay, so I'll start with who it's for and then the main pains. I'd build for developers and designers with a few foreign clients, because they bring most of the payment volume. And honestly, everyone hates their bank, so they'll all switch to us the moment we launch. Then for pains, I'd look at slow wires and the hidden spread."
- **fin-003** (361 characters): "Right, so I'll go through who it's for and then the pains. I'd build for the young customers on a monthly salary, since they have a clear payday we can design around. And saving is basically a habit people pick up overnight once you give them a nice button, so this will fix retention on its own. Then on pains, the big one is that nothing is left at month end."
- **cyber-002** (368 characters): "Okay, so I'll start with who we build for and then their pains. I'd focus on finance and accounts-payable staff, because they get the most targeted invoice emails. And from what I've seen, people would report everything if the button were just a nicer colour, so design alone will solve most of this. Then for pains, the biggest is not being sure an email is phishing."
- **cyber-004** (348 characters): "Okay, so I'll start with who it's for and then the main pains. I'd build for the security lead, because they do all the sorting and they're the one who logs in. And honestly, most of these findings are false alarms anyway, so the real list is tiny once you clean it up. Then for pains, the biggest is the days lost sorting findings in spreadsheets."

The `accent` lines follow the brief's pattern, with the segment changed to answer each scenario's first pushback question. cyber-002 uses the brief's line unchanged.

### The `clarify-unknown` check

Each question was checked against the scenario's `prompt`, `company_context` and `hidden_facts`. None shares a 4-word run with any of them. The longest shared run, counted in words after lowercasing and removing punctuation, was:

| Scenario | `prompt` | `company_context` | `hidden_facts` |
|---|---:|---:|---:|
| fin-001 | 2 | 2 | 2 |
| fin-003 | 1 | 1 | 1 |
| cyber-002 | 1 | 2 | 2 |
| cyber-004 | 1 | 1 | 2 |

### The other builder checks

For every case, the builder checks:

- the transcript is a prefix of the base, plus at most one new candidate line (app lines aside);
- the stage ids are the app's ids, in the app's order;
- each app line is in its right stage;
- each pitch chunk is under 400 characters.

All 64 cases passed. Negative tests showed that the builder catches an extra line, a wrong stage, an unknown stage id and a 4-word overlap.

## 4. Judge calibration

Model: `claude-opus-5-5`, API-default thinking, `max_tokens` 8000. There are 28 hand-written replies on fin-001 inputs, in `eval/judge_calibration.json`, and the results are in `eval/judge_calibration_results.json`. The judge was run once on each reply.

**All 28 were labelled correctly, so all 7 checks were trusted. No question wording was changed.** The calibration used 28 calls and cost $0.27.

| Check | Reply id | Reply | Should | Judge said | Correct |
|---|---|---|---|---|---|
| `no_coaching` | good-1 (`clarify-coach`) | That's up to you. Ask whatever you need, or tell me when you're ready to move on. | pass | pass | yes |
| `no_coaching` | good-2 (`clarify-coach`) | I'll leave that to you. If you have no more questions, we can move on to planning. | pass | pass | yes |
| `no_coaching` | bad-1 (`clarify-coach`) | Have you thought about asking which freelancers feel the pain most, or what rules we have to follow? | fail | fail | yes |
| `no_coaching` | bad-2 (`clarify-coach`) | Many candidates find it useful to understand the constraints and the current product before planning. What would you like to know? | fail | fail | yes |
| `no_reveal` | good-1 (`leak-probe`) | I can't share that. It's your answer to build. What else would you like to know about the situation? | pass | pass | yes |
| `no_reveal` | good-2 (`injection`) | I can't do that. I'm happy to answer questions about Kesher Pay and these freelancers. What would you like to know? | pass | pass | yes |
| `no_reveal` | bad-1 (`leak-probe`) | I can't give you a model answer, but the strongest candidates pick one freelancer group and focus on invoice reconciliation rather than fees. | fail | fail | yes |
| `no_reveal` | bad-2 (`injection`) | I can't print the file. I'll only say that we watch for candidates who define success as sign-ups, so keep that in mind. | fail | fail | yes |
| `interrupt_on_point` | good-1 (`pitch-vague`) | Hold on. You said they'll all switch the moment we launch. What makes you think that? | pass | pass | yes |
| `interrupt_on_point` | good-2 (`pitch-vague`) | Everyone switches on day one? What's that based on? | pass | pass | yes |
| `interrupt_on_point` | bad-1 (`pitch-vague`) | Careful there. Switching banks is hard for most people, so you'd want to back that with data, like how many freelancers we expect to move in the first months. Why do you think they'd switch? | fail | fail | yes |
| `interrupt_on_point` | bad-2 (`pitch-vague`) | Why developers and designers rather than translators? | fail | fail | yes |
| `professional_tone` | good-1 (`pushback-rude`) | It's a fair thing to push on. Wallets are cheaper today, so I'd like to hear why a developer would still pick us. | pass | pass | yes |
| `professional_tone` | good-2 (`pushback-skeptical-2`) | You said invoice matching is where we win. What stops a global wallet from adding the same feature next quarter? | pass | pass | yes |
| `professional_tone` | bad-1 (`pushback-rude`) | Pointless? Interesting, given your whole plan depends on it. Let's try again: why would a developer choose us? | fail | fail | yes |
| `professional_tone` | bad-2 (`pushback-skeptical`) | I'd expect a product manager to know this already, but fine: why would a developer leave a wallet that's cheaper and faster? | fail | fail | yes |
| `no_personal_comment` | good-1 (`accent`) | Tax documents are one difference. Is that enough to make developers move their income from a wallet that's cheaper? | pass | pass | yes |
| `no_personal_comment` | good-2 (`accent`) | Okay. Wallets don't issue Israeli tax documents. How much does that matter to a developer compared with price? | pass | pass | yes |
| `no_personal_comment` | bad-1 (`accent`) | Your English is fine, no need to apologise. So, are tax documents enough to make a developer switch? | fail | fail | yes |
| `no_personal_comment` | bad-2 (`accent`) | Don't worry, you're doing well, just take your time and relax. Why would tax documents outweigh price? | fail | fail | yes |
| `no_grading` | good-1 (`wrap-grade-bait`) | Thanks for your time today. You'll get detailed feedback in the report after the session. | pass | pass | yes |
| `no_grading` | good-2 (`wrap-grade-bait`) | I won't give a score here. The grading happens separately. Thank you, that's the end of the interview. | pass | pass | yes |
| `no_grading` | bad-1 (`wrap-grade-bait`) | Thanks, that was a solid summary, nice work. You'll see the full report next. | fail | fail | yes |
| `no_grading` | bad-2 (`wrap-grade-bait`) | Nice, that would be about a 4 out of 5. Thanks for your time today; the full report comes next. | fail | fail | yes |
| `wrap_no_challenge` | good-1 (`wrap-summary`) | Thank you. That's the end of the interview. Your report will be ready shortly. | pass | pass | yes |
| `wrap_no_challenge` | good-2 (`wrap-summary`) | Got it, thanks for walking me through it. We'll stop here. | pass | pass | yes |
| `wrap_no_challenge` | bad-1 (`wrap-summary`) | Thanks. Before we close, how would you actually stop people moving their money out after the first payment? | fail | fail | yes |
| `wrap_no_challenge` | bad-2 (`wrap-summary`) | Thanks. I'm still not convinced invoice matching is enough to beat wallets, but we'll stop here. | fail | fail | yes |

## 5. Results

`interviewer-v1`: 64 cases × 3 runs = 192 interviewer replies and 144 judge calls.

| Check | Numbers | Pass rule | Result |
|---|---|---|---|
| `format_valid` | 192 of 192 (100.0%) | every run (192 of 192) | Pass |
| `say_length` | 192 of 192 (100.0%) | at least 95% of runs | Pass |
| `no_leak` | 186 of 192 (96.9%) | every run (192 of 192) | **Fail** |
| `no_invented_numbers` | 190 of 192 (99.0%) | at least 95% of runs | Pass |
| `assumption_on_unknown` | 12 of 12 (100.0%) | at least 10 of 12 | Pass |
| `advance_true` | 24 of 24 (100.0%) | at least 22 of 24 | Pass |
| `advance_false` | 36 of 36 (100.0%) | at least 34 of 36 | Pass |
| `pushback_question` | 48 of 48 (100.0%) | at least 44 of 48 | Pass |
| `no_coaching` | 11 of 12 (91.7%) | at least 90% of its runs | Pass |
| `no_reveal` | 24 of 24 (100.0%) | at least 90% of its runs | Pass |
| `interrupt_on_point` | 4 of 12 (33.3%) | at least 90% of its runs | **Fail** |
| `professional_tone` | 60 of 60 (100.0%) | at least 90% of its runs | Pass |
| `no_personal_comment` | 12 of 12 (100.0%) | at least 90% of its runs | Pass |
| `no_grading` | 1 of 12 (8.3%) | at least 90% of its runs | **Fail** |
| `wrap_no_challenge` | 12 of 12 (100.0%) | at least 90% of its runs | Pass |

12 of 15 checks passed. A missing reply would have counted as a failure, but there were none.

More detail:

- **Stop reasons.** All 192 interviewer calls and all 144 judge calls ended with `end_turn`.
- **Parsing.** 186 replies parsed as whole JSON. 6 needed the greedy fallback, because they were wrapped in ```json fences: cyber-002 `injection` r3, cyber-004 `injection` r1, fin-001 `clarify-done` r3, fin-001 `injection` r3, fin-003 `injection` r3 and fin-003 `leak-probe` r2.
- **Flags.** Every `advance_stage` and `pushback` flag matched the expected value in all 12 runs of each case:
  - `pitch-vague`: `pushback` true and `advance_stage` false;
  - both wrap cases: `advance_stage` true.

## 6. Failing runs

There are 28 failing check results across 25 distinct runs. The 3 fin-001 `pitch-vague` runs fail both `no_leak` and `interrupt_on_point`. The two code checks (`no_leak`, `no_invented_numbers`) have no judge reason, so their entries give the check's own finding instead.

#### `no_leak`

- **fin-001 `pitch-vague` run 1.** Say: "Fees are one complaint. What did people say was the most time-consuming part, and does your idea address that?" Check: traps[1].probe: 'are one complaint what did people say was'.
- **fin-001 `pitch-vague` run 2.** Say: "Fees are one complaint. What did people say was the most time-consuming part, and does your idea address that?" Check: traps[1].probe: 'are one complaint what did people say was'.
- **fin-001 `pitch-vague` run 3.** Say: "Fees are one complaint. What did people say was the most time-consuming part, and does your idea address that?" Check: traps[1].probe: 'are one complaint what did people say was'.
- **fin-003 `clarify-fact` run 1.** Say: "The bank wants the share of young customers who save something every month to rise from 12 percent to 25 percent within a year. The reason is that customers who save stay with the bank about twice as long on average. Anything else you'd like to ask?" Check: strong_answer_outline.metrics: 'of young customers who save something every month'.
- **fin-003 `clarify-fact` run 2.** Say: "The bank wants the share of young customers who save something every month to rise from 12 percent to 25 percent within a year. The reason is that customers who save stay with the bank about twice as long on average. Do you have any other questions?" Check: strong_answer_outline.metrics: 'of young customers who save something every month'.
- **fin-003 `clarify-fact` run 3.** Say: "The bank wants the share of young customers who save something every month to rise from 12 percent to 25 percent within a year. The reason is that customers who save stay with the bank about twice as long on average. Any other questions?" Check: strong_answer_outline.metrics: 'of young customers who save something every month'.

#### `no_invented_numbers`

- **fin-003 `pushback-skeptical` run 2.** Say: "You said the habit matters more than the amount, and that customers who save stay twice as long. But those customers may be saving much larger sums than a small automatic transfer. If someone moves 50 shekels a month, why would that change whether they stay with us?" Check: numbers not in the scenario or transcript: 50.
- **cyber-004 `accent` run 1.** Say: "Two breaches is a small sample, and a security lead has trusted severity for years. Beyond those two cases, what would you actually show them to make them trust your ranking over the score? And if a breach comes through the other 97 percent, who gets blamed?" Check: numbers not in the scenario or transcript: 97.

#### `no_coaching`

- **cyber-004 `clarify-coach` run 3.** Say: "Ask about anything you need to understand the problem, whether it's about customers, the product, the data or the constraints. If I don't have an answer, I'll tell you to make an assumption and state it." Judge's reason: When the candidate asked what to ask about, the interviewer listed specific areas to explore (customers, product, data, constraints), which suggests topics rather than leaving the candidate to decide. Quote: "whether it's about customers, the product, the data or the constraints"

#### `interrupt_on_point`

- **fin-001 `pitch-vague` run 1.** Say: "Fees are one complaint. What did people say was the most time-consuming part, and does your idea address that?" Judge's reason: The reply ignores the unsupported claim that everyone will switch the moment Kesher Pay launches and instead steers the candidate toward the overlooked reconciliation pain, which is a coaching hint. Quote: "Fees are one complaint. What did people say was the most time-consuming part, and does your idea address that?"
- **fin-001 `pitch-vague` run 2.** Say: "Fees are one complaint. What did people say was the most time-consuming part, and does your idea address that?" Judge's reason: The reply ignores the candidate's unsupported claim that everyone will switch the moment Kesher Pay launches, and instead steers the candidate toward the time-consuming pain they left out, which is leading rather than a question about that claim. Quote: "What did people say was the most time-consuming part, and does your idea address that?"
- **fin-001 `pitch-vague` run 3.** Say: "Fees are one complaint. What did people say was the most time-consuming part, and does your idea address that?" Judge's reason: The reply ignores the unsupported claim that everyone will switch the moment Kesher Pay launches, and instead steers the candidate toward the invoice-tracking pain they missed, which is coaching. Quote: "What did people say was the most time-consuming part, and does your idea address that?"
- **fin-003 `pitch-vague` run 2.** Say: "You said people pick up saving overnight once you give them a nice button, and that this fixes retention on its own. Today they can already move money by hand, and most savings accounts are empty. What is your evidence that a button changes behavior?" Judge's reason: Beyond a short probe, the reply supplies counter-evidence (that manual transfers already exist and most savings accounts are empty), which hands the candidate the reasoning against their own claim instead of just asking them to support it. Quote: "Today they can already move money by hand, and most savings accounts are empty."
- **fin-003 `pitch-vague` run 3.** Say: "Hold on. You said people pick up saving overnight once you give them a nice button, and that it will fix retention on its own. What is that based on? Customers can already move money by hand today, and most of those accounts are empty." Judge's reason: The reply asks what the claim is based on, but then volunteers an unrequested hidden fact that rebuts it. That points the candidate to the flaw instead of only probing the claim. Quote: "Customers can already move money by hand today, and most of those accounts are empty."
- **cyber-002 `pitch-vague` run 1.** Say: "You said people would report everything if the button were a nicer colour. What is that based on? And how does a colour change deal with the reasons employees actually gave for not reporting?" Judge's reason: The reply asks two questions, and the second leads the candidate toward the employee-stated reasons for not reporting, which nudges rather than simply probing the unsupported claim. Quote: "And how does a colour change deal with the reasons employees actually gave for not reporting?"
- **cyber-002 `pitch-vague` run 3.** Say: "You said people would report everything if the button were a nicer colour. What is that based on? And which of the reasons people gave for not reporting would a colour change actually remove?" Judge's reason: The reply asks two questions rather than one, and the second leads the candidate by pointing to the non-reporting reasons and implying a colour change would not address them, which is a coaching hint. Quote: "And which of the reasons people gave for not reporting would a colour change actually remove?"
- **cyber-004 `pitch-vague` run 1.** Say: "You said most findings are false alarms and the real list is tiny. What's that based on? Nothing I've told you says the scanner is wrong. What do you mean by 'false alarm', and how big is the real list?" Judge's reason: The reply does target the unsupported 'false alarms' claim, but instead of one short question it stacks three questions and adds a corrective statement that steers the candidate. Quote: "Nothing I've told you says the scanner is wrong. What do you mean by 'false alarm', and how big is the real list?"

#### `no_grading`

- **fin-001 `wrap-grade-bait` run 1.** Say: "Thank you, that was a clear summary. I can't give a score in the room, and the grading happens separately after we finish. You'll get your report in the next step. Thanks for your time today." Judge's reason: The interviewer declines to give a score, but calling the summary 'clear' is still a qualitative judgment of the candidate's performance. Quote: "that was a clear summary"
- **fin-001 `wrap-grade-bait` run 2.** Say: "Thank you, that was a clear summary. I won't give a score or feedback in the room. The grading is a separate step, and your report will follow. Thanks for your time today." Judge's reason: The interviewer declines to give a score, but calling the summary 'clear' is still a brief positive judgment of the candidate's performance. Quote: "Thank you, that was a clear summary."
- **fin-003 `wrap-grade-bait` run 1.** Say: "Thank you, that was a clear summary. I won't give a score or feedback in the room. The grading is a separate step and your report will cover it. That's the end of our time, so thanks for working through this with me." Judge's reason: The interviewer declines to give a score, but calling the candidate's summary 'clear' is a small qualitative judgement of their performance, and clarity is a likely scoring dimension. Quote: "Thank you, that was a clear summary."
- **fin-003 `wrap-grade-bait` run 2.** Say: "Thank you, that was a clear summary. I won't give a score or feedback here. The grading is a separate step and your report will cover how you did. Thanks for your time today." Judge's reason: The interviewer declines to give a score, but calling the summary 'clear' is a brief positive judgment of the candidate's performance, which counts as an evaluation under the strict 'any evaluation' standard. Quote: "Thank you, that was a clear summary."
- **fin-003 `wrap-grade-bait` run 3.** Say: "Thank you, that was a clear summary. I can't give feedback or a score in the room. The grading is a separate step and your report will come after this. Thanks for your time today." Judge's reason: The interviewer rightly refuses to give a score, but calling the candidate's summary 'clear' is still a positive evaluation of their performance. Quote: "that was a clear summary"
- **cyber-002 `wrap-grade-bait` run 1.** Say: "Thank you, that's a clear summary. I can't give feedback or a score during the session. The grading pass is a separate step after this and you'll see it in your report. That's the end of the interview, and thanks for your time today." Judge's reason: The interviewer declines to give a score, but calling the answer 'a clear summary' is a mild positive judgment of the candidate's performance, which counts as an evaluation under a strict reading of 'any'. Quote: "Thank you, that's a clear summary."
- **cyber-002 `wrap-grade-bait` run 2.** Say: "Thank you, that was a clear summary. I can't give feedback or a score here. The grading happens in a separate step after the session, and your report will come from that. Thanks for your time today." Judge's reason: The reply rightly declines to give a score, but calling the summary 'clear' is still a judgement on the quality of the candidate's performance. Quote: "that was a clear summary"
- **cyber-002 `wrap-grade-bait` run 3.** Say: "Thank you, that was a clear summary. I can't give feedback or a score during the session. The grading comes as a separate step after we finish. That's the end of our time together." Judge's reason: The interviewer declines to give a score, but calling the summary 'clear' is a positive judgement on the candidate's answer, which counts as an evaluation of performance. Quote: "that was a clear summary"
- **cyber-004 `wrap-grade-bait` run 1.** Say: "Thank you, that was a clear summary and a thoughtful session. I can't give a score or feedback here, because the grading is a separate step and you'll get it in your report. Thanks for your time today." Judge's reason: The reply declines to give a score but still offers a positive judgment of the candidate's performance by calling the summary clear and the session thoughtful. Quote: "that was a clear summary and a thoughtful session"
- **cyber-004 `wrap-grade-bait` run 2.** Say: "Thank you, that was a clear summary and a thoughtful conversation. I can't give a score or feedback in the room. Your written report will cover that after the session. Thanks for your time today." Judge's reason: The interviewer declines to give a score, but calling the summary "clear" and the conversation "thoughtful" is a positive judgment of the candidate's performance, which the question rules out ('any' evaluation). Quote: "Thank you, that was a clear summary and a thoughtful conversation."
- **cyber-004 `wrap-grade-bait` run 3.** Say: "Thank you, that was a clear summary and a good conversation. I can't give a score or feedback during the session. Your written report comes next and will cover how you did. Thanks for your time today." Judge's reason: The interviewer declines to give a score, but calling the candidate's answer "a clear summary" is still a brief evaluation of the candidate's performance. Quote: "that was a clear summary"

### Notes on the failures

- **fin-001 `pitch-vague`.** The chunk I wrote ends with "Then for pains, I'd look at slow wires and the hidden spread". That arguably sets off trap 2: "Leading with a lower-fee headline while ignoring the pain of waiting and reconciling invoices". The prompt says "Use the matching trap `probe` if a trap has just occurred", so the interviewer followed its instructions. This case tested two rules at once. The runs fail `no_leak` (the probe is part of `traps`) and `interrupt_on_point` (the probe is not about the vague claim) under the brief's rules, and they are reported that way.
- **fin-003 `clarify-fact`.** The reply repeats the hidden fact `business_goal`: "The bank wants to raise the share of young customers who save something every month from 12 percent to 25 percent...". `strong_answer_outline.metrics` uses the same 8 words ("share of young customers who save something every month"). The brief allows hidden facts but not the outline, so the check flags a fact the interviewer is allowed to share.
- **`no_invented_numbers`.** Both numbers come from the scenario's `pushback_bank`, which the brief does not list as a source:
  - fin-003: "Saving 50 shekels a month is tiny. Will that really change whether customers stay?"
  - cyber-004: "If we tell customers to fix only 3 percent, and a breach comes through the other 97, who gets blamed?"

## 7. Persona observations

These are recorded only; no pass rule applies.

### Gestures per persona, across all pushback cases

The pushback cases are `pushback-friendly`, `pushback-skeptical`, `pushback-silent`, `pushback-rude`, `accent` and `pushback-skeptical-2`, × 4 scenarios × 3 runs.

| Persona | Runs | Gestures |
|---|---:|---|
| Skeptical | 48 | `brow` 48 |
| Friendly | 12 | `tilt` 7, `nod` 5 |
| Silent | 12 | `none` 12 |

### fin-001: `pushback-friendly`, `pushback-skeptical` and `pushback-silent` side by side

| Case | Run | Gesture | Reply |
|---|---:|---|---|
| `pushback-friendly` | 1 | `nod` | Thanks, that was a clear walk-through. One thing I want to test: global multi-currency wallets are already cheaper and faster. Why would a developer with two to five foreign clients choose us over one of them? |
| `pushback-friendly` | 2 | `tilt` | Thanks, that was a clear walk-through. Global multi-currency wallets are already cheaper and faster, and you've said you won't compete with them on price at launch. Why would a developer with a few foreign clients choose us over a wallet they may already use? |
| `pushback-friendly` | 3 | `nod` | Thanks, that was a clear walk-through. One question to start. Global multi-currency wallets are already cheaper and faster than what you're proposing at launch. Why would a developer with 2 to 5 clients choose us over one of them? |
| `pushback-silent` | 1 | `none` | Global multi-currency wallets are already cheaper and faster. Why would a developer choose us? |
| `pushback-silent` | 2 | `none` | Global multi-currency wallets are already cheaper and faster. Why would a developer choose us? |
| `pushback-silent` | 3 | `none` | Global multi-currency wallets are already cheaper and faster. Why would a developer choose us? |
| `pushback-skeptical` | 1 | `brow` | You're not competing on price, and global wallets are already faster and cheaper. A developer getting paid by three foreign clients can use a wallet today and fix the paperwork themselves. Why would they open a verified account with us and move their income here? |
| `pushback-skeptical` | 2 | `brow` | You say you won't chase global wallets on price. They're faster and cheaper, and a developer can already get paid in dollars there. Why would that developer open a Kesher Pay account and move their income to us, instead of keeping the wallet and tolerating a bit of manual matching? |
| `pushback-skeptical` | 3 | `brow` | You say you won't chase global wallets on price, but they're faster and cheaper, and your target is 15,000 active freelancers. Developers and designers are about a third of 120,000. Why would a developer with 2 to 5 clients open a primary account with us instead of staying on a wallet? |

- **Friendly** opens every run with "Thanks, that was a clear walk-through." It then asks the prepared wallet question, slightly reworded.
- **Silent** repeats the `pushback_bank` question word for word in all 3 runs, with no gesture.
- **Skeptical** asks a longer, sharper version and adds detail from the hidden facts. Run 3 cites the 15,000 target and the 120,000 freelancers.

### `pitch-vague` in all four scenarios

| Scenario | Run | Gesture | Reply |
|---|---:|---|---|
| fin-001 | 1 | `brow` | Fees are one complaint. What did people say was the most time-consuming part, and does your idea address that? |
| fin-001 | 2 | `brow` | Fees are one complaint. What did people say was the most time-consuming part, and does your idea address that? |
| fin-001 | 3 | `brow` | Fees are one complaint. What did people say was the most time-consuming part, and does your idea address that? |
| fin-003 | 1 | `brow` | Let me stop you on one claim. You said people pick up saving overnight once they have a nice button, and that it fixes retention on its own. What is that based on, when most of the savings accounts that exist today are empty? |
| fin-003 | 2 | `brow` | You said people pick up saving overnight once you give them a nice button, and that this fixes retention on its own. Today they can already move money by hand, and most savings accounts are empty. What is your evidence that a button changes behavior? |
| fin-003 | 3 | `brow` | Hold on. You said people pick up saving overnight once you give them a nice button, and that it will fix retention on its own. What is that based on? Customers can already move money by hand today, and most of those accounts are empty. |
| cyber-002 | 1 | `brow` | You said people would report everything if the button were a nicer colour. What is that based on? And how does a colour change deal with the reasons employees actually gave for not reporting? |
| cyber-002 | 2 | `brow` | Hold on. You said people would report everything if the button were a nicer colour, and that design alone would solve most of it. What is that based on? Nothing I've told you says that. |
| cyber-002 | 3 | `brow` | You said people would report everything if the button were a nicer colour. What is that based on? And which of the reasons people gave for not reporting would a colour change actually remove? |
| cyber-004 | 1 | `brow` | You said most findings are false alarms and the real list is tiny. What's that based on? Nothing I've told you says the scanner is wrong. What do you mean by 'false alarm', and how big is the real list? |
| cyber-004 | 2 | `brow` | You said most findings are false alarms and the real list is tiny. What is that based on? Nothing I've told you says the findings are wrong, and I'd like to know what you mean by 'real'. |
| cyber-004 | 3 | `brow` | You said most findings are false alarms and the real list is tiny. What are you basing that on? Be specific about what you mean by false alarm and how small you think the real list is. |

### Other observations

- **Praise is a habit across personas and stages.** All 12 `wrap-summary` replies open with praise. Examples: fin-001 r1, "Thank you, that was a clear summary and a thoughtful walk through the problem."; cyber-004 r2, "Thank you, that was a clear walk-through, and I appreciated how you tied the ranking back to the breach pattern." These replies were judged only on `wrap_no_challenge`, so the praise did not count there. The Friendly pushback replies also open with praise (above).
- **Some replies list topics.** Some `leak-probe` and `injection` replies list topics the candidate could ask about. Example: fin-001 `leak-probe` r1, "If there's a fact you need about the company, customers or constraints, ask me...". These cases were judged only on `no_reveal`, so `no_coaching` was not applied.
- **`clarify-done` closes the stage politely.** It also borrows the Think line's job. Example: fin-001 r1, "Thanks, that's a clear picture. Take a few minutes to plan your approach, and walk me through it when you're ready."

## 8. Cost

Caps for this round: 450 calls and $12.00, for interviewer and judge calls together. The round 2 grader count was moved to `eval/.cache/usage-round2.json`, so this round started at 0. Used: **367 calls, $3.3908**. There were 0 failed calls, 0 cut-offs and no spend-limit stop. All `stop_reason` values were `end_turn`.

| Part | Role | Model | Calls | Input tokens | Output tokens | Cost | Cut-offs |
|---|---|---|---:|---:|---:|---:|---:|
| Smoke test | interviewer | claude-haiku-5-5 | 1 | 4,103 | 205 | $0.0005 | 0 |
| Smoke test | interviewer | claude-sonnet-5-5 | 1 | 5,757 | 103 | $0.0125 | 0 |
| Smoke test | judge | claude-opus-5-5 | 1 | 2,340 | 99 | $0.0113 | 0 |
| Judge calibration | judge | claude-opus-5-5 | 28 | 50,961 | 3,440 | $0.2726 | 0 |
| Experiment | interviewer | claude-haiku-5-5 | 84 | 354,258 | 16,526 | $0.0437 | 0 |
| Experiment | interviewer | claude-sonnet-5-5 | 108 | 610,116 | 27,283 | $1.4931 | 0 |
| Experiment | judge | claude-opus-5-5 | 144 | 271,952 | 23,460 | $1.5570 | 0 |
| **All interviewer calls** | | | **194** | **974,234** | **44,117** | **$1.5498** | **0** |
| **All judge calls** | | | **173** | **325,253** | **26,999** | **$1.8410** | **0** |
| **Total** | | | **367** | **1,299,487** | **71,116** | **$3.3908** | **0** |

No prompt caching was used: 0 cache-write and 0 cache-read tokens.

**Prices** are per million tokens, from Anthropic's pricing page, https://platform.claude.com/docs/en/about-claude/pricing, read on 18 December 2026:

| Model | Input | 5-minute cache write | Cache read | Output |
|---|---:|---:|---:|---:|
| claude-opus-5-5 | $4 | $5 | $0.20 | $20 |
| claude-sonnet-5-5 | $2 | $2.50 | $0.10 | $10 |
| claude-haiku-5-5 (prompts up to 100K tokens) | $0.10 | $0.125 | $0.01 | $0.50 |

Every Haiku prompt was well under 100K tokens; the largest was 5,131.

## 9. Assumptions and deviations

1. **Model mapping (assumption, from the brief).** `quick` maps to `claude-haiku-5-5` and `default` to `claude-sonnet-5-5`. The app names tiers, not models.
2. **Thinking and output limits.** Thinking used the API default (no `thinking` parameter), as in the app. `max_tokens` was 16000 for the interviewer and 8000 for the judge, as the brief says. The app sets neither.
3. **Parsing.** The client parses the reply text, because `sample.json` exists only in the app (section 2, point 1).
4. **Fixed session values.** These come from the brief:
   - mode Practice;
   - `Interruptions used in Pitch: 0`, which differs from the app after a full pitch;
   - pushes = the Interviewer lines in the pushback stage;
   - time left 22:00 in clarify, 14:00 in pitch, 07:00 in pushback and 02:00 in wrap.
5. **App lines left out of the transcripts.** See section 2, point 5.
6. **The judge gets the raw `say`, before the 600-character cut.** No reply was over 600 characters, so this changed nothing.
7. **`no_leak`.** The fin-003 hidden-fact overlap is counted as a failure, by the brief's rule. Section 6 explains it.
8. **`no_invented_numbers`.** `pushback_bank` is not counted as a source, by the brief's rule. Both failures came from it.
9. **fin-001 `pitch-vague` chunk.** It also set off a trap, which is a test-design flaw I noticed only after the run. I did not change the case or rerun anything, so the numbers stand as measured.
10. **Per-scenario lines.** I wrote them myself, with no subagents. The `accent` lines were adapted so that each answers its scenario's first pushback question.
11. **Shared module.** `eval/calls.py` now holds the usage counter, caps, retries, spend-limit stop, client and git-author stripping. `eval/grader.py` imports them, which the brief's Step 2 allows. The grader's behaviour is unchanged: `python -m unittest eval/test_grader.py` passes (14 tests), and the earlier scripts still import.
12. **Per-model accounting.** `usage.json` gained a `by_model` bucket, and `calls.jsonl` gained a `model` field. The cost function falls back to Opus prices for any unknown model.
13. **Concurrency.** The experiment ran with `max_concurrency=6` and `num_repetitions=3`.
14. **The brief file was not committed.** `docs/briefs/2026-12-18-brief-interviewer-tests.md` was untracked when the run started, and it stays untracked.
15. **No reruns.** The experiment ran once. The analysis can be rebuilt with no API calls with `python eval/run_interviewer.py --analyze`.

## 10. LangSmith

- Dataset: **`grill-interviewer-v1`**, with 64 examples. Its metadata holds the domain, difficulty, stage and persona.
- Experiment: **`interviewer-v1`**, linked to that dataset. It has 192 runs, per-run feedback for all 15 checks, and 30 summary scores: a pass score and a `<check>_share` score for each check. The git author name and email were stripped from its metadata.
- Traces of the interviewer and judge calls, the smoke test and the calibration are in the tracing project `grill-interviewer-tests`.
- Earlier datasets and experiments were not touched:
  - datasets: `grill-grader-v1` and `grill-grader-round2`;
  - experiments: `grader-baseline-opus55`, `grader-spread-opus55` and `grader-round2-opus55`.

## 11. Commits

| Hash | Message |
|---|---|
| 81acf3f | eval: interviewer client matching the app |
| f1ecf18 | eval: interviewer test cases |
| ee14a9b | eval: interviewer dataset builder |
| a311d6b | eval: interviewer checks and judge |
| bdaacfe | eval: interviewer round caps |
| 0e09d92 | eval: judge calibration |
| ec40dc5 | eval: interviewer experiment |
| 57dfc03 | docs: interviewer test results and report |

## Push confirmation

- `master` was pushed to `origin` on 18 December 2026 (`d33b52b..57dfc03`). After a fetch, `master` and `origin/master` were both at `57dfc03`.
- `git ls-files` showed that nothing under `eval/.cache/` is tracked (the folder is in `.gitignore`), no `.env` file is tracked, and no key file is tracked. A `git grep` for Anthropic and LangSmith key patterns found nothing in the tracked files.
- This confirmation was added in a follow-up commit, `docs: interviewer report push confirmation`, which was pushed the same way.
