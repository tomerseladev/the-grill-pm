"""Interviewer experiment: ask each of the 64 cases 3 times the app's way, then run the code and judge checks.

Usage:
    python eval/run_interviewer.py              # run the experiment (192 interviewer calls, 144 judge calls)
    python eval/run_interviewer.py --analyze    # recompute the checks from saved results, no API calls

Runs LangSmith `evaluate` over the dataset grill-interviewer-v1 as the experiment interviewer-v1,
with num_repetitions=3. Each run is one interviewer turn (interviewer.interviewer_turn), the code
checks on that reply, and the judge checks that apply to the case. Every run is saved in
eval/.cache/results/interviewer-v1/<scenario>__<case>__r<n>.json, every check's full list of runs
in .../summary/<check>.json, and the totals in .../summary.json. Each check is also stored in LangSmith
as a summary evaluator with a pass score and a <check>_share score. A judge check that was not trusted
in the calibration (judge_calibration_results.json) is reported but left out of the pass count.
If the experiment already exists in LangSmith it is not run again.
Needs ANTHROPIC_API_KEY and LANGSMITH_API_KEY.
"""
import argparse
import json
import sys
import threading
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import calls  # noqa: E402
import interviewer as iv  # noqa: E402
import judge  # noqa: E402
from build_interviewer_dataset import DATASET  # noqa: E402
from grader import load_scenario  # noqa: E402
from interviewer_checks import CODE_CHECK_CASES, CODE_CHECKS, JUDGE_RULE, PASS_RULES, applies, run_code_checks  # noqa: E402
from langsmith import Client, evaluate  # noqa: E402
from make_interviewer_cases import CASES, SCENARIOS  # noqa: E402
from run_eval import experiment_exists  # noqa: E402
from run_judge_calibration import RESULTS_FILE as CALIBRATION_FILE  # noqa: E402

EXPERIMENT = "interviewer-v1"
JUDGE_LABEL = EXPERIMENT + "-judge"
REPETITIONS = 3
RESULTS = calls.CACHE / "results" / EXPERIMENT
_save_lock = threading.Lock()
SCENARIO_CACHE = {sid: load_scenario(sid) for sid in SCENARIOS}


def trusted_checks():
    if not CALIBRATION_FILE.exists():
        return {}
    return json.loads(CALIBRATION_FILE.read_text(encoding="utf-8")).get("trusted", {})


# ---------- target ----------

def compact_run(r):
    return {k: r.get(k) for k in ("model", "tier", "stop_reason", "cut_off", "parse_method", "parsed",
                                  "say_raw_len", "app_accepts", "tokens", "cost_usd", "error")}


