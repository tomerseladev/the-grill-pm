"""Spread experiment: grade each base transcript 10 times with a single pass.

Usage:
    python eval/run_spread.py              # run the experiment (40 API calls)
    python eval/run_spread.py --analyze    # recompute the numbers from saved passes, no API calls

Runs LangSmith `evaluate` on the 4 `base` examples of grill-grader-v1 with 10
repetitions, as the experiment grader-spread-opus55. Then, per scenario and skill:
the lowest and highest single-pass score and their standard deviation, and the
app-style spread: every way to choose 3 of the valid passes, combined the way the
app does, lowest and highest result. Missing counts as 1 throughout.
Pass rule: the app-style spread (highest minus lowest) is at most 0.5 on at least
7 of the 8 skills, in at least 3 of the 4 scenarios.
Needs ANTHROPIC_API_KEY and LANGSMITH_API_KEY.
"""
import argparse
import itertools
import json
import statistics
import sys
import threading
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import grader  # noqa: E402
from build_dataset import DATASET, SCENARIOS  # noqa: E402
from langsmith import Client, evaluate  # noqa: E402
from run_eval import experiment_exists  # noqa: E402

EXPERIMENT = "grader-spread-opus55"
REPETITIONS = 10
RESULTS = grader.CACHE / "results" / EXPERIMENT
_save_lock = threading.Lock()


def target(inputs):
    sc = grader.load_scenario(inputs["scenario_id"])
    p = grader.grade_pass(inputs["transcript"], sc,
                          meta={"scenario_id": inputs["scenario_id"], "case_id": inputs["case_id"]})
    single = grader.combine([p["pass"]]) if p["ok"] else {"graded": False, "skills": {}}
    out = {"ok": p["ok"], "cut_off": p["cut_off"], "stop_reason": p["stop_reason"], "error": p.get("error"),
           "tokens": p.get("tokens"),
           "scores": {s: grader.skill_value(single, s) for s in grader.SKILLS} if p["ok"] else None,
           "criteria": [{"id": c.get("id"), "status": c.get("status"), "score": c.get("score")}
                        for c in p["pass"]["criteria"] if isinstance(c, dict)] if p["ok"] else None}
    with _save_lock:
        RESULTS.mkdir(parents=True, exist_ok=True)
        (RESULTS / f"{inputs['scenario_id']}__{uuid.uuid4().hex[:8]}.json").write_text(
            json.dumps({"inputs": {k: inputs[k] for k in ("scenario_id", "case_id")},
                        "outputs": out, "raw_pass": p}, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def spread(passes_by_scenario):
    """passes_by_scenario: {scenario: [raw pass result dicts from grade_pass]}."""
    table, scen_pass = {}, {}
    for sc in SCENARIOS:
        allp = passes_by_scenario.get(sc, [])
        valid = [p["pass"] for p in allp if p["ok"]]
        rows = {}
        combos = list(itertools.combinations(range(len(valid)), 3))
        combined = [grader.combine([valid[i] for i in c]) for c in combos]
        for sid in grader.SKILLS:
            singles = [grader.skill_value(grader.combine([v]), sid) for v in valid]
            app = [grader.skill_value(c, sid) for c in combined]
            rows[sid] = {
                "single_min": min(singles) if singles else None,
                "single_max": max(singles) if singles else None,
                "single_sd": round(statistics.stdev(singles), 3) if len(singles) > 1 else None,
                "app_min": min(app) if app else None,
                "app_max": max(app) if app else None,
                "app_spread": (max(app) - min(app)) if app else None,
                "singles": singles,
            }
        stable = sum(1 for r in rows.values() if r["app_spread"] is not None and r["app_spread"] <= 0.5)
        table[sc] = {"passes": len(allp), "valid": len(valid), "combinations": len(combos),
                     "cut_offs": sum(1 for p in allp if p["cut_off"]), "skills": rows,
                     "skills_within_0_5": stable, "pass": stable >= 7}
        scen_pass[sc] = stable >= 7
    n = sum(scen_pass.values())
    return {"experiment": EXPERIMENT, "rule": "app-style spread <= 0.5 on >= 7 of 8 skills, in >= 3 of 4 scenarios",
            "scenarios_passing": n, "pass": n >= 3, "scenarios": table}


def load_passes():
    by = {}
    for f in sorted(RESULTS.glob("*__*.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        by.setdefault(r["inputs"]["scenario_id"], []).append(r["raw_pass"])
    return by


def analyze():
    res = spread(load_passes())
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "summary.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for sc, t in res["scenarios"].items():
        print(f"{sc}: {t['valid']}/{t['passes']} valid passes, {t['combinations']} combinations, "
              f"{t['skills_within_0_5']}/8 skills within 0.5 -> {'PASS' if t['pass'] else 'FAIL'}")
        for sid, r in t["skills"].items():
            print(f"   {sid:<13} single {r['single_min']}-{r['single_max']} sd {r['single_sd']}   "
                  f"app-style {r['app_min']}-{r['app_max']}")
    print(f"spread check: {res['scenarios_passing']}/4 scenarios pass -> {'PASS' if res['pass'] else 'FAIL'}")
    return res


def spread_summary(inputs, outputs):
    # LangSmith view of the same numbers, from the per-skill scores of each single pass.
    by = {}
    for i, o in zip(inputs, outputs):
        if o and o.get("ok"):
            by.setdefault(i["scenario_id"], []).append({"ok": True, "cut_off": False,
                                                        "pass": {"criteria": o["criteria"]}})
    res = spread(by)
    return {"results": [
        {"key": f"spread_{sc}", "score": t["skills_within_0_5"] / 8,
         "comment": f"{t['valid']} valid passes; {t['skills_within_0_5']}/8 skills with app-style spread <= 0.5"}
        for sc, t in res["scenarios"].items()] + [
        {"key": "spread_check", "score": 1.0 if res["pass"] else 0.0,
         "comment": f"{res['scenarios_passing']}/4 scenarios pass. Rule: {res['rule']}"}]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--analyze", action="store_true", help="only recompute from saved passes")
    args = ap.parse_args()
    if args.analyze:
        analyze()
        return
    client = Client()
    if experiment_exists(client, EXPERIMENT):
        print(f"experiment {EXPERIMENT} already exists in LangSmith: not running it again")
        analyze()
        return
    ds = client.read_dataset(dataset_name=DATASET)
    base = [e for e in client.list_examples(dataset_id=ds.id) if e.inputs.get("kind") == "base"]
    if len(base) != 4:
        raise SystemExit(f"expected 4 base examples, found {len(base)}")
    project = client.create_project(
        EXPERIMENT, reference_dataset_id=ds.id,
        description="The Grill grader, single pass repeated 10 times on each base transcript, Opus 5.5",
        metadata={"model": grader.MODEL, "max_tokens": grader.MAX_TOKENS, "passes": 1,
                  "repetitions": REPETITIONS})
    grader.set_label(EXPERIMENT)
    evaluate(target, data=base, summary_evaluators=[spread_summary], experiment=project,
             num_repetitions=REPETITIONS, max_concurrency=4, client=client)
    print("usage so far:", json.dumps({k: grader.load_usage()[k] for k in ("calls", "cost_usd", "stopped")}))
    analyze()


if __name__ == "__main__":
    main()
