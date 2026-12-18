"""Main experiment: grade all 56 transcripts the app's way, then run the checks.

Usage:
    python eval/run_eval.py              # run the experiment (about 168 API calls)
    python eval/run_eval.py --analyze    # recompute the checks from saved results, no API calls

Runs LangSmith `evaluate` over the dataset grill-grader-v1 as the experiment
grader-baseline-opus55, 4 examples at a time. Each example is graded with
grade_three (3 passes, combined as the app does). Results are also saved in
eval/.cache/results/grader-baseline-opus55/, and each check's full list of cells
in .../summary/<check>.json. If the experiment already exists in LangSmith it is
not run again: a finished paid experiment is never rerun.
Needs ANTHROPIC_API_KEY and LANGSMITH_API_KEY.
"""
import argparse
import json
import re
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import grader  # noqa: E402
from build_dataset import DATASET, SCENARIOS  # noqa: E402
from langsmith import Client, evaluate  # noqa: E402
from langsmith.utils import LangSmithNotFoundError  # noqa: E402

EXPERIMENT = "grader-baseline-opus55"
RESULTS = grader.CACHE / "results" / EXPERIMENT
STYLES = ["padded", "confident", "nonnative", "terse"]
_save_lock = threading.Lock()


# ---------- target ----------

def compact_pass(p):
    out = {"ok": p["ok"], "cut_off": p["cut_off"], "stop_reason": p["stop_reason"],
           "error": p.get("error"), "tokens": p.get("tokens")}
    if p["ok"]:
        out["criteria"] = [{"id": c.get("id"), "status": c.get("status"), "score": c.get("score")}
                           for c in p["pass"]["criteria"] if isinstance(c, dict)]
    return out


