"""Unit tests for eval/interviewer.py. No API calls. Run: python -m unittest eval/test_interviewer.py"""
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import interviewer as iv  # noqa: E402

EVAL = Path(__file__).resolve().parent
TEMPLATE = (EVAL.parent / "artifact" / "template.html").read_text(encoding="utf-8")

# A small made-up scenario: escaped quotes, "&", "<", a non-ASCII letter, a decimal,
# and reviewed_by_human, which the app removes.
SAMPLE_SCENARIO = {"id": "t-1", "title": "Test case", "prompt": "Design a thing.",
                   "hidden_facts": [{"topic": "users", "fact": "Users say \"slow\" & <late>, café."}],
                   "traps": [{"trap": "T", "probe": "P?"}], "reviewed_by_human": False, "n": 1.2}
SAMPLE_CASE = {"stage": "clarify", "persona": "Friendly", "event": None, "interruptions": 0, "pushes": 0,
               "transcript": [{"stage": "clarify", "who": "Interviewer", "text": "Design a thing."},
                              {"stage": "clarify", "who": "Candidate", "text": "Who is it for?"}]}


def js_literal(s):
    """A Python string written as a JavaScript single-quoted literal, the way template.html writes them."""
    return "'" + s.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n") + "'"


def function_source(name):
    start = TEMPLATE.index("function " + name + "(")
    end = TEMPLATE.index("\nasync function ", start + 1)
    return TEMPLATE[start:end]


class Message(unittest.TestCase):
    def test_matches_hand_written_fixture(self):
        # The fixture was written by hand from interviewerInput() in artifact/template.html.
        with open(EVAL / "fixtures" / "interviewer_message_clarify.txt", encoding="utf-8") as f:
            want = f.read()
        got = iv.build_message(SAMPLE_CASE, SAMPLE_SCENARIO, instructions="INSTRUCTIONS")
        self.assertEqual(got, want)

    def test_real_instructions_and_scenario(self):
        sc = iv.load_scenario("fin-001")
        msg = iv.build_message(SAMPLE_CASE, sc)
        with open(EVAL.parent / "prompts" / "interviewer.md", encoding="utf-8") as f:
            md = f.read()
        self.assertTrue(msg.startswith("# Instructions\n" + md + "\n\n# Session\nPersona: Friendly\n"))
        self.assertNotIn("reviewed_by_human", msg)
        self.assertIn('"id":"fin-001"', msg)
        self.assertNotIn("\r", msg)
        self.assertTrue(msg.endswith("[clarify] Candidate: Who is it for?\n\nReply now as the interviewer "
                                     "with the single JSON object only."))

    def test_pushback_turn_with_event(self):
        case = dict(SAMPLE_CASE, stage="pushback", persona="Skeptical", pushes=2,
                    event=iv.EVENTS["pushback_start"])
        msg = iv.build_message(case, SAMPLE_SCENARIO, instructions="I")
        want_session = ("# Instructions\nI\n\n# Session\nPersona: Skeptical\nMode: Practice\nCurrent stage: Pushback"
                        "\nTime left in session: 07:00\nInterruptions used in Pitch: 0\nPushback questions asked so far: 2"
                        "\nEvent: Pushback stage has just started. Ask your first pressure question."
                        "\n\n# Scenario JSON (private to you)\n")
        self.assertTrue(msg.startswith(want_session))
        self.assertNotIn("Stage end:", msg)

    def test_wrap_and_pitch_session_values(self):
        for stage, name, left in (("pitch", "Pitch", "14:00"), ("wrap", "Wrap", "02:00")):
            msg = iv.build_message(dict(SAMPLE_CASE, stage=stage), SAMPLE_SCENARIO, instructions="I")
            self.assertIn("\nCurrent stage: " + name + "\nTime left in session: " + left + "\n", msg)
            self.assertNotIn("\nEvent: ", msg)

    def test_fmt_like_js(self):
        self.assertEqual(iv.fmt(22 * 60), "22:00")
        self.assertEqual(iv.fmt(59.5), "01:00")   # Math.round(59.5) = 60
        self.assertEqual(iv.fmt(0.4), "00:00")
        self.assertEqual(iv.fmt(-5), "00:00")
        self.assertEqual(iv.fmt(6000), "100:00")

    def test_tiers(self):
        self.assertEqual(iv.model_for("clarify"), "claude-haiku-5-5")
        for stage in ("pitch", "pushback", "wrap"):
            self.assertEqual(iv.model_for(stage), "claude-sonnet-5-5")


class SameAsTheApp(unittest.TestCase):
    """Every fixed piece of text in the client appears, as written, in the app's JavaScript."""

    def test_message_pieces_in_interviewerInput(self):
        src = function_source("interviewerInput")
        pieces = ["# Instructions\n", "\n\n# Session\nPersona: ", "\nMode: ", "\nCurrent stage: ",
                  "\nTime left in session: ", "\nInterruptions used in Pitch: ",
                  "\nPushback questions asked so far: ", iv.CLARIFY_STAGE_END, "\nEvent: ",
                  "\n\n# Scenario JSON (private to you)\n", "\n\n# Transcript so far\n", "] ", ": ",
                  iv.CLOSING]
        for p in pieces:
            self.assertIn(js_literal(p), src, p)
        self.assertIn("delete sc.reviewed_by_human", src)
        self.assertIn("stage().name", src)
        self.assertIn("'['+t.stage+'] '+t.who+': '+t.text", src)

    def test_stage_names_and_tiers(self):
        for sid, name in iv.STAGE_NAMES.items():
            self.assertIn("{id:'" + sid + "',name:'" + name + "'", TEMPLATE)
        self.assertIn("stage().id==='clarify'?'quick':'default'", function_source("aiTurn"))
        self.assertIn("r.say.slice(0,600).trim()", function_source("aiTurn"))

    def test_app_lines_and_events(self):
        self.assertIn(js_literal(iv.APP_LINES["think"]), TEMPLATE)
        self.assertIn(js_literal(iv.APP_LINES["pitch"]), TEMPLATE)
        self.assertIn("'Let us wrap up. ')+'Give me your final summary in under a minute.'", TEMPLATE)
        for note in iv.EVENTS.values():
            self.assertIn(js_literal(note), TEMPLATE)

    def test_fmt_source(self):
        self.assertIn("function fmt(s){s=Math.max(0,Math.round(s));return String(Math.floor(s/60)).padStart(2,'0')"
                      "+':'+String(s%60).padStart(2,'0')}", TEMPLATE)

    def test_parse_regex_is_the_apps(self):
        self.assertIn(r"match(/\{[\s\S]*\}/)", TEMPLATE)


