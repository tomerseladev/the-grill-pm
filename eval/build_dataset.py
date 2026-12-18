"""Create or update the LangSmith dataset grill-grader-v1 from eval/cases/.

Usage: python eval/build_dataset.py

Safe to rerun: examples are matched on (scenario_id, case_id). A changed example is
updated in place, a new one is added, and one whose file is gone (or a duplicate) is
deleted. It never creates a second dataset. Needs LANGSMITH_API_KEY.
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


def kind_of(case_id):
    if case_id == "base":
        return "base", None
    if case_id.startswith("pair-"):
        return "pair", case_id[len("pair-"):]
    if case_id.startswith("style-"):
        return "style", None
    if case_id == "missing-metrics":
        return "missing", None
    raise ValueError(f"unknown case {case_id}")


def local_examples():
    out = {}
    for sid in SCENARIOS:
        sc = grader.load_scenario(sid)
        files = sorted((CASES / sid).glob("*.json"))
        if len(files) != 14:
            raise SystemExit(f"{sid}: expected 14 transcripts, found {len(files)}")
        for f in files:
            case_id = f.stem
            kind, target = kind_of(case_id)
            turns = json.loads(f.read_text(encoding="utf-8"))["turns"]
            out[(sid, case_id)] = {
                "inputs": {"scenario_id": sid, "case_id": case_id, "kind": kind,
                           "target_skill": target, "transcript": turns},
                "metadata": {"domain": sc["domain"], "difficulty": sc["difficulty"]},
            }
    return out


def main():
    client = Client()
    want = local_examples()
    if client.has_dataset(dataset_name=DATASET):
        ds = client.read_dataset(dataset_name=DATASET)
        print(f"dataset {DATASET} exists: updating")
    else:
        ds = client.create_dataset(DATASET, description=DESCRIPTION)
        print(f"dataset {DATASET} created")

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


if __name__ == "__main__":
    main()