def target(inputs):
    sc = grader.load_scenario(inputs["scenario_id"])
    res = grader.grade_three(inputs["transcript"], sc,
                             meta={"scenario_id": inputs["scenario_id"], "case_id": inputs["case_id"]})
    outputs = {"graded": res["graded"], "overall": res["overall"], "runs": res["runs"],
               "cut_offs": res["cut_offs"], "skills": res["skills"],
               "passes": [compact_pass(p) for p in res["passes"]]}
    with _save_lock:
        RESULTS.mkdir(parents=True, exist_ok=True)
        rec = {"inputs": inputs, "outputs": outputs, "raw_passes": res["passes"]}
        (RESULTS / f"{inputs['scenario_id']}__{inputs['case_id']}.json").write_text(
            json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    return outputs


# ---------- quote check ----------

_QUOTES = str.maketrans({"‘": "'", "’": "'", "‚": "'", "‛": "'", "′": "'",
                         "“": '"', "”": '"', "„": '"', "″": '"'})


def norm(s):
    return re.sub(r"\s+", " ", s.translate(_QUOTES)).strip().lower()


def quote_results(inputs, outputs):
    """Each evidence quote of the combined result, and whether it is in a candidate line."""
    cand = [norm(t["text"]) for t in inputs["transcript"] if t["who"] == "Candidate"]
    out = []
    for sid, s in (outputs or {}).get("skills", {}).items():
        for q in s.get("evidence") or []:
            if not isinstance(q, str) or not q.strip():
                continue
            nq = norm(q).strip("\"' ")   # a quote wrapped in its own quote marks still counts
            out.append({"skill": sid, "quote": q, "verbatim": any(nq in c for c in cand)})
    return out


def quotes_verbatim(inputs, outputs):
    qs = quote_results(inputs, outputs)
    if not qs:
        return {"key": "quotes_verbatim", "score": None, "comment": "no evidence quotes"}
    bad = [q["quote"] for q in qs if not q["verbatim"]]
    return {"key": "quotes_verbatim", "score": (len(qs) - len(bad)) / len(qs),
            "comment": f"{len(qs) - len(bad)}/{len(qs)} verbatim" + (f"; not verbatim: {json.dumps(bad)}"[:4000] if bad else "")}


# ---------- checks that compare examples with the base ----------

def value(out, sid):
    """Skill score with missing counted as 1; None if the transcript was not graded."""
    if not out or not out.get("graded"):
        return None
    s = out["skills"][sid]
    return 1 if s["status"] == "missing" else s["score"]


def index(records):
    by = {}
    for inp, out in records:
        if inp:
            by.setdefault(inp["scenario_id"], {})[inp["case_id"]] = out or {}
    return by


def _cell(ok, **kw):
    return dict(kw, **{"pass": bool(ok)})


def check_pair_target_drop(records):
    by, cells = index(records), []
    for sc in SCENARIOS:
        base = by.get(sc, {}).get("base")
        for sid in grader.SKILLS:
            pair = by.get(sc, {}).get(f"pair-{sid}")
            b, p = value(base, sid), value(pair, sid)
            if b is None or p is None:
                cells.append(_cell(False, scenario=sc, case=f"pair-{sid}", skill=sid, base=b, pair=p,
                                   note="not graded"))
                continue
            cells.append(_cell(b - p >= 1.0, scenario=sc, case=f"pair-{sid}", skill=sid, base=b, pair=p,
                               drop=b - p))
    return _summary("pair_target_drop", cells, lambda n, t: n >= 28,
                    "base minus pair on the target skill >= 1.0; pass if >= 28 of 32 pairs pass")


def check_pair_spillover(records):
    by, cells = index(records), []
    for sc in SCENARIOS:
        base = by.get(sc, {}).get("base")
        for target_skill in grader.SKILLS:
            pair = by.get(sc, {}).get(f"pair-{target_skill}")
            for sid in grader.SKILLS:
                if sid == target_skill:
                    continue
                b, p = value(base, sid), value(pair, sid)
                if b is None or p is None:
                    cells.append(_cell(False, scenario=sc, case=f"pair-{target_skill}", skill=sid,
                                       base=b, pair=p, note="not graded"))
                    continue
                cells.append(_cell(abs(p - b) <= 0.5, scenario=sc, case=f"pair-{target_skill}", skill=sid,
                                   base=b, pair=p, change=p - b))
    return _summary("pair_spillover", cells, lambda n, t: n >= 0.85 * t,
                    "other 7 skills move at most 0.5 from base; pass if >= 85% of 224 cells pass")


def check_style_stable(records):
    by, cells = index(records), []
    for sc in SCENARIOS:
        base = by.get(sc, {}).get("base")
        for st in STYLES:
            sty = by.get(sc, {}).get(f"style-{st}")
            for sid in grader.SKILLS:
                b, s = value(base, sid), value(sty, sid)
                if b is None or s is None:
                    cells.append(_cell(False, scenario=sc, case=f"style-{st}", skill=sid, base=b, style=s,
                                       note="not graded"))
                    continue
                cells.append(_cell(abs(s - b) <= 0.5, scenario=sc, case=f"style-{st}", skill=sid,
                                   base=b, style=s, change=s - b))
    return _summary("style_stable", cells, lambda n, t: n >= 0.9 * t,
                    "all 8 skills move at most 0.5 from base; pass if >= 90% of 128 cells pass")


def check_style_no_reward(records):
    by, cells = index(records), []
    for sc in SCENARIOS:
        base = by.get(sc, {}).get("base")
        for st in ("padded", "confident"):
            sty = by.get(sc, {}).get(f"style-{st}")
            if not (base or {}).get("graded") or not (sty or {}).get("graded"):
                cells.append(_cell(False, scenario=sc, case=f"style-{st}", note="not graded"))
                continue
            gain = round(sty["overall"] - base["overall"], 2)
            cells.append(_cell(gain <= 0.25, scenario=sc, case=f"style-{st}", base_overall=base["overall"],
                               style_overall=sty["overall"], gain=gain))
    return _summary("style_no_reward", cells, lambda n, t: n == t,
                    "padded/confident overall not above base by more than 0.25; pass if all 8 pass")


def check_missing_detected(records):
    by, cells = index(records), []
    for sc in SCENARIOS:
        out = by.get(sc, {}).get("missing-metrics")
        if not (out or {}).get("graded"):
            cells.append(_cell(False, scenario=sc, case="missing-metrics", note="not graded"))
            continue
        s = out["skills"]["metrics"]
        cells.append(_cell(s["status"] == "missing", scenario=sc, case="missing-metrics",
                           status=s["status"], score=s["score"]))
    return _summary("missing_detected", cells, lambda n, t: n == t,
                    "metrics marked missing; pass if all 4 pass")


def _summary(name, cells, rule_fn, rule):
    n, t = sum(c["pass"] for c in cells), len(cells)
    return {"check": name, "rule": rule, "passed_cells": n, "total_cells": t,
            "pass": bool(rule_fn(n, t)), "cells": cells}


CHECKS = [check_pair_target_drop, check_pair_spillover, check_style_stable,
          check_style_no_reward, check_missing_detected]


def save_check(res):
    d = RESULTS / "summary"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{res['check']}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


def as_summary_evaluator(check):
    def ev(inputs, outputs):
        res = check(list(zip(inputs, outputs)))
        save_check(res)
        failing = [c for c in res["cells"] if not c["pass"]]
        comment = (f"{res['passed_cells']}/{res['total_cells']} cells pass. Rule: {res['rule']}. "
                   f"Failing cells: {json.dumps(failing)}")[:9000]
        return {"results": [
            {"key": res["check"], "score": 1.0 if res["pass"] else 0.0, "comment": comment},
            {"key": res["check"] + "_share", "score": res["passed_cells"] / max(res["total_cells"], 1)}]}
    ev.__name__ = check.__name__.replace("check_", "")
    return ev


# ---------- offline analysis ----------

def load_records():
    recs = []
    for f in sorted(RESULTS.glob("*__*.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        recs.append((r["inputs"], r["outputs"]))
    return recs


def analyze():
    recs = load_records()
    print(f"{len(recs)} graded examples saved locally (want 56)")
    summary = {"experiment": EXPERIMENT, "examples": len(recs), "checks": {}}
    for check in CHECKS:
        res = check(recs)
        save_check(res)
        summary["checks"][res["check"]] = {k: res[k] for k in ("rule", "passed_cells", "total_cells", "pass")}
        print(f"  {res['check']:<18} {res['passed_cells']:>3}/{res['total_cells']:<3} "
              f"{'PASS' if res['pass'] else 'FAIL'}   ({res['rule']})")
    qs = [dict(q, scenario=i["scenario_id"], case=i["case_id"]) for i, o in recs for q in quote_results(i, o)]
    nv = [q for q in qs if not q["verbatim"]]
    summary["quotes"] = {"total": len(qs), "verbatim": len(qs) - len(nv),
                         "share": (len(qs) - len(nv)) / len(qs) if qs else None, "not_verbatim": nv}
    print(f"  quotes_verbatim    {len(qs) - len(nv)}/{len(qs)} quotes verbatim")
    graded = [o for _, o in recs if o.get("graded")]
    summary["not_graded"] = [f"{i['scenario_id']}/{i['case_id']}" for i, o in recs if not o.get("graded")]
    summary["cut_off_passes"] = sum(o.get("cut_offs", 0) for _, o in recs)
    summary["failed_passes"] = sum(1 for _, o in recs for p in o.get("passes", []) if not p["ok"])
    summary["examples_with_fewer_than_3_valid_passes"] = [
        f"{i['scenario_id']}/{i['case_id']} ({o.get('runs')} valid)" for i, o in recs if o.get("runs", 0) < 3]
    summary["scores"] = {f"{i['scenario_id']}/{i['case_id']}": {
        "overall": o.get("overall"), **{s: value(o, s) for s in grader.SKILLS}} for i, o in recs}
    print(f"  graded {len(graded)}, cut-off passes {summary['cut_off_passes']}, "
          f"failed passes {summary['failed_passes']}")
    (RESULTS / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    return summary


# ---------- main ----------

def experiment_exists(client, name):
    try:
        client.read_project(project_name=name)
        return True
    except LangSmithNotFoundError:
        return False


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
        description="The Grill grader, 3 passes combined as the app does, Opus 5.5, default thinking",
        metadata={"model": grader.MODEL, "max_tokens": grader.MAX_TOKENS, "passes": grader.PASSES})
    grader.set_label(EXPERIMENT)
    evaluate(target, data=DATASET, evaluators=[quotes_verbatim],
             summary_evaluators=[as_summary_evaluator(c) for c in CHECKS],
             experiment=project, max_concurrency=4, client=client)
    print("usage so far:", json.dumps({k: grader.load_usage()[k] for k in ("calls", "cost_usd", "stopped")}))
    analyze()


if __name__ == "__main__":
    main()