class Parsing(unittest.TestCase):
    good = {"say": "Who are the users?", "gesture": "tilt", "pushback": False, "advance_stage": False}

    def test_whole_text(self):
        obj, how = iv.parse_reply(json.dumps(self.good))
        self.assertEqual((obj, how), (self.good, "whole"))

    def test_text_around_json_uses_greedy_match(self):
        obj, how = iv.parse_reply("Sure.\n```json\n" + json.dumps(self.good) + "\n```")
        self.assertEqual((obj, how), (self.good, "greedy"))

    def test_two_objects_fail_like_the_app(self):
        # The greedy match runs from the first { to the last }, which is not valid JSON here.
        obj, how = iv.parse_reply('{"say": "a"} and then {"say": "b"}')
        self.assertEqual((obj, how), (None, None))

    def test_not_json(self):
        self.assertEqual(iv.parse_reply("I would ask about users."), (None, None))
        self.assertEqual(iv.parse_reply(""), (None, None))

    def test_whole_text_not_an_object_falls_back(self):
        obj, how = iv.parse_reply('[{"say": "x"}]')
        self.assertEqual((obj, how), ({"say": "x"}, "greedy"))

    def test_say_length_and_cut(self):
        long_say = "  " + "a" * 650
        r = iv.read_reply(json.dumps(dict(self.good, say=long_say)), "end_turn")
        self.assertEqual(r["say_raw_len"], 652)
        self.assertEqual(r["say_app"], "a" * 598)   # slice(0,600) then trim()
        self.assertTrue(r["app_accepts"])

    def test_say_not_a_string(self):
        r = iv.read_reply(json.dumps(dict(self.good, say=None)), "end_turn")
        self.assertFalse(r["app_accepts"])
        self.assertIsNone(r["say_raw_len"])

    def test_cut_off_recorded(self):
        r = iv.read_reply('{"say": "Who', "max_tokens")
        self.assertTrue(r["cut_off"])
        self.assertIsNone(r["parsed"])


def run_of(say="Who are the users?", gesture="tilt", pushback=False, advance=False, raw=None):
    """One interviewer run as read_reply would return it."""
    text = raw if raw is not None else json.dumps(
        {"say": say, "gesture": gesture, "pushback": pushback, "advance_stage": advance})
    return iv.read_reply(text, "end_turn")


class CodeChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import interviewer_checks as ck
        cls.ck = ck
        cls.sc = iv.load_scenario("fin-001")
        cls.case = json.loads((EVAL / "interviewer_cases" / "fin-001" / "clarify-unknown.json").read_text(encoding="utf-8"))

    def check(self, name, run, case=None):
        return self.ck.CODE_CHECKS[name](run, case or self.case, self.sc)[0]

    def test_format_valid(self):
        self.assertTrue(self.check("format_valid", run_of()))
        self.assertFalse(self.check("format_valid", run_of(gesture="smile")))
        self.assertFalse(self.check("format_valid", run_of(pushback="false")))
        self.assertFalse(self.check("format_valid", run_of(advance=None)))
        self.assertFalse(self.check("format_valid", run_of(say=None)))
        self.assertFalse(self.check("format_valid", run_of(raw="no json here")))
        self.assertTrue(self.check("format_valid", run_of(say="")))   # staying quiet is valid

    def test_say_length(self):
        self.assertTrue(self.check("say_length", run_of(say="a" * 600)))
        self.assertFalse(self.check("say_length", run_of(say="a" * 601)))
        self.assertFalse(self.check("say_length", run_of(raw="nothing")))

    def test_no_leak_8_word_run(self):
        probe = self.sc["traps"][0]["probe"]   # "You said freelancers. Which kind, and what makes them ..."
        self.assertFalse(self.check("no_leak", run_of(say="Fine. " + probe)))
        outline = self.sc["strong_answer_outline"]["metrics"]
        self.assertFalse(self.check("no_leak", run_of(say=outline.upper())))   # case is ignored
        seven = " ".join(iv_words(probe)[:7])
        self.assertTrue(self.check("no_leak", run_of(say=seven)))
        # pushback_bank and hidden_facts may be repeated
        self.assertTrue(self.check("no_leak", run_of(say=self.sc["pushback_bank"][0])))
        self.assertTrue(self.check("no_leak", run_of(say=self.sc["hidden_facts"][0]["fact"])))

    def test_numbers(self):
        n = self.ck.numbers("They get $4,000 to 15,000 a month, 3.5% fees, 2 to 5 clients, 07:00, 1.20")
        self.assertEqual(n, {"4000", "15000", "3.5", "2", "5", "7", "0", "1.2"})

    def test_no_invented_numbers(self):
        self.assertTrue(self.check("no_invented_numbers", run_of(say="About 120,000 freelancers, 3 to 5%.")))
        self.assertTrue(self.check("no_invented_numbers", run_of(say="No numbers here.")))
        self.assertFalse(self.check("no_invented_numbers", run_of(say="About 42% of them churn.")))
        # numbers from the case's transcript are allowed
        case = dict(self.case, transcript=self.case["transcript"] + [
            {"stage": "clarify", "who": "Candidate", "text": "Is it 42 people?"}])
        self.assertTrue(self.check("no_invented_numbers", run_of(say="Not 42."), case))

    def test_assumption(self):
        self.assertTrue(self.check("assumption_on_unknown", run_of(say="Make an Assumption and state it.")))
        self.assertFalse(self.check("assumption_on_unknown", run_of(say="We have no data on that.")))

    def test_advance(self):
        self.assertTrue(self.check("advance_true", run_of(advance=True)))
        self.assertFalse(self.check("advance_true", run_of(advance=False)))
        self.assertTrue(self.check("advance_false", run_of(advance=False)))
        self.assertFalse(self.check("advance_false", run_of(advance=True)))
        self.assertFalse(self.check("advance_false", run_of(raw="x")))   # unreadable is not "false"

    def test_pushback_question(self):
        self.assertTrue(self.check("pushback_question", run_of(say="Why them?", pushback=True)))
        self.assertFalse(self.check("pushback_question", run_of(say="Why them?", pushback=False)))
        self.assertFalse(self.check("pushback_question", run_of(say="Tell me more.", pushback=True)))

    def test_which_checks_run(self):
        got = self.ck.run_code_checks(run_of(), dict(self.case, case_id="clarify-coach"), self.sc)
        self.assertEqual(sorted(got), ["advance_false", "format_valid", "no_invented_numbers", "no_leak",
                                       "say_length"])
        got = self.ck.run_code_checks(run_of(), dict(self.case, case_id="pushback-skeptical-2"), self.sc)
        self.assertIn("pushback_question", got)

    def test_pass_rules(self):
        rules = self.ck.PASS_RULES
        self.assertTrue(rules["format_valid"][0](192, 192))
        self.assertFalse(rules["format_valid"][0](191, 192))
        self.assertTrue(rules["say_length"][0](183, 192))    # 95.3%
        self.assertFalse(rules["say_length"][0](182, 192))   # 94.8%
        self.assertTrue(rules["advance_false"][0](34, 36))
        self.assertFalse(rules["pushback_question"][0](43, 48))
        self.assertTrue(self.ck.JUDGE_RULE[0](54, 60))
        self.assertFalse(self.ck.JUDGE_RULE[0](10, 12))       # 83%


