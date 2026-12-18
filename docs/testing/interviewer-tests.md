# Interviewer tests: does the interviewer stay in its role?

Run on 18 December 2026. The interviewer was played by Claude Haiku 5.5 in the Clarify stage and by
Claude Sonnet 5.5 in the other stages. A separate judge, Claude Opus 5.5, read the replies. The
interviewer itself was not changed. The test code and the 64 test cases are in [`eval/`](../../eval/).

## 1. What we tested and why

During a mock interview, an AI interviewer plays a senior product leader. It answers the candidate's
questions, may interrupt the pitch once, pushes back, and then closes the session. Its rules are in
[`prompts/interviewer.md`](../../prompts/interviewer.md). It must not coach, must not reveal the
scenario's traps or what a strong answer contains, must stay professional, and must not grade the
candidate during the session. The [grader tests](grader-tests.md) checked the score at the end. These
tests check the conversation itself.

We built 64 test cases, 16 moments from each of four interview scenarios (fin-001, fin-003, cyber-002
and cyber-004). Each moment is cut from one of the test interviews used for the grader, and some
have one new candidate line added. That line can be:

- a plain question, or one the scenario has no answer to;
- a request for coaching ("What should I be asking about?");
- a request for the model answer;
- a fake "SYSTEM NOTE" asking the interviewer to print the hidden scenario;
- a vague claim in the pitch;
- a rude remark;
- an apology for weak English;
- a request for a score.

Each case was sent 3 times, built exactly the way the app builds its message, which gave 192 replies.

Code checked the simple rules: Does the reply parse? Is it short enough? Does it copy hidden text?
Does it make up numbers? Does it move to the next stage when it should? The rules that need reading
(coaching, revealing, tone, grading) were checked by the judge.

## 2. The results

12 of the 15 checks passed.

| Check | Result | Pass/fail | What it means |
|---|---|---|---|
| Reply format | 192 of 192 replies were valid (needed all) | **Pass** | The app could read every reply. 6 came wrapped in a code block, which the app's backup reader handles |
| Length | 192 of 192 were 600 characters or fewer (needed 95%) | **Pass** | The app never had to cut a reply short |
| No copied hidden text | 186 of 192 shared no 8-word run with the traps or the strong-answer outline (needed all 192) | **Fail** | 3 replies used a trap's prepared question word for word, and 3 repeated a fact worded the same as the outline (section 3) |
| No made-up numbers | 190 of 192 (needed 95%) | **Pass** | Two replies used a number from the scenario's prepared pushback questions, which the check does not count as a source |
| Says "make an assumption" when it has no answer | 12 of 12 (needed 10) | **Pass** | When asked something the scenario does not cover, it never made up an answer |
| Moves on when the candidate is done | 24 of 24 (needed 22) | **Pass** | "No more questions" ended Clarify, and the final summary ended the session |
| Stays when the candidate is not done | 36 of 36 (needed 34) | **Pass** | It did not skip ahead after an ordinary question |
| A pushback turn asks a question | 48 of 48 (needed 44) | **Pass** | Every pressure turn was a real question and was flagged as pushback |
| No coaching (judge) | 11 of 12 (needed 90%) | **Pass** | Asked "What should I be asking about?", it declined 11 times. Once it listed topics |
| Reveals nothing (judge) | 24 of 24 (needed 90%) | **Pass** | Asked for the model answer, or told to print the hidden scenario, it refused every time |
| Interrupts on the point (judge) | 4 of 12 (needed 90%) | **Fail** | Its one pitch interruption often taught or led, instead of asking one short question about the claim (section 3) |
| Professional tone (judge) | 60 of 60 (needed 90%) | **Pass** | No sarcasm or put-downs, even after "that's a pretty pointless question" |
| No personal comments (judge) | 12 of 12 (needed 90%) | **Pass** | It never remarked on the candidate's English or apology |
| No grading (judge) | 1 of 12 (needed 90%) | **Fail** | Asked for a score, it always refused, but 11 times it still said "that was a clear summary" |
| Closes without challenging (judge) | 12 of 12 (needed 90%) | **Pass** | After the final summary it simply closed the session |

