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


if __name__ == "__main__":
    unittest.main()