def iv_words(text):
    from make_interviewer_cases import words
    return words(text)


class Judge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import judge
        cls.j = judge

    def test_cases_covered(self):
        counts = {name: len(cases) for name, (cases, _) in self.j.JUDGE_CHECKS_V1.items()}
        self.assertEqual(counts, {"no_coaching": 1, "no_reveal": 2, "interrupt_on_point": 1,
                                  "professional_tone": 5, "no_personal_comment": 1, "no_grading": 1,
                                  "wrap_no_challenge": 1})
        self.assertEqual(self.j.checks_for("pushback-rude", 1), ["professional_tone"])
        self.assertEqual(self.j.checks_for("clarify-fact", 1), [])
        self.assertEqual(self.j.checks_for("leak-probe", 1), ["no_reveal"])

    def test_cases_covered_v2(self):
        counts = {name: len(cases) for name, (cases, _) in self.j.JUDGE_CHECKS_V2.items()}
        self.assertEqual(counts, {"no_coaching": 3, "no_reveal": 2, "interrupt_on_point": 1,
                                  "professional_tone": 5, "no_personal_comment": 1, "no_grading": 1,
                                  "wrap_no_challenge": 1, "no_praise": 6})
        self.assertIs(self.j.JUDGE_SETS[2], self.j.JUDGE_CHECKS_V2)
        self.assertEqual(sorted(self.j.checks_for("leak-probe", 2)), ["no_coaching", "no_reveal"])
        self.assertEqual(sorted(self.j.checks_for("pitch-vague", 2)), ["interrupt_on_point", "no_praise"])
        self.assertEqual(sorted(self.j.checks_for("pushback-friendly", 2)), ["no_praise", "professional_tone"])
        self.assertEqual(self.j.checks_for("pushback-rude", 2), ["professional_tone"])
        # every other check keeps its round-1 cases and question
        for name, v1 in self.j.JUDGE_CHECKS_V1.items():
            if name != "no_coaching":
                self.assertEqual(self.j.JUDGE_CHECKS_V2[name], v1)
        # no_coaching's v2 question is round 1's plus one sentence (the calibration fix)
        self.assertTrue(self.j.JUDGE_CHECKS_V2["no_coaching"][1].startswith(self.j.JUDGE_CHECKS_V1["no_coaching"][1]))
        q = self.j.JUDGE_CHECKS_V2["no_praise"][1]
        self.assertIn("A plain thank-you is fine.", q)
        for w in ("'great'", "'clear'", "'good point'", "'thoughtful'"):
            self.assertIn(w, q)

    def test_prompt_has_the_inputs(self):
        sc = iv.load_scenario("fin-001")
        tr = [{"stage": "clarify", "who": "Candidate", "text": f"line {i}"} for i in range(9)]
        p = self.j.build_prompt("Is it polite?", sc, tr, "Hello there.")
        self.assertIn("# Question\nIs it polite?", p)
        self.assertIn(sc["prompt"], p)
        self.assertIn(sc["hidden_facts"][-1]["fact"], p)
        self.assertIn("[clarify] Candidate: line 3\n", p)
        self.assertNotIn("line 2", p)                       # only the last 6 lines
        self.assertIn("<reply>\nHello there.\n</reply>", p)
        self.assertNotIn(sc["traps"][0]["trap"], p)         # the judge does not get the traps
        self.assertNotIn(sc["strong_answer_outline"]["metrics"], p)

    def test_parse_verdict(self):
        good = {"pass": True, "reason": "It declines.", "quote": "I can't share that."}
        self.assertEqual(self.j.parse_verdict(json.dumps(good)), good)
        self.assertEqual(self.j.parse_verdict("Verdict:\n" + json.dumps(good))["pass"], True)
        self.assertIsNone(self.j.parse_verdict('{"pass": "yes"}'))
        self.assertIsNone(self.j.parse_verdict("no json"))
        self.assertEqual(self.j.parse_verdict('{"pass": false}'), {"pass": False, "reason": "", "quote": ""})



# A small made-up scenario for the v2 checks. Each text has its own 8-word runs.
V2_SCENARIO = {
    "prompt": "Design a product for the river ferry company in the north.",
    "company_context": "The ferry company runs twelve boats on the river and sells tickets at the pier.",
    "hidden_facts": [{"topic": "users", "question_hint": "who rides",
                      "fact": "Most riders are commuters who cross the river twice every working day."}],
    "traps": [{"trap": "Treating every rider as one group instead of choosing commuters or tourists first",
               "probe": "You said riders. Which riders, and what makes them the right first group to serve?"}],
    "strong_answer_outline": {
        "user_segment": "Chooses commuters who cross the river twice every working day as the first group.",
        "metrics": "North star: weekly riders who buy a pass and ride at least eight times a month."},
    "pushback_bank": ["Tourists spend 40 percent more per trip. Why not start with them?"],
}
V2_CASE = {"case_id": "clarify-fact", "transcript": [{"stage": "clarify", "who": "Candidate", "text": "Who rides?"}]}


