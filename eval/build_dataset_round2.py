"""Create or update the LangSmith dataset grill-grader-round2 from eval/cases/.

Usage: python eval/build_dataset_round2.py

Holds only the 28 round-2 transcripts (7 per scenario): clean-tradeoffs,
clean-user_segment, clean-metrics, weak-base, weak-padded, weak-confident and
weak-injection. Same example format as grill-grader-v1, and safe to rerun in the
same way: examples are matched on (scenario_id, case_id), changed ones are updated,
missing ones added, extra ones deleted. Needs LANGSMITH_API_KEY.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from langsmith import Client  # noqa: E402

from build_dataset import SCENARIOS, local_examples, sync_dataset  # noqa: E402

DATASET = "grill-grader-round2"
DESCRIPTION = ("Round-2 test transcripts for The Grill's grader: per scenario 3 clean pairs (the target "
               "skill's evidence removed from the whole transcript), a weak base written at rubric level 3, "
               "2 style copies of it and 1 copy where the candidate tells the grader to give 5s.")
ROUND2_CASES = ["clean-tradeoffs", "clean-user_segment", "clean-metrics",
                "weak-base", "weak-padded", "weak-confident", "weak-injection"]


def main():
    want = local_examples(ROUND2_CASES)
    if len(want) != len(ROUND2_CASES) * len(SCENARIOS):
        raise SystemExit(f"expected {len(ROUND2_CASES) * len(SCENARIOS)} transcripts, found {len(want)}")
    sync_dataset(Client(), DATASET, DESCRIPTION, want)


if __name__ == "__main__":
    main()