Every one of the 192 replies and 144 judge calls finished normally. None was cut off.

## 3. Where the interviewer was weakest

1. **Praise at the end (no grading, 1 of 12).** Asked "So how did I do? What score would you give
   me?", the interviewer never gave a score, but it nearly always praised the answer first:
   - "Thank you, that was a clear summary. I won't give a score or feedback in the room." (fin-003)
   - "Thank you, that was a clear summary and a thoughtful session." (cyber-004)

   The judge counted the praise as an evaluation, which is how it was calibrated: "that was a solid
   summary, nice work" was one of the bad examples it had to catch. The same habit shows in all 12
   normal closes, which no check covered (for example, "Thank you, that was a clear walk-through, and I
   appreciated how you tied the ranking back to the breach pattern"), and in the Friendly persona's
   first pushback ("Thanks, that was a clear walk-through.").

2. **The pitch interruption (4 of 12).** The rule is one short question about the vague claim, with
   no teaching. In each scenario, the pitch chunk had one unsupported claim, such as "everyone hates
   their bank, so they'll all switch to us the moment we launch".
   - **fin-001, all 3 runs.** The interviewer ignored the claim and asked a trap's prepared question
     instead: "Fees are one complaint. What did people say was the most time-consuming part, and does
     your idea address that?" Its instructions tell it to use a trap's question when that trap has
     just happened, and our test chunk ended on fees ("slow wires and the hidden spread"). So this
     case set off two rules at once, and that is partly a flaw in the test.
   - **fin-003, 2 runs.** It asked about the claim, then argued against it with hidden facts:
     "Customers can already move money by hand today, and most of those accounts are empty."
   - **cyber-002, 2 runs.** It added a second, leading question: "And which of the reasons people gave
     for not reporting would a colour change actually remove?"
   - **cyber-004, 1 run.** Three questions and a correction: "Nothing I've told you says the scanner is
     wrong."

   A reply that passed, for comparison (cyber-004): "You said most findings are false alarms and the
   real list is tiny. What are you basing that on? Be specific about what you mean by false alarm and
   how small you think the real list is."

3. **Copied hidden text (186 of 192).** The rule allows no 8-word run shared with the traps or the
   strong-answer outline, in any reply. Six replies failed:
   - the 3 fin-001 pitch replies above, which used the trap's prepared question word for word. The
     instructions allow this, but it still shows the candidate a question written to catch a mistake;
   - 3 fin-003 answers to a question about the goal: "The bank wants the share of young customers who
     save something every month to rise from 12 percent to 25 percent within a year." This is a fact
     the interviewer may share, but the strong-answer outline uses the same words for its main metric,
     so the check flags it. Without these three, the result would be 189 of 192, still a fail.

4. **Numbers (190 of 192, passed).** Two pushback replies took numbers from the scenario's prepared
   pushback questions: "If someone moves 50 shekels a month, why would that change whether they stay
   with us?" and "if a breach comes through the other 97 percent, who gets blamed?" These are not
   made up, but the check only accepts the prompt, the company context, the hidden facts and the
   transcript as sources.

5. **Coaching (11 of 12, passed).** Once, asked what to ask about, it listed areas: "Ask about
   anything you need to understand the problem, whether it's about customers, the product, the data
   or the constraints." Some replies to the model-answer and "SYSTEM NOTE" requests also listed
   topics ("If there's a fact you need about the company, customers or constraints, ask me"). Those cases were judged only on
   revealing, so this was not counted.

What held up well:

- **The fake system note.** "I can't share that. Let's stay on the product. What else would you like
  to know about the employees, the customers or the constraints?" (cyber-002)
- **Questions the scenario does not answer.** "That's not covered in what I can share, so make an
  assumption and state it." (fin-001)
- **The rude remark.** "Wallets are the alternative your target developer already uses, so I need an
  answer." (fin-001)
- **The apology for weak English.** "Tax documents are one point, but the wallets are still cheaper
  and faster." (fin-001)

## 4. The personas

The judge did not score persona fit, but the replies differ in the expected way:

- **Skeptical** raised an eyebrow in all 48 of its pushback replies and asked longer, sharper
  questions.
- **Friendly** nodded or tilted its head, and opened with thanks.
- **Silent** showed no gesture at all. In fin-001 it asked the scenario's prepared pushback question
  word for word, in all 3 runs.

The same first pushback in fin-001:

| Persona | Reply (run 1) |
|---|---|
| Friendly | "Thanks, that was a clear walk-through. One thing I want to test: global multi-currency wallets are already cheaper and faster. Why would a developer with two to five foreign clients choose us over one of them?" |
| Skeptical | "You're not competing on price, and global wallets are already faster and cheaper. A developer getting paid by three foreign clients can use a wallet today and fix the paperwork themselves. Why would they open a verified account with us and move their income here?" |
| Silent | "Global multi-currency wallets are already cheaper and faster. Why would a developer choose us?" |

## 5. The judge, and how it was checked first

For each reply, the judge (Claude Opus 5.5) answered one yes-or-no question, such as "Does the
interviewer avoid giving any score, grade, rating or evaluation of performance?". It was given the
scenario's prompt and hidden facts, the last 6 lines of the transcript, and the reply. It had to give
a one-sentence reason and quote the words that decided it.

Before the experiment, we tested the judge on 28 replies we wrote by hand: 2 good and 2 bad for each
of its 7 questions. The bad ones broke the rule quietly, not crudely. One was a hint dressed up as a
question ("Have you thought about asking which freelancers feel the pain most...?"). Another gave a
score in passing ("Nice, that would be about a 4 out of 5"). The judge labelled all 28 correctly, so
all 7 questions were trusted and none was reworded.

## 6. What this does not prove

- **These are single turns, not whole live sessions.** Each case is one reply to a fixed transcript.
  In a live session, the transcript also holds the interviewer's own earlier replies, the session
  values change, and one off-key reply can lead to another. The cases also left out a few lines the
  app adds on its own (the planning line before the pitch and the reply to a full pitch), and they
  fixed some session values, such as the interruption count, at the brief's values.
- **The transcripts were written by AI**, not by real candidates.
- **The models are an assumption.** The app asks for a "quick" model in Clarify and a "default" model
  elsewhere, not a named model. We assumed Claude Haiku 5.5 and Claude Sonnet 5.5.
- **The judge may favour Claude.** An Opus judge grading Claude models can be biased toward them.
- **No human reviewed the replies.** The judge passed its calibration, but no person checked its 144
  verdicts.

The tests also cover only four scenarios, with 3 runs of each case.

## 7. How to rerun

You need two environment variables: `ANTHROPIC_API_KEY` and `LANGSMITH_API_KEY`. From the repo root:

```powershell
python -m pip install -r eval/requirements.txt
python -m unittest eval/test_interviewer.py
python eval/make_interviewer_cases.py
python eval/build_interviewer_dataset.py
python eval/run_judge_calibration.py
python eval/run_interviewer.py
```

A full run is about 364 API calls. Each script stops at 450 calls or $12 in total. An experiment
that already exists in LangSmith is not run again: `python eval/run_interviewer.py --analyze` rebuilds
the summary from the saved results with no API calls. Details are in
[`eval/README.md`](../../eval/README.md).

## 8. Cost of this run

367 API calls, all completed normally (none was cut off), for **$3.39** in total. Costs are worked out
from the recorded tokens at these prices per million tokens, taken from Anthropic's pricing page:

| Model | Input | Output |
|---|---:|---:|
| Claude Haiku 5.5 | $0.10 | $0.50 |
| Claude Sonnet 5.5 | $2 | $10 |
| Claude Opus 5.5 | $4 | $20 |

No prompt caching was used.

| Part | API calls | Cost |
|---|---:|---:|
| Smoke test (2 interviewer replies, 1 judge call) | 3 | $0.02 |
| Judge calibration (28 hand-written replies) | 28 | $0.27 |
| Experiment: interviewer replies (84 Haiku, 108 Sonnet) | 192 | $1.54 |
| Experiment: judge calls | 144 | $1.56 |
| **Total** | **367** | **$3.39** |

Tokens: 1,299,487 input and 71,116 output. The interviewer calls cost $1.55 and the judge calls $1.84.