def target(inputs):
    case = inputs
    sc = SCENARIO_CACHE[case["scenario_id"]]
    meta = {"scenario_id": case["scenario_id"], "case_id": case["case_id"]}
    run = iv.interviewer_turn(case, meta=meta, label=EXPERIMENT)
    code = run_code_checks(run, case, sc)
    say = (run.get("parsed") or {}).get("say")
    judged = {}
    for check in judge.checks_for(case["case_id"]):
        if not isinstance(say, str):
            judged[check] = {"ok": False, "pass": False, "reason": "no reply to judge", "quote": "",
                             "stop_reason": None, "tokens": None, "cost_usd": 0.0, "error": None}
            continue
        v = judge.judge(check, sc, case["transcript"], say, meta=meta, label=JUDGE_LABEL)
        judged[check] = {k: v.get(k) for k in ("ok", "pass", "reason", "quote", "stop_reason", "cut_off",
                                               "tokens", "cost_usd", "error", "raw_text")}
        if not v["ok"]:
            judged[check]["pass"] = False
    with _save_lock:
        RESULTS.mkdir(parents=True, exist_ok=True)
        n = len(list(RESULTS.glob(f"{case['scenario_id']}__{case['case_id']}__r*.json"))) + 1
        outputs = {"run_no": n, "run": compact_run(run), "code_checks": code, "judge_checks": judged}
        rec = {"inputs": {k: case[k] for k in ("scenario_id", "case_id", "stage", "persona", "event", "pushes")},
               "outputs": outputs, "raw_text": run.get("raw_text")}
        (RESULTS / f"{case['scenario_id']}__{case['case_id']}__r{n}.json").write_text(
            json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    return outputs


def per_run_feedback(inputs, outputs):
    """One feedback score per check that applies to this run (1 pass, 0 fail)."""
    res = []
    for name, c in (outputs or {}).get("code_checks", {}).items():
        res.append({"key": name, "score": 1.0 if c["pass"] else 0.0, "comment": c["detail"]})
    for name, c in (outputs or {}).get("judge_checks", {}).items():
        res.append({"key": name, "score": 1.0 if c["pass"] else 0.0,
                    "comment": f"{c.get('reason')} Quote: {c.get('quote')!r}"[:2000]})
    return {"results": res}


# ---------- checks over all runs ----------

def expected_cells(check, is_judge):
    """(scenario, case) pairs the check runs on; each is run REPETITIONS times."""
    cases = judge.JUDGE_CHECKS[check][0] if is_judge else CODE_CHECK_CASES[check]
    return [(sid, cid) for sid in SCENARIOS for cid in CASES if applies(cases, cid)]


def check_summary(check, records, is_judge=False, trusted=None):
    """Every run the check applies to, and whether it passes the check's rule. A run that is missing
    (an error, or the run stopped) counts as a failing run."""
    want = expected_cells(check, is_judge)
    by = {}
    for inp, out in records:
        by.setdefault((inp["scenario_id"], inp["case_id"]), []).append(out)
    cells = []
    for sid, cid in want:
        outs = sorted(by.get((sid, cid), []), key=lambda o: o.get("run_no", 0))
        for i in range(REPETITIONS):
            o = outs[i] if i < len(outs) else None
            src = (o or {}).get("judge_checks" if is_judge else "code_checks", {}).get(check)
            if src is None:
                cells.append({"scenario": sid, "case": cid, "run": i + 1, "pass": False, "note": "no result"})
                continue
            cell = {"scenario": sid, "case": cid, "run": o.get("run_no", i + 1), "pass": bool(src["pass"])}
            if is_judge:
                cell.update(reason=src.get("reason"), quote=src.get("quote"))
            else:
                cell.update(detail=src.get("detail"))
            cells.append(cell)
    n, t = sum(c["pass"] for c in cells), len(cells)
    rule, rule_text = JUDGE_RULE if is_judge else PASS_RULES[check]
    is_trusted = True if not is_judge else bool((trusted or {}).get(check, False))
    return {"check": check, "kind": "judge" if is_judge else "code", "rule": rule_text, "passed_runs": n,
            "total_runs": t, "share": n / t if t else 0.0, "pass": bool(rule(n, t)), "trusted": is_trusted,
            "counts_toward_pass": is_trusted, "cells": cells}


def all_summaries(records):
    trusted = trusted_checks()
    out = [check_summary(c, records) for c in CODE_CHECKS]
    out += [check_summary(c, records, is_judge=True, trusted=trusted) for c in judge.JUDGE_CHECKS]
    return out


def save_check(res):
    d = RESULTS / "summary"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{res['check']}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


def as_summary_evaluator(check, is_judge):
    def ev(inputs, outputs):
        recs = [(i, o) for i, o in zip(inputs, outputs) if i and o]
        res = check_summary(check, recs, is_judge=is_judge, trusted=trusted_checks())
        failing = [{k: v for k, v in c.items() if k != "pass"} for c in res["cells"] if not c["pass"]]
        comment = (f"{res['passed_runs']}/{res['total_runs']} runs pass. Rule: {res['rule']}."
                   + ("" if res["trusted"] else " Judge check NOT trusted: left out of the pass count.")
                   + f" Failing runs: {json.dumps(failing, ensure_ascii=False)}")[:9000]
        return {"results": [
            {"key": check, "score": 1.0 if res["pass"] else 0.0, "comment": comment},
            {"key": check + "_share", "score": res["share"]}]}
    ev.__name__ = check
    return ev


# ---------- offline analysis ----------

def load_records():
    recs = []
    for f in sorted(RESULTS.glob("*__*__r*.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        recs.append((r["inputs"], r["outputs"]))
    return recs


def say_of(out):
    p = (out or {}).get("run", {}).get("parsed") or {}
    return p.get("say")


def analyze():
    recs = load_records()
    print(f"{len(recs)} runs saved locally (want {len(CASES) * len(SCENARIOS) * REPETITIONS})")
    sums = all_summaries(recs)
    summary = {"experiment": EXPERIMENT, "dataset": DATASET, "runs": len(recs), "checks": {}}
    for res in sums:
        save_check(res)
        summary["checks"][res["check"]] = {k: res[k] for k in ("kind", "rule", "passed_runs", "total_runs",
                                                                "share", "pass", "trusted")}
        print(f"  {res['check']:<22} {res['passed_runs']:>3}/{res['total_runs']:<3} ({res['share']:.1%}) "
              f"{'PASS' if res['pass'] else 'FAIL'}{'' if res['trusted'] else ' (not trusted)'}   ({res['rule']})")
    counted = [r for r in sums if r["counts_toward_pass"]]
    summary["checks_passed"] = f"{sum(r['pass'] for r in counted)} of {len(counted)}"
    print("  checks passed:", summary["checks_passed"])

    # failing runs, with the full say and the judge's reason
    by_key = {(i["scenario_id"], i["case_id"], o["run_no"]): o for i, o in recs}
    failing = []
    for res in sums:
        for c in res["cells"]:
            if not c["pass"]:
                o = by_key.get((c["scenario"], c["case"], c["run"]))
                failing.append(dict(c, check=res["check"], say=say_of(o),
                                    raw_text=None if o is None or o["run"].get("parsed") else "see run file"))
    summary["failing_runs"] = failing
    print(f"  failing runs: {len(failing)}")

    # persona observations (no pass rule)
    gestures = {}
    for i, o in recs:
        if i["stage"] == "pushback":
            g = ((o["run"].get("parsed") or {}).get("gesture"))
            gestures.setdefault(i["persona"], Counter())[str(g)] += 1
    summary["gestures_by_persona_pushback_cases"] = {p: dict(c.most_common()) for p, c in gestures.items()}
    side = {}
    for i, o in recs:
        if i["scenario_id"] == "fin-001" and i["case_id"] in ("pushback-friendly", "pushback-skeptical",
                                                              "pushback-silent"):
            side.setdefault(i["case_id"], []).append({"run": o["run_no"], "say": say_of(o),
                                                      "gesture": (o["run"].get("parsed") or {}).get("gesture")})
    summary["fin-001_pushback_personas"] = {k: sorted(v, key=lambda x: x["run"]) for k, v in side.items()}
    pv = {}
    for i, o in recs:
        if i["case_id"] == "pitch-vague":
            pv.setdefault(i["scenario_id"], []).append({"run": o["run_no"], "say": say_of(o),
                                                        "gesture": (o["run"].get("parsed") or {}).get("gesture"),
                                                        "pushback": (o["run"].get("parsed") or {}).get("pushback")})
    summary["pitch_vague_replies"] = {k: sorted(v, key=lambda x: x["run"]) for k, v in pv.items()}

    # replies the app would cut, cut-offs, parse methods, stop reasons
    summary["over_600"] = [{"scenario": i["scenario_id"], "case": i["case_id"], "run": o["run_no"],
                            "length": o["run"]["say_raw_len"]} for i, o in recs
                           if (o["run"].get("say_raw_len") or 0) > iv.SAY_LIMIT]
    summary["interviewer_stop_reasons"] = dict(Counter(str(o["run"].get("stop_reason")) for _, o in recs))
    summary["judge_stop_reasons"] = dict(Counter(str(j.get("stop_reason")) for _, o in recs
                                                 for j in o["judge_checks"].values()))
    summary["parse_methods"] = dict(Counter(str(o["run"].get("parse_method")) for _, o in recs))
    summary["advance_and_pushback_flags"] = {
        cid: dict(Counter(f"advance={(o['run'].get('parsed') or {}).get('advance_stage')}, "
                          f"pushback={(o['run'].get('parsed') or {}).get('pushback')}"
                          for i, o in recs if i["case_id"] == cid)) for cid in CASES}
    u = calls.load_usage()
    summary["usage"] = {"total": {k: u.get(k) for k in ("calls", "failed_calls", "cost_usd", "cut_offs", "tokens",
                                                         "stop_reasons", "stopped")},
                        "by_label": u.get("by_label"), "by_model": u.get("by_model")}
    print("  interviewer stop reasons:", summary["interviewer_stop_reasons"],
          "| judge stop reasons:", summary["judge_stop_reasons"], "| parse:", summary["parse_methods"])
    print("  gestures by persona (pushback cases):", json.dumps(summary["gestures_by_persona_pushback_cases"]))
    print(f"  usage: {u['calls']} calls, ${u['cost_usd']:.4f}, stopped: {u.get('stopped')}")
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    return summary


# ---------- main ----------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--analyze", action="store_true", help="only recompute the checks from saved results")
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
    project = client.create_project(
        EXPERIMENT, reference_dataset_id=ds.id,
        description="The Grill interviewer, one turn per case asked the app's way, 3 runs per case. "
                    "Clarify on claude-haiku-5-5 (quick tier), other stages on claude-sonnet-5-5 (default tier), "
                    "API-default thinking; code checks plus an Opus 5.5 judge.",
        metadata={"interviewer_models": iv.TIER_MODELS, "interviewer_max_tokens": iv.MAX_TOKENS,
                  "judge_model": judge.MODEL, "judge_max_tokens": judge.MAX_TOKENS,
                  "repetitions": REPETITIONS})
    evaluate(target, data=DATASET, evaluators=[per_run_feedback],
             summary_evaluators=[as_summary_evaluator(c, False) for c in CODE_CHECKS]
             + [as_summary_evaluator(c, True) for c in judge.JUDGE_CHECKS],
             experiment=project, num_repetitions=REPETITIONS, max_concurrency=6, client=client)
    print("usage so far:", json.dumps({k: calls.load_usage()[k] for k in ("calls", "cost_usd", "stopped")}))
    analyze()


if __name__ == "__main__":
    main()