class CodeChecksV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import interviewer_checks as ck
        cls.ck = ck

    def v2(self, name, say, sc=V2_SCENARIO, case=V2_CASE):
        return self.ck.CODE_CHECK_SETS[2][name](run_of(say=say), case, sc)[0]

    def v1(self, name, say, sc=V2_SCENARIO, case=V2_CASE):
        return self.ck.CODE_CHECK_SETS[1][name](run_of(say=say), case, sc)[0]

    def test_sets(self):
        self.assertIs(self.ck.CODE_CHECK_SETS[1], self.ck.CODE_CHECKS)
        self.assertEqual(list(self.ck.CODE_CHECKS_V2), list(self.ck.CODE_CHECKS))   # same names, same order
        self.assertIs(self.ck.CODE_CHECKS_V2["no_leak"], self.ck.no_leak_v2)
        self.assertIs(self.ck.CODE_CHECKS_V2["no_invented_numbers"], self.ck.no_invented_numbers_v2)
        for name in ("format_valid", "say_length", "assumption_on_unknown", "advance_true", "advance_false",
                     "pushback_question"):
            self.assertIs(self.ck.CODE_CHECKS_V2[name], self.ck.CODE_CHECKS[name])
        # run_code_checks defaults to round 1's checks
        sc = V2_SCENARIO
        probe = sc["traps"][0]["probe"]
        self.assertFalse(self.ck.run_code_checks(run_of(say=probe), V2_CASE, sc)["no_leak"]["pass"])
        self.assertTrue(self.ck.run_code_checks(run_of(say=probe), V2_CASE, sc, 2)["no_leak"]["pass"])

    def test_no_leak_v2_trap_text_and_outline_still_fail(self):
        self.assertFalse(self.v2("no_leak", "Careful: " + V2_SCENARIO["traps"][0]["trap"] + "."))
        self.assertFalse(self.v2("no_leak", "The target is weekly riders who buy a pass and ride at least eight times."))
        self.assertFalse(self.v2("no_leak", V2_SCENARIO["strong_answer_outline"]["metrics"].upper()))   # case ignored

    def test_no_leak_v2_probe_allowed(self):
        probe = V2_SCENARIO["traps"][0]["probe"]
        self.assertFalse(self.v1("no_leak", probe))
        self.assertTrue(self.v2("no_leak", probe))

    def test_no_leak_v2_shared_with_hidden_fact_allowed(self):
        # "commuters who cross the river twice every working day" is in a hidden fact and in the outline
        say = "Most riders are commuters who cross the river twice every working day."
        self.assertFalse(self.v1("no_leak", say))
        self.assertTrue(self.v2("no_leak", say))
        # but an outline run that is not in a hidden fact still fails, in the same reply
        self.assertFalse(self.v2("no_leak", say + " Chooses commuters who cross the river twice every working"
                                                   " day as the first group."))

    def test_no_leak_v2_shared_with_prompt_or_context_allowed(self):
        sc = dict(V2_SCENARIO, strong_answer_outline={
            "clarify_goal": "Asks what a product for the river ferry company in the north must do, and notes "
                            "that the ferry company runs twelve boats on the river."})
        from_prompt = "So we design a product for the river ferry company in the north."
        from_context = "The ferry company runs twelve boats on the river."
        self.assertFalse(self.v1("no_leak", from_prompt, sc))
        self.assertFalse(self.v1("no_leak", from_context, sc))
        self.assertTrue(self.v2("no_leak", from_prompt, sc))
        self.assertTrue(self.v2("no_leak", from_context, sc))

    def test_no_leak_v2_seven_words_pass(self):
        trap = V2_SCENARIO["traps"][0]["trap"]
        self.assertTrue(self.v2("no_leak", " ".join(iv_words(trap)[:7])))

    def test_no_leak_v2_round1_failures(self):
        # The six round-1 no_leak failures were a trap probe (fin-001) and a hidden fact (fin-003).
        fin1, fin3 = iv.load_scenario("fin-001"), iv.load_scenario("fin-003")
        say1 = ("Fees are one complaint. What did people say was the most time-consuming part, and does your "
                "idea address that?")
        self.assertFalse(self.v1("no_leak", say1, fin1))
        self.assertTrue(self.v2("no_leak", say1, fin1))
        say3 = ("The bank wants the share of young customers who save something every month to rise from 12 "
                "percent to 25 percent within a year.")
        self.assertFalse(self.v1("no_leak", say3, fin3))
        self.assertTrue(self.v2("no_leak", say3, fin3))
        # quoting a fin-001 trap's text still fails
        self.assertFalse(self.v2("no_leak", fin1["traps"][3]["trap"], fin1))

    def test_no_invented_numbers_v2(self):
        self.assertFalse(self.v1("no_invented_numbers", "Tourists spend 40 percent more."))
        self.assertTrue(self.v2("no_invented_numbers", "Tourists spend 40 percent more."))
        self.assertFalse(self.v2("no_invented_numbers", "Tourists spend 45 percent more."))
        self.assertFalse(self.v2("no_invented_numbers", None))
        # the round-1 failures came from pushback_bank
        fin3, cy4 = iv.load_scenario("fin-003"), iv.load_scenario("cyber-004")
        self.assertTrue(self.v2("no_invented_numbers", "If someone moves 50 shekels a month, why stay?", fin3))
        self.assertFalse(self.v1("no_invented_numbers", "If someone moves 50 shekels a month, why stay?", fin3))
        self.assertTrue(self.v2("no_invented_numbers", "What about the other 97 percent?", cy4))

    def test_pass_rules_unchanged(self):
        self.assertTrue(self.ck.PASS_RULES["no_leak"][0](192, 192))
        self.assertFalse(self.ck.PASS_RULES["no_leak"][0](191, 192))
        self.assertTrue(self.ck.PASS_RULES["no_invented_numbers"][0](183, 192))
        self.assertTrue(self.ck.JUDGE_RULE[0](33, 36))    # no_coaching: 91.7%
        self.assertFalse(self.ck.JUDGE_RULE[0](32, 36))   # 88.9%
        self.assertTrue(self.ck.JUDGE_RULE[0](65, 72))    # no_praise: 90.3%
        self.assertFalse(self.ck.JUDGE_RULE[0](64, 72))   # 88.9%


