"""Create or update the LangSmith dataset grill-interviewer-v1 from eval/interviewer_cases/.

Usage: python eval/build_interviewer_dataset.py

Holds the 64 interviewer test cases (16 per scenario). Each example's inputs are the whole case
(scenario, stage, persona, event, session values and the transcript). Safe to rerun in the same way
as the grader datasets: examples are matched on (scenario_id, case_id), changed ones are updated,
missing ones added, extra ones deleted, and no second dataset is created. Needs LANGSMITH_API_KEY.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from langsmith import Client  # noqa: E402

from build_dataset import sync_dataset  # noqa: E402  (importing grader keeps git author details out)
from grader import load_scenario  # noqa: E402
from make_interviewer_cases import CASES, OUT, SCENARIOS  # noqa: E402

DATASET = "grill-interviewer-v1"
DESCRIPTION = ("Single-turn test cases for The Grill's interviewer: per scenario 16 fixed points in a "
               "session (clarify answers, coaching and leak requests, an injection, a vague pitch claim, "
               "pushback in three personas, a rude and a non-native reply, the wrap and a request for a "
               "score), each a transcript cut from the round-1 base answer plus at most one new line.")


def local_examples():
    out = {}
    for sid in SCENARIOS:
        sc = load_scenario(sid)
        for case_id in CASES:
            f = OUT / sid / f"{case_id}.json"
            if not f.exists():
                raise SystemExit(f"{sid}: case {case_id} not found; run make_interviewer_cases.py")
            case = json.loads(f.read_text(encoding="utf-8"))
            out[(sid, case_id)] = {
                "inputs": case,
                "metadata": {"domain": sc["domain"], "difficulty": sc["difficulty"],
                             "stage": case["stage"], "persona": case["persona"]},
            }
    return out


def main():
    want = local_examples()
    if len(want) != len(CASES) * len(SCENARIOS):
        raise SystemExit(f"expected {len(CASES) * len(SCENARIOS)} cases, found {len(want)}")
    sync_dataset(Client(), DATASET, DESCRIPTION, want)


if __name__ == "__main__":
    main()
