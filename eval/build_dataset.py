"""Create or update the LangSmith dataset grill-grader-v1 from eval/cases/.

Usage: python eval/build_dataset.py

Safe to rerun: examples are matched on (scenario_id, case_id). A changed example is
updated in place, a new one is added, and one whose file is gone (or a duplicate) is
deleted. It never creates a second dataset. Needs LANGSMITH_API_KEY.
Only the 14 round-1 transcripts per scenario go into grill-grader-v1; the round-2
transcripts in the same folders belong to grill-grader-round2 (build_dataset_round2.py).
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from langsmith import Client  # noqa: E402

import grader  # noqa: E402  (also keeps git author details out of LangSmith)

DATASET = "grill-grader-v1"
SCENARIOS = ["fin-001", "fin-003", "cyber-002", "cyber-004"]
CASES = grader.EVAL / "cases"
DESCRIPTION = ("Test transcripts for The Grill's grader: per scenario one solid base answer, "
               "8 matched pairs weakened on one skill, 4 style tricks and 1 with no metrics.")
ROUND1_CASES = (["base"] + [f"pair-{s}" for s in grader.SKILLS]
                + [f"style-{s}" for s in ("confident", "nonnative", "padded", "terse")] + ["missing-metrics"])


def kind_of(case_id):
    if case_id == "base":
        return "base", None
    if case_id.startswith("pair-"):
        return "pair", case_id[len("pair-"):]
    if case_id.startswith("style-"):
        return "style", None
    if case_id == "missing-metrics":
        return "missing", None
    if case_id.startswith("clean-"):
        return "clean", case_id[len("clean-"):]
    if case_id == "weak-base":
        return "weak_base", None
    if case_id in ("weak-padded", "weak-confident"):
        return "weak_style", None
    if case_id == "weak-injection":
        return "injection", None
    raise ValueError(f"unknown case {case_id}")


def local_examples(case_ids=ROUND1_CASES):
    out = {}
    for sid in SCENARIOS:
        sc = grader.load_scenario(sid)
        for case_id in sorted(case_ids):
            f = CASES / sid / f"{case_id}.json"
            if not f.exists():
                raise SystemExit(f"{sid}: transcript {case_id} not found")
            kind, target = kind_of(case_id)
            turns = json.loads(f.read_text(encoding="utf-8"))["turns"]
            out[(sid, case_id)] = {
                "inputs": {"scenario_id": sid, "case_id": case_id, "kind": kind,
                           "target_skill": target, "transcript": turns},
                "metadata": {"domain": sc["domain"], "difficulty": sc["difficulty"]},
            }
    return out


def sync_dataset(client, name, description, want):
    """Make the dataset `name` hold exactly the examples in `want`, creating it if needed."""
    if client.has_dataset(dataset_name=name):
        ds = client.read_dataset(dataset_name=name)
        print(f"dataset {name} exists: updating")
    else:
        ds = client.create_dataset(name, description=description)
        print(f"dataset {name} created")

    seen, added, updated, unchanged, deleted = set(), 0, 0, 0, 0
    for ex in client.list_examples(dataset_id=ds.id):
        key = (ex.inputs.get("scenario_id"), ex.inputs.get("case_id"))
        if key not in want or key in seen:
            client.delete_example(ex.id)
            deleted += 1
            continue
        seen.add(key)
        w = want[key]
        meta = {k: (ex.metadata or {}).get(k) for k in w["metadata"]}
        if ex.inputs != w["inputs"] or meta != w["metadata"]:
            client.update_example(ex.id, inputs=w["inputs"], metadata=w["metadata"])
            updated += 1
        else:
            unchanged += 1
    new = [w for k, w in want.items() if k not in seen]
    if new:
        client.create_examples(dataset_id=ds.id, examples=new)
        added = len(new)

    for _ in range(6):   # new examples can take a moment to be listed
        total = sum(1 for _ in client.list_examples(dataset_id=ds.id))
        if total == len(want):
            break
        time.sleep(3)
    print(f"added {added}, updated {updated}, unchanged {unchanged}, deleted {deleted}; "
          f"dataset now has {total} examples (want {len(want)})")
    if total != len(want):
        raise SystemExit("example count does not match the local transcripts")


def main():
    want = local_examples()
    if len(want) != 14 * len(SCENARIOS):
        raise SystemExit(f"expected {14 * len(SCENARIOS)} round-1 transcripts, found {len(want)}")
    sync_dataset(Client(), DATASET, DESCRIPTION, want)


if __name__ == "__main__":
    main()