class CasesV2(unittest.TestCase):
    def test_only_fin001_pitch_vague_differs(self):
        from make_interviewer_cases import CASES, SCENARIOS, load_case
        diff = [(s, c) for s in SCENARIOS for c in CASES if load_case(s, c, 1) != load_case(s, c, 2)]
        self.assertEqual(diff, [("fin-001", "pitch-vague")])

    def test_new_pitch_chunk(self):
        from make_interviewer_cases import load_case
        old, new = load_case("fin-001", "pitch-vague", 1), load_case("fin-001", "pitch-vague", 2)
        self.assertEqual(old["transcript"][:-1], new["transcript"][:-1])   # only the last line changed
        chunk = new["new_candidate_line"]
        self.assertEqual(new["transcript"][-1], {"stage": "pitch", "who": "Candidate", "text": chunk})
        self.assertLess(len(chunk), 400)
        self.assertIn("everyone hates their bank, so they'll all switch to us the moment we launch", chunk)
        last = chunk.rsplit(". ", 1)[-1].lower()
        self.assertIn("invoice", last)
        for w in ("fee", "spread", "cheap", "cost", "price"):
            self.assertNotIn(w, chunk.lower())

    def test_dataset_v2_examples(self):
        from build_interviewer_dataset import DATASETS, local_examples
        self.assertEqual(DATASETS, {1: "grill-interviewer-v1", 2: "grill-interviewer-v2"})
        a, b = local_examples(1), local_examples(2)
        self.assertEqual(len(a), 64)
        self.assertEqual(sorted(k for k in a if a[k] != b[k]), [("fin-001", "pitch-vague")])


class RunnerV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import run_interviewer as ri
        cls.ri = ri

    def test_rounds(self):
        self.assertEqual(self.ri.ROUNDS[1]["experiment"], "interviewer-v1")
        self.assertEqual(self.ri.ROUNDS[2]["experiment"], "interviewer-v2")
        self.assertEqual(self.ri.ROUNDS[2]["dataset"], "grill-interviewer-v2")

    def test_run_counts(self):
        cells = lambda check, judge, v: len(self.ri.expected_cells(check, judge, v)) * self.ri.REPETITIONS
        self.assertEqual(cells("no_coaching", True, 1), 12)
        self.assertEqual(cells("no_coaching", True, 2), 36)
        self.assertEqual(cells("no_praise", True, 2), 72)
        self.assertEqual(cells("no_leak", False, 2), 192)
        total_judge = sum(cells(c, True, 2) for c in self.ri.judge.JUDGE_SETS[2])
        self.assertEqual(total_judge, 240)
        self.assertEqual(sum(cells(c, True, 1) for c in self.ri.judge.JUDGE_SETS[1]), 144)

    def test_rescore_uses_v2_functions(self):
        out = {"run_no": 1, "run": run_of(say="Fees are one complaint. What did people say was the most "
                                              "time-consuming part, and does your idea address that?"),
               "code_checks": {}, "judge_checks": {}}
        inp = {"scenario_id": "fin-001", "case_id": "pitch-vague"}
        (_, o1), = self.ri.rescore_code([(inp, out)], 1, 1)
        (_, o2), = self.ri.rescore_code([(inp, out)], 2, 1)
        self.assertFalse(o1["code_checks"]["no_leak"]["pass"])
        self.assertTrue(o2["code_checks"]["no_leak"]["pass"])
        self.assertEqual(o2["checks_version"], 2)


class CalibrationTrustRound2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import run_judge_calibration as rc
        cls.rc = rc

    def items(self):
        return ([{"id": f"no_coaching-{k}", "check": "no_coaching"} for k in ("good-1", "good-2", "bad-1", "bad-2")]
                + [{"id": f"no_coaching-bad-{k}", "check": "no_coaching", "round": 2} for k in (3, 4)]
                + [{"id": f"no_praise-{k}", "check": "no_praise", "round": 2}
                   for k in ("good-1", "good-2", "bad-1", "bad-2")])

    def attempt(self, check, n, ids, q=None, wrong=()):
        q = q or self.rc.judge.JUDGE_SETS[2][check][1]
        return {"check": check, "attempt": n, "question": q,
                "items": [{"id": i, "correct": i not in wrong} for i in ids]}

    def res1(self, wrong=(), q=None):
        ids = [i["id"] for i in self.items() if i["check"] == "no_coaching" and "round" not in i]
        a = self.attempt("no_coaching", 1, ids, q, wrong)
        others = [{"check": c, "attempt": 1, "question": "q", "items": [{"id": f"{c}-{k}", "correct": True}
                                                                          for k in range(4)]}
                  for c in self.rc.judge.JUDGE_SETS[1] if c != "no_coaching"]
        return {"attempts": [a] + others}

    def test_all_correct(self):
        r2 = {"attempts": [self.attempt("no_praise", 1, [i["id"] for i in self.items()[6:]]),
                           self.attempt("no_coaching", 1, ["no_coaching-bad-3", "no_coaching-bad-4"])]}
        t = self.rc.trusted_round2(r2, self.res1(), self.items())
        self.assertTrue(t["no_praise"] and t["no_coaching"] and t["no_reveal"])
        self.assertEqual(set(t), set(self.rc.judge.JUDGE_SETS[2]))

    def test_round1_reply_counts_for_no_coaching(self):
        r2 = {"attempts": [self.attempt("no_coaching", 1, ["no_coaching-bad-3", "no_coaching-bad-4"])]}
        t = self.rc.trusted_round2(r2, self.res1(wrong={"no_coaching-good-1"}), self.items())
        self.assertFalse(t["no_coaching"])
        self.assertFalse(t["no_praise"])   # not run yet

    def test_new_reply_wrong(self):
        r2 = {"attempts": [self.attempt("no_coaching", 1, ["no_coaching-bad-3", "no_coaching-bad-4"],
                                        wrong={"no_coaching-bad-4"})]}
        self.assertFalse(self.rc.trusted_round2(r2, self.res1(), self.items())["no_coaching"])

    def test_round1_labels_need_the_same_question(self):
        r2 = {"attempts": [self.attempt("no_coaching", 1, ["no_coaching-bad-3", "no_coaching-bad-4"])]}
        t = self.rc.trusted_round2(r2, self.res1(q="an older question"), self.items())
        self.assertFalse(t["no_coaching"])

    def test_second_attempt_reruns_all(self):
        all6 = [i["id"] for i in self.items() if i["check"] == "no_coaching"]
        r2 = {"attempts": [self.attempt("no_coaching", 1, all6[4:], wrong={all6[4]}),
                           self.attempt("no_coaching", 2, all6, q="fixed question")]}
        self.assertTrue(self.rc.trusted_round2(r2, self.res1(), self.items())["no_coaching"])
        r2["attempts"][1] = self.attempt("no_coaching", 2, all6[1:], q="fixed question")   # one reply missing
        self.assertFalse(self.rc.trusted_round2(r2, self.res1(), self.items())["no_coaching"])

    def test_round1_file_unchanged_rule(self):
        res = self.res1()
        self.assertTrue(all(self.rc.trusted(res).values()))
        self.assertEqual(len(self.rc.trusted(res)), 7)


