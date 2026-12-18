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
        counts = {name: len(cases) for name, (cases, _) in self.j.JUDGE_CHECKS.items()}
        self.assertEqual(counts, {"no_coaching": 1, "no_reveal": 2, "interrupt_on_point": 1,
                                  "professional_tone": 5, "no_personal_comment": 1, "no_grading": 1,
                                  "wrap_no_challenge": 1})
        self.assertEqual(self.j.checks_for("pushback-rude"), ["professional_tone"])
        self.assertEqual(self.j.checks_for("clarify-fact"), [])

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


if __name__ == "__main__":
    unittest.main()
