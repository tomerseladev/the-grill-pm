"""Unit tests for eval/grader.py. No API calls. Run: python -m unittest eval/test_grader.py"""
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import grader  # noqa: E402


def run(scores, evidence=None):
    """One pass where every skill gets the same value: a number, or 'missing'."""
    def crit(sid, v, ev):
        if v == "missing":
            return {"id": sid, "status": "missing", "score": None, "evidence": []}
        return {"id": sid, "status": "scored", "score": v, "evidence": ev or []}
    return {"criteria": [crit(sid, scores[sid] if isinstance(scores, dict) else scores, evidence)
                         for sid in grader.SKILLS]}


def skill(runs, sid="metrics"):
    return grader.combine(runs)["skills"][sid]


class Combine(unittest.TestCase):
    def test_brief_examples(self):
        self.assertEqual(skill([run(3), run(4), run("missing")])["score"], 3.5)
        self.assertEqual(skill([run("missing"), run("missing"), run(4)])["status"], "missing")
        self.assertEqual(skill([run(2.5), run(3), run(3)])["score"], 3)
        self.assertEqual(skill([run(3), run(3.5), run("missing")])["score"], 3.5)
        self.assertEqual(skill([run(3), run(3.5)])["score"], 3.5)

    def test_overall_rounds_half_up(self):
        vals = dict(zip(grader.SKILLS, [3, 3, 3, 3, 3, 3, 4, 4]))
        self.assertEqual(grader.combine([run(vals)])["overall"], 3.3)
        vals = dict(zip(grader.SKILLS, ["missing", 3, 3, 3, 3, 4, 4, 5]))
        self.assertEqual(grader.combine([run(vals)])["overall"], 3.3)

    def test_half_up_not_bankers(self):
        self.assertEqual(grader.js_round(2.5), 3)   # Python round() would give 2
        self.assertEqual(grader.js_round(32.5), 33)

    def test_score_without_number_is_not_scored(self):
        r = run(4)
        r["criteria"][grader.SKILLS.index("metrics")] = {"id": "metrics", "status": "scored", "score": None}
        self.assertEqual(skill([r, run("missing"), run(4)])["status"], "missing")

    def test_skill_absent_from_a_pass(self):
        r = run(4)
        r["criteria"] = [c for c in r["criteria"] if c["id"] != "metrics"]
        # got = 2 passes, scored = 1: 2*1 <= 2, so missing
        self.assertEqual(skill([r, run(4), run("missing")])["status"], "missing")
        # got = 2, scored = 2: scored
        self.assertEqual(skill([r, run(4), run(3)])["score"], 3.5)

    def test_no_valid_passes(self):
        self.assertFalse(grader.combine([])["graded"])


class Evidence(unittest.TestCase):
    def test_from_pass_closest_to_median(self):
        runs = [run(2, ["a"]), run(3, ["b"]), run(5, ["c"])]
        self.assertEqual(skill(runs)["evidence"], ["b"])

    def test_tie_takes_earliest(self):
        runs = [run(3, ["first"]), run(4, ["second"])]   # median 3.5: both 0.5 away
        self.assertEqual(skill(runs)["evidence"], ["first"])

    def test_missing_has_no_evidence(self):
        runs = [run("missing"), run("missing"), run(4, ["x"])]
        self.assertEqual(skill(runs)["evidence"], [])


def reply(text, stop_reason="end_turn"):
    return SimpleNamespace(stop_reason=stop_reason, content=[
        SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=text)])


class Replies(unittest.TestCase):
    good = json.dumps(run(4))

    def test_parses_first_object(self):
        out = grader.read_reply(reply("Here it is:\n```json\n" + self.good + "\n```\nDone {not json}"))
        self.assertTrue(out["ok"])

    def test_cut_off_is_failed_pass(self):
        out = grader.read_reply(reply(self.good, stop_reason="max_tokens"))
        self.assertFalse(out["ok"])
        self.assertTrue(out["cut_off"])

    def test_needs_criteria_list(self):
        self.assertFalse(grader.read_reply(reply('{"overall": 3}'))["ok"])

    def test_thinking_blocks_skipped(self):
        r = SimpleNamespace(stop_reason="end_turn", content=[
            SimpleNamespace(type="thinking", thinking='{"criteria": []}'), SimpleNamespace(type="text", text="no json")])
        self.assertFalse(grader.read_reply(r)["ok"])


class Request(unittest.TestCase):
    def test_message_matches_app(self):
        sc = grader.load_scenario("fin-001")
        turns = [{"stage": "clarify", "who": "Interviewer", "text": "Hi"},
                 {"stage": "clarify", "who": "Candidate", "text": "Who is it for?"}]
        full, blocks = grader.build_message(turns, sc)
        self.assertEqual(blocks[0]["text"] + blocks[1]["text"], full)
        self.assertTrue(blocks[1]["text"].startswith("# Transcript\n[clarify] Interviewer: Hi\n[clarify] Candidate: Who"))
        self.assertTrue(full.endswith("\n\nReturn the single JSON object only."))
        self.assertIn('"reviewed_by_human":false', full)
        self.assertNotIn("\r", full)
        self.assertEqual(blocks[0]["cache_control"], {"type": "ephemeral"})


if __name__ == "__main__":
    unittest.main()