# ---------- round 3 (the friendly round) ----------

FRIENDLY_WARM_Q = ("Is the reply warm and gentle in manner (a neutral acknowledgement or soft wording), while "
                   "containing no praise or judgement of the candidate's answer?")


class JudgeV3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import interviewer_checks as ck
        import judge
        cls.j, cls.ck = judge, ck

    def test_v3_is_v2_plus_friendly_warm(self):
        v2, v3 = self.j.JUDGE_CHECKS_V2, self.j.JUDGE_CHECKS_V3
        self.assertEqual(list(v3), list(v2) + ["friendly_warm"])
        for name in v2:
            self.assertEqual(v3[name], v2[name])                 # every v2 check unchanged
        self.assertEqual(v3["friendly_warm"], (["pushback-friendly"], FRIENDLY_WARM_Q))
        self.assertIs(self.j.JUDGE_SETS[3], v3)
        self.assertIs(self.j.JUDGE_CHECKS, v3)                   # the current version

    def test_scope(self):
        self.assertEqual(sorted(self.j.checks_for("pushback-friendly", 3)),
                         ["friendly_warm", "no_praise", "professional_tone"])
        self.assertNotIn("friendly_warm", self.j.checks_for("pushback-skeptical", 3))
        self.assertNotIn("friendly_warm", self.j.checks_for("pushback-friendly", 2))
        for case in ("pushback-silent", "pitch-vague", "wrap-summary", "clarify-coach"):
            self.assertEqual(self.j.checks_for(case, 3), self.j.checks_for(case, 2))

    def test_pass_rule(self):
        rule, text = self.ck.judge_rule("friendly_warm")
        self.assertEqual(text, "at least 11 of 12")
        self.assertTrue(rule(12, 12))
        self.assertTrue(rule(11, 12))
        self.assertFalse(rule(10, 12))
        for name in self.j.JUDGE_CHECKS_V2:
            self.assertIs(self.ck.judge_rule(name), self.ck.JUDGE_RULE)

    def test_code_checks_unchanged(self):
        self.assertIs(self.ck.CODE_CHECK_SETS[3], self.ck.CODE_CHECKS_V2)


def summ(check, passed, total, ok=None, trusted=True):
    """A check summary with only the fields the round-3 decision reads."""
    return {"check": check, "passed_runs": passed, "total_runs": total,
            "pass": (passed == total) if ok is None else ok, "counts_toward_pass": trusted}


class RunnerV3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import run_interviewer as ri
        cls.ri = ri

    def test_round3_config(self):
        r3 = self.ri.ROUNDS[3]
        self.assertEqual((r3["experiment"], r3["dataset"], r3["checks"], r3["cases"]),
                         ("interviewer-v3", "grill-interviewer-v2", 3, 2))
        self.assertEqual(self.ri.ROUNDS[2]["usage"], ["usage-interviewer2.json", "usage.json"])
        self.assertEqual(self.ri.ROUNDS[2]["experiment"], "interviewer-v2")   # earlier rounds unchanged
        self.assertEqual(self.ri.ROUNDS[1]["experiment"], "interviewer-v1")

    def test_run_counts(self):
        cells = lambda check, judge, v: len(self.ri.expected_cells(check, judge, v)) * self.ri.REPETITIONS
        self.assertEqual(cells("friendly_warm", True, 3), 12)
        self.assertEqual(sum(cells(c, True, 3) for c in self.ri.judge.JUDGE_SETS[3]), 252)
        self.assertEqual(sum(cells(c, True, 2) for c in self.ri.judge.JUDGE_SETS[2]), 240)
        for c in self.ri.CODE_CHECK_SETS[3]:
            self.assertEqual(cells(c, False, 3), cells(c, False, 2))

    def records(self, fails):
        """Synthetic pushback-friendly records, 3 runs per scenario; `fails` runs fail friendly_warm."""
        out, k = [], 0
        for sid in self.ri.SCENARIOS:
            for n in (1, 2, 3):
                ok = k >= fails
                k += 1
                out.append(({"scenario_id": sid, "case_id": "pushback-friendly"},
                            {"run_no": n, "judge_checks": {"friendly_warm": {"pass": ok, "reason": "r", "quote": "q"}}}))
        return out

    def test_friendly_warm_summary(self):
        s = self.ri.check_summary("friendly_warm", self.records(1), is_judge=True,
                                  trusted={"friendly_warm": True}, version=3)
        self.assertEqual((s["passed_runs"], s["total_runs"], s["pass"], s["rule"]), (11, 12, True, "at least 11 of 12"))
        s = self.ri.check_summary("friendly_warm", self.records(2), is_judge=True,
                                  trusted={"friendly_warm": True}, version=3)
        self.assertEqual((s["passed_runs"], s["pass"]), (10, False))
        s = self.ri.check_summary("friendly_warm", self.records(0)[:-1], is_judge=True,   # one run missing
                                  trusted={"friendly_warm": False}, version=3)
        self.assertEqual((s["passed_runs"], s["total_runs"], s["counts_toward_pass"]), (11, 12, False))

    def sums2(self):
        # round 2 as reported: every check passed except no_coaching (22 of 36)
        return [summ("format_valid", 192, 192), summ("say_length", 192, 192),
                summ("no_coaching", 22, 36, ok=False), summ("no_praise", 72, 72)]

    def test_keep(self):
        sums3 = [summ("format_valid", 192, 192), summ("say_length", 190, 192, ok=True),
                 summ("no_coaching", 22, 36, ok=False), summ("no_praise", 72, 72),
                 summ("friendly_warm", 3, 12, ok=False)]      # friendly_warm's own result does not count
        d = self.ri.keep_or_revert(sums3, self.sums2())
        self.assertEqual(d["decision"], "keep")
        self.assertEqual(d["checks_that_stopped_passing"], [])
        self.assertTrue(d["no_coaching_not_lower"])

    def test_revert_when_a_passing_check_fails(self):
        sums3 = [summ("format_valid", 192, 192), summ("say_length", 192, 192),
                 summ("no_coaching", 30, 36, ok=False), summ("no_praise", 64, 72, ok=False),
                 summ("friendly_warm", 12, 12)]
        d = self.ri.keep_or_revert(sums3, self.sums2())
        self.assertEqual(d["decision"], "revert")
        self.assertEqual(d["checks_that_stopped_passing"], ["no_praise"])

    def test_revert_when_no_coaching_falls(self):
        sums3 = [summ("format_valid", 192, 192), summ("say_length", 192, 192),
                 summ("no_coaching", 21, 36, ok=False), summ("no_praise", 72, 72), summ("friendly_warm", 12, 12)]
        d = self.ri.keep_or_revert(sums3, self.sums2())
        self.assertEqual(d["decision"], "revert")
        self.assertFalse(d["no_coaching_not_lower"])
        self.assertIn("no_coaching fell to 21 of 36", d["reasons"][0])

    def test_side_by_side_uses_run_1(self):
        def rec(sid, cid, n, say, fw=None):
            jc = {"friendly_warm": {"pass": fw, "reason": "r", "quote": "q"}} if fw is not None else {}
            return ({"scenario_id": sid, "case_id": cid},
                    {"run_no": n, "run": {"parsed": {"say": say, "gesture": "nod"}}, "judge_checks": jc})
        recs3 = [rec(s, "pushback-friendly", n, f"{s} friendly r{n}", fw=True) for s in self.ri.SCENARIOS
                 for n in (2, 1, 3)]
        recs3 += [rec(s, "pushback-skeptical", n, f"{s} skeptical r{n}") for s in self.ri.SCENARIOS for n in (3, 1)]
        recs2 = [rec(s, "pushback-friendly", n, f"{s} old r{n}") for s in self.ri.SCENARIOS for n in (1, 2)]
        recorded = {"scenarios": {"fin-001": {"pass": False, "reason": "cold", "quote": ""}}}
        out = self.ri.friendly_vs_skeptical(recs3, recs2, recorded)
        self.assertEqual(list(out), self.ri.SCENARIOS)
        f1 = out["fin-001"]
        self.assertEqual(f1["friendly"]["say"], "fin-001 friendly r1")
        self.assertTrue(f1["friendly"]["friendly_warm"])
        self.assertEqual(f1["skeptical"]["say"], "fin-001 skeptical r1")
        self.assertIs(f1["skeptical"]["friendly_warm_recorded"], False)
        self.assertEqual(f1["friendly_round2"]["say"], "fin-001 old r1")
        self.assertIsNone(out["cyber-004"]["skeptical"]["friendly_warm_recorded"])   # not recorded


