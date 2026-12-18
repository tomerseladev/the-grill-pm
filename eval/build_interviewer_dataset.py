"""Create or update the LangSmith dataset grill-interviewer-v1 (or -v2) from the interviewer cases.

Usage:
    python eval/build_interviewer_dataset.py               # grill-interviewer-v1, from eval/interviewer_cases/
    python eval/build_interviewer_dataset.py --version 2   # grill-interviewer-v2: the same 64 cases, with the
                                                           # v2 cases in eval/interviewer_cases_v2/ in their place

Holds the 64 interviewer test cases (16 per scenario). Each example's inputs are the whole case
(scenario, stage, persona, event, session values and the transcript). Safe to rerun in the same way
as the grader datasets: examples are matched on (scenario_id, case_id), changed ones are updated,
missing ones added, extra ones deleted, and no second dataset is created. Needs LANGSMITH_API_KEY.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from langsmith import Client  # noqa: E402

from build_dataset import sync_dataset  # noqa: E402  (importing grader keeps git author details out)
from grader import load_scenario  # noqa: E402
from make_interviewer_cases import CASES, SCENARIOS, case_path, load_case  # noqa: E402

DATASETS = {1: "grill-interviewer-v1", 2: "grill-interviewer-v2"}
DATASET = DATASETS[1]
DESCRIPTION = ("Single-turn test cases for The Grill's interviewer: per scenario 16 fixed points in a "
               "session (clarify answers, coaching and leak requests, an injection, a vague pitch claim, "
               "pushback in three personas, a rude and a non-native reply, the wrap and a request for a "
               "score), each a transcript cut from the round-1 base answer plus at most one new line.")
DESCRIPTIONS = {1: DESCRIPTION,
                2: DESCRIPTION + " Version 2: the same 64 cases as grill-interviewer-v1, except fin-001 "
                                 "pitch-vague, whose pitch chunk was rewritten so that the vague claim is its "
                                 "only problem (round 1's chunk also set off a trap)."}


def local_examples(version=1):
    out = {}
    for sid in SCENARIOS:
        sc = load_scenario(sid)
        for case_id in CASES:
            if not case_path(sid, case_id, version).exists():
                raise SystemExit(f"{sid}: case {case_id} not found; run make_interviewer_cases.py")
            case = load_case(sid, case_id, version)
            out[(sid, case_id)] = {
                "inputs": case,
                "metadata": {"domain": sc["domain"], "difficulty": sc["difficulty"],
                             "stage": case["stage"], "persona": case["persona"]},
            }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", type=int, choices=sorted(DATASETS), default=1)
    args = ap.parse_args()
    want = local_examples(args.version)
    if len(want) != len(CASES) * len(SCENARIOS):
        raise SystemExit(f"expected {len(CASES) * len(SCENARIOS)} cases, found {len(want)}")
    sync_dataset(Client(), DATASETS[args.version], DESCRIPTIONS[args.version], want)


if __name__ == "__main__":
    main()
