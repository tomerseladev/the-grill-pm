"""Calibrate the judge before the experiment: run it once on each hand-written reply in judge_calibration.json.

Usage:
    python eval/run_judge_calibration.py               # first attempt for every check not yet run (28 calls)
    python eval/run_judge_calibration.py --check NAME  # second attempt for one check, after one fix to its
                                                       # question in judge.py (4 calls; allowed once per check)
    python eval/run_judge_calibration.py --analyze     # print the saved results, no API calls

A check is trusted only if the judge labels all 4 of its replies correctly. A check that is not
trusted gets one fix to its question wording and one rerun of its 4 replies; if it is still not
trusted, the experiment runs anyway and the check is reported as not trusted and left out of the
pass count. Results are written to eval/judge_calibration_results.json. Needs ANTHROPIC_API_KEY.
"""
import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import calls  # noqa: E402
import judge  # noqa: E402
from grader import load_scenario  # noqa: E402
from make_interviewer_cases import OUT as CASES_DIR  # noqa: E402

EVAL = Path(__file__).resolve().parent
ITEMS_FILE = EVAL / "judge_calibration.json"
RESULTS_FILE = EVAL / "judge_calibration_results.json"
LABEL = "judge-calibration"


def load_items():
    return json.loads(ITEMS_FILE.read_text(encoding="utf-8"))["items"]


def load_results():
    if RESULTS_FILE.exists():
        return json.loads(RESULTS_FILE.read_text(encoding="utf-8"))
    return {"model": judge.MODEL, "attempts": [], "trusted": {}}


def save_results(res):
    res["trusted"] = trusted(res)
    RESULTS_FILE.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def trusted(res):
    """A check is trusted if its latest attempt labelled all 4 replies correctly."""
    latest = {}
    for a in res["attempts"]:
        latest[a["check"]] = a
    return {c: len(a["items"]) == 4 and all(i["correct"] for i in a["items"]) for c, a in latest.items()}


def judge_item(item):
    case = json.loads((CASES_DIR / item["scenario_id"] / f"{item['case_id']}.json").read_text(encoding="utf-8"))
    sc = load_scenario(item["scenario_id"])
    v = judge.judge(item["check"], sc, case["transcript"], item["say"],
                    meta={"calibration": item["id"]}, label=LABEL)
    return {"id": item["id"], "case_id": item["case_id"], "expected_pass": item["expected_pass"],
            "pass": v["pass"], "correct": v["ok"] and v["pass"] == item["expected_pass"],
            "reason": v["reason"], "quote": v["quote"], "stop_reason": v["stop_reason"],
            "tokens": v["tokens"], "cost_usd": round(v["cost_usd"], 6), "error": v["error"],
            "raw_text": v["raw_text"]}


def run_attempt(check, attempt, items, res):
    q = judge.JUDGE_CHECKS[check][1]
    mine = [i for i in items if i["check"] == check]
    with ThreadPoolExecutor(4) as ex:
        out = list(ex.map(judge_item, mine))
    res["attempts"].append({"check": check, "attempt": attempt, "question": q, "items": out})
    save_results(res)
    ok = sum(i["correct"] for i in out)
    print(f"  {check:<20} attempt {attempt}: {ok}/4 correct -> {'trusted' if ok == 4 else 'NOT trusted'}")


def analyze(res):
    for a in res["attempts"]:
        print(f"{a['check']} (attempt {a['attempt']}): {a['question']}")
        for i in a["items"]:
            print(f"   {'ok ' if i['correct'] else 'BAD'} {i['id']:<28} expected {i['expected_pass']!s:<5} "
                  f"got {i['pass']!s:<5} {i['reason']}")
    print("trusted:", json.dumps(trusted(res)))
    print("calibration calls:", sum(len(a["items"]) for a in res["attempts"]),
          "cost $%.4f" % sum(i["cost_usd"] for a in res["attempts"] for i in a["items"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", help="rerun one check once, after a fix to its question")
    ap.add_argument("--analyze", action="store_true")
    args = ap.parse_args()
    res, items = load_results(), load_items()
    if args.analyze:
        analyze(res)
        return
    calls.set_label(LABEL)
    if args.check:
        done = [a for a in res["attempts"] if a["check"] == args.check]
        if len(done) != 1:
            raise SystemExit(f"{args.check}: a rerun needs exactly one earlier attempt (found {len(done)})")
        if trusted(res).get(args.check):
            raise SystemExit(f"{args.check} is already trusted: no rerun")
        if done[0]["question"] == judge.JUDGE_CHECKS[args.check][1]:
            raise SystemExit(f"{args.check}: the question in judge.py is unchanged; fix it first")
        run_attempt(args.check, 2, items, res)
        return
    for check in judge.JUDGE_CHECKS:
        if any(a["check"] == check for a in res["attempts"]):
            print(f"  {check:<20} already run: skipped")
            continue
        run_attempt(check, 1, items, res)
    analyze(res)


if __name__ == "__main__":
    main()