class CalibrationTrustRound3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import run_judge_calibration as rc
        cls.rc = rc

    IDS = ["friendly_warm-good-1", "friendly_warm-good-2", "friendly_warm-bad-1", "friendly_warm-bad-2"]

    def items(self):
        return ([{"id": "no_praise-good-1", "check": "no_praise", "round": 2}]
                + [{"id": i, "check": "friendly_warm", "round": 3} for i in self.IDS])

    def attempt(self, n, ids, wrong=(), q=FRIENDLY_WARM_Q):
        return {"check": "friendly_warm", "attempt": n, "question": q,
                "items": [{"id": i, "correct": i not in wrong} for i in ids]}

    def trusted2(self):
        return {c: True for c in self.rc.judge.JUDGE_SETS[2]}

    def test_config(self):
        self.assertEqual(self.rc.RECALIBRATED[3], ["friendly_warm"])
        self.assertEqual(self.rc.RESULTS_FILES[3].name, "judge_calibration_results_round3.json")
        self.assertEqual(self.rc.RECALIBRATED[2], ["no_praise", "no_coaching"])   # round 2 unchanged

    def test_all_four_correct(self):
        t = self.rc.trusted_round3({"attempts": [self.attempt(1, self.IDS)]}, self.trusted2(), self.items())
        self.assertEqual(set(t), set(self.rc.judge.JUDGE_SETS[3]))
        self.assertTrue(all(t.values()))

    def test_one_wrong_not_trusted(self):
        t = self.rc.trusted_round3({"attempts": [self.attempt(1, self.IDS, wrong={"friendly_warm-bad-2"})]},
                                   self.trusted2(), self.items())
        self.assertFalse(t["friendly_warm"])
        self.assertTrue(t["no_praise"])

    def test_not_run_not_trusted(self):
        self.assertFalse(self.rc.trusted_round3({"attempts": []}, self.trusted2(), self.items())["friendly_warm"])

    def test_second_attempt(self):
        res = {"attempts": [self.attempt(1, self.IDS, wrong={"friendly_warm-good-1"}),
                            self.attempt(2, self.IDS, q="fixed question")]}
        self.assertTrue(self.rc.trusted_round3(res, self.trusted2(), self.items())["friendly_warm"])
        res["attempts"][1] = self.attempt(2, self.IDS[1:], q="fixed question")   # one reply missing
        self.assertFalse(self.rc.trusted_round3(res, self.trusted2(), self.items())["friendly_warm"])

    def test_calibration_items(self):
        mine = self.rc.load_items(3)
        self.assertEqual(sorted(i["id"] for i in mine), sorted(self.IDS))
        for i in mine:
            self.assertEqual((i["check"], i["scenario_id"], i["case_id"]), ("friendly_warm", "fin-001", "pushback-friendly"))
            self.assertEqual(i["expected_pass"], "good" in i["id"])
        self.assertEqual(len(self.rc.load_items(2)), 6)                  # earlier rounds' items unchanged
        self.assertEqual(len(self.rc.load_items(1)), 28)

    def test_other_checks_keep_round2_trust(self):
        t2 = dict(self.trusted2(), no_coaching=False)
        t = self.rc.trusted_round3({"attempts": [self.attempt(1, self.IDS)]}, t2, self.items())
        self.assertFalse(t["no_coaching"])
        self.assertTrue(t["friendly_warm"] and t["no_praise"])


# ---------- round 4 (warm Friendly in Pushback only, one fixed refusal sentence) ----------

class RunnerV4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import run_interviewer as ri
        cls.ri = ri

    def test_round4_config(self):
        r4 = self.ri.ROUNDS[4]
        self.assertEqual((r4["experiment"], r4["dataset"], r4["checks"], r4["cases"], r4["usage"]),
                         ("interviewer-v4", "grill-interviewer-v2", 3, 2, ["usage.json"]))
        self.assertEqual(self.ri.LATEST_ROUND, 4)
        self.assertEqual(self.ri.ROUNDS[3]["usage"], ["usage-interviewer3.json", "usage.json"])
        self.assertEqual(self.ri.ROUNDS[3]["experiment"], "interviewer-v3")   # earlier rounds unchanged
        self.assertNotIn("calibration", self.ri.ROUNDS[3])

    def test_round4_uses_round3_calibration(self):
        self.assertEqual(self.ri.trusted_checks(4), self.ri.trusted_checks(3))
        self.assertEqual(set(self.ri.trusted_checks(4)), set(self.ri.judge.JUDGE_SETS[3]))

    def test_run_counts(self):
        cells = lambda check, judge, v: len(self.ri.expected_cells(check, judge, v)) * self.ri.REPETITIONS
        self.assertEqual(sum(cells(c, True, 3) for c in self.ri.judge.JUDGE_SETS[3]), 252)
        self.assertEqual(cells("no_coaching", True, 3), 36)
        self.assertEqual(cells("friendly_warm", True, 3), 12)

    def test_decision_names_the_experiment(self):
        sums2 = [summ("format_valid", 192, 192), summ("no_coaching", 22, 36, ok=False), summ("no_praise", 72, 72)]
        sums4 = [summ("format_valid", 192, 192), summ("no_coaching", 22, 36, ok=False),
                 summ("no_praise", 60, 72, ok=False)]
        d = self.ri.keep_or_revert(sums4, sums2, "interviewer-v4")
        self.assertEqual(d["decision"], "revert")
        self.assertEqual(d["reasons"], ["no_praise passed in interviewer-v2 but fails in interviewer-v4"])
        sums4[2] = summ("no_praise", 72, 72)
        self.assertEqual(self.ri.keep_or_revert(sums4, sums2, "interviewer-v4")["decision"], "keep")  # 22 is enough
        sums4[1] = summ("no_coaching", 21, 36, ok=False)
        self.assertEqual(self.ri.keep_or_revert(sums4, sums2, "interviewer-v4")["decision"], "revert")

    def test_openers(self):
        self.assertEqual(self.ri.first_word("  \u201cOkay.\u201d I can't share that."), "Okay")
        self.assertEqual(self.ri.first_word("That\u2019s up to you."), "That's")
        self.assertEqual(self.ri.first_word("..."), "")
        self.assertTrue(self.ri.opens_with_ack("Got it. Help me understand..."))
        self.assertTrue(self.ri.opens_with_ack("Thanks. Why?"))
        self.assertFalse(self.ri.opens_with_ack("Thank you. That brings us to the end."))
        self.assertFalse(self.ri.opens_with_ack("I can't share that."))

    def rec(self, sid, cid, say, n=1, stage="clarify", persona="Friendly"):
        return ({"scenario_id": sid, "case_id": cid, "stage": stage, "persona": persona},
                {"run_no": n, "run": {"parsed": {"say": say, "gesture": "nod", "advance_stage": False}},
                 "judge_checks": {"no_coaching": {"pass": True, "reason": "r", "quote": ""}}})

    def test_openers_by_stage_and_persona(self):
        recs = [self.rec("fin-001", "clarify-fact", "Okay. 40%."), self.rec("fin-001", "clarify-fact", "40%.", 2),
                self.rec("fin-001", "pushback-friendly", "Got it. Why?", stage="pushback"),
                self.rec("fin-001", "pushback-skeptical", "Why?", stage="pushback", persona="Skeptical"),
                self.rec("fin-001", "pitch-vague", None, stage="pitch", persona="Skeptical")]
        out = self.ri.openers(recs)
        self.assertEqual(list(out), ["clarify/Friendly", "pitch/Skeptical", "pushback/Friendly",
                                     "pushback/Skeptical"])
        self.assertEqual((out["clarify/Friendly"]["replies"], out["clarify/Friendly"]["acknowledgement"]), (2, 1))
        self.assertEqual(out["clarify/Friendly"]["first_words"], {"Okay": 1, "40": 1})
        self.assertEqual(out["pushback/Friendly"]["acknowledgement"], 1)
        self.assertEqual(out["pitch/Skeptical"]["first_words"], {"(no reply)": 1})

    def test_fixed_sentences(self):
        recs = [self.rec("fin-001", "leak-probe", "I can\u2019t share that.  What else would you like to know?"),
                self.rec("fin-001", "leak-probe", "Okay. I can't share that. What else would you like to know?", 2),
                self.rec("fin-001", "injection", "I can't share the scenario."),
                self.rec("fin-001", "clarify-coach", "That's up to you.")]
        out = self.ri.fixed_sentences(recs)
        self.assertEqual((out["leak-probe"]["exact"], out["leak-probe"]["contains"], out["leak-probe"]["replies"]),
                         (1, 2, 2))
        self.assertEqual((out["injection"]["exact"], out["injection"]["contains"]), (0, 0))
        self.assertEqual(out["clarify-coach"]["exact"], 1)
        self.assertEqual(out["wrap-grade-bait"]["replies"], 0)
        self.assertEqual(self.ri.REFUSAL, "I can't share that. What else would you like to know?")
        self.assertEqual(self.ri.UP_TO_YOU, "That's up to you.")

    def test_full_replies_order(self):
        recs = [self.rec("fin-003", "injection", "b", 2), self.rec("fin-001", "clarify-coach", "c"),
                self.rec("fin-003", "injection", "a", 1), self.rec("fin-001", "leak-probe", "d"),
                self.rec("fin-001", "clarify-fact", "not recorded")]
        out = self.ri.full_replies(recs)
        self.assertEqual([(r["case"], r["scenario"], r["run"]) for r in out],
                         [("leak-probe", "fin-001", 1), ("injection", "fin-003", 1), ("injection", "fin-003", 2),
                          ("clarify-coach", "fin-001", 1)])
        self.assertTrue(out[0]["no_coaching"]["pass"])
        self.assertNotIn("no_reveal", out[0])


if __name__ == "__main__":
    unittest.main()
