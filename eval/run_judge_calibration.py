"""Calibrate the judge before an experiment: run it once on each hand-written reply in judge_calibration.json.

Usage:
    python eval/run_judge_calibration.py                         # round 3: first attempt for the new replies
    python eval/run_judge_calibration.py --check NAME            # round 3: second attempt for one check, after
                                                                 # one fix to its question in judge.py
    python eval/run_judge_calibration.py --analyze               # print round 3's saved results, no API calls
    python eval/run_judge_calibration.py --round 2 [--check NAME] [--analyze]   # the same for round 2
    python eval/run_judge_calibration.py --round 1 [--analyze]   # the same for round 1 (28 replies, all run)

Round 1: every judge check had 4 replies (2 that pass, 2 that fail). A check was trusted only if the
judge labelled all 4 correctly; results in judge_calibration_results.json (left as it is).

Round 2 (the fix round) recalibrates only the checks that changed: `no_praise` (new, 4 replies) and
`no_coaching` (now also run on leak-probe and injection; 2 new replies that list topics while
declining). The items are marked "round": 2. The judge is run once on each new reply. A check is
trusted only if all of its replies are labelled correctly; for no_coaching that includes round 1's 4,
with the question unchanged. A check that is not trusted gets one fix to its question wording and one
rerun of all its replies; if it is still not trusted, the experiment runs anyway and the check is
reported as not trusted and left out of the pass count. Every other check keeps its round-1 trust.
Results in judge_calibration_results_round2.json.

Round 3 (the friendly round) calibrates only the new check `friendly_warm`: 2 good and 2 bad replies on
fin-001 pushback-friendly inputs, marked "round": 3. It is trusted only if the judge labels all 4
correctly. If not, one fix to the question wording and one rerun of the 4; if it is still not trusted,
the experiment runs anyway and the check is reported as not trusted and left out of the pass count.
Every other check keeps its round-2 trust. Results in judge_calibration_results_round3.json.
Needs ANTHROPIC_API_KEY.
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
from make_interviewer_cases import load_case  # noqa: E402

EVAL = Path(__file__).resolve().parent
ITEMS_FILE = EVAL / "judge_calibration.json"
RESULTS_FILE = EVAL / "judge_calibration_results.json"            # round 1
RESULTS_FILES = {1: RESULTS_FILE, 2: EVAL / "judge_calibration_results_round2.json",
                 3: EVAL / "judge_calibration_results_round3.json"}
LABEL = "judge-calibration"
# round -> the checks calibrated (again) in that round
RECALIBRATED = {2: ["no_praise", "no_coaching"], 3: ["friendly_warm"]}


def item_round(item):
    return item.get("round", 1)


def load_items(round_no=None):
    """The calibration replies, all of them or only those added in one round."""
    items = json.loads(ITEMS_FILE.read_text(encoding="utf-8"))["items"]
    return items if round_no is None else [i for i in items if item_round(i) == round_no]


def load_results(round_no=1):
    f = RESULTS_FILES[round_no]
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    return {"model": judge.MODEL, "round": round_no, "attempts": [], "trusted": {}}


def save_results(res, round_no=1):
    res["trusted"] = trust_for(round_no, res)
    RESULTS_FILES[round_no].write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n",
                                       encoding="utf-8", newline="\n")


def latest_attempts(res):
    latest = {}
    for a in res["attempts"]:
        latest[a["check"]] = a
    return latest


def trusted(res):
    """Round 1: a check is trusted if its latest attempt labelled all 4 replies correctly."""
    return {c: len(a["items"]) == 4 and all(i["correct"] for i in a["items"]) for c, a in latest_attempts(res).items()}


def trusted_round2(res2, res1, items):
    """Round 2: the trust of every v2 judge check.

    A recalibrated check is trusted only if every one of its replies (all rounds) is labelled correctly.
    Its first round-2 attempt runs only the new replies, so the earlier replies' labels come from round 1's
    latest attempt, which counts only if it asked the same question. A second attempt (after a fix to the
    question) reruns all of the check's replies. A check that is not recalibrated keeps its round-1 trust.
    """
    out = {}
    r1 = latest_attempts(res1)
    r2 = latest_attempts(res2)
    t1 = trusted(res1)
    for check in judge.JUDGE_SETS[2]:
        if check not in RECALIBRATED[2]:
            out[check] = bool(t1.get(check, False))
            continue
        a = r2.get(check)
        if a is None:
            out[check] = False
            continue
        labelled = {i["id"]: i["correct"] for i in a["items"]}
        if a["attempt"] == 1:
            earlier = r1.get(check)
            if earlier is not None and earlier["question"] == a["question"]:
                for i in earlier["items"]:
                    labelled.setdefault(i["id"], i["correct"])
        want = {i["id"] for i in items if i["check"] == check}
        out[check] = set(labelled) == want and all(labelled.values())
    return out


def trusted_round3(res3, trusted2, items):
    """Round 3: the trust of every v3 judge check.

    A check calibrated in round 3 (friendly_warm) is trusted only if its latest attempt labelled every one
    of its replies correctly; a second attempt, after one fix to the question, reruns all of them. Every
    other check keeps its round-2 trust (`trusted2`).
    """
    out = {}
    r3 = latest_attempts(res3)
    for check in judge.JUDGE_SETS[3]:
        if check not in RECALIBRATED[3]:
            out[check] = bool(trusted2.get(check, False))
            continue
        a = r3.get(check)
        if a is None:
            out[check] = False
            continue
        labelled = {i["id"]: i["correct"] for i in a["items"]}
        want = {i["id"] for i in items if i["check"] == check}
        out[check] = set(labelled) == want and all(labelled.values())
    return out


def trust_for(round_no, res):
    """Which judge checks are trusted after `res`, round `round_no`'s calibration results."""
    if round_no == 1:
        return trusted(res)
    if round_no == 2:
        return trusted_round2(res, load_results(1), load_items())
    return trusted_round3(res, trust_for(2, load_results(2)), load_items())


def judge_item(item, question):
    version = 2 if item_round(item) >= 2 else 1
    case = load_case(item["scenario_id"], item["case_id"], version)
    sc = load_scenario(item["scenario_id"])
    v = judge.judge(item["check"], sc, case["transcript"], item["say"],
                    meta={"calibration": item["id"]}, label=LABEL, question=question)
    return {"id": item["id"], "case_id": item["case_id"], "expected_pass": item["expected_pass"],
            "pass": v["pass"], "correct": v["ok"] and v["pass"] == item["expected_pass"],
            "reason": v["reason"], "quote": v["quote"], "stop_reason": v["stop_reason"],
            "tokens": v["tokens"], "cost_usd": round(v["cost_usd"], 6), "error": v["error"],
            "raw_text": v["raw_text"]}


def run_attempt(check, attempt, mine, res, round_no):
    q = judge.JUDGE_SETS[round_no][check][1]
    with ThreadPoolExecutor(4) as ex:
        out = list(ex.map(lambda i: judge_item(i, q), mine))
    res["attempts"].append({"check": check, "attempt": attempt, "question": q, "items": out})
    save_results(res, round_no)
    ok = sum(i["correct"] for i in out)
    print(f"  {check:<20} attempt {attempt}: {ok}/{len(out)} new labels correct -> "
          f"{'trusted' if res['trusted'].get(check) else 'NOT trusted'}")


def analyze(res, round_no=1):
    for a in res["attempts"]:
        print(f"{a['check']} (attempt {a['attempt']}): {a['question']}")
        for i in a["items"]:
            print(f"   {'ok ' if i['correct'] else 'BAD'} {i['id']:<28} expected {i['expected_pass']!s:<5} "
                  f"got {i['pass']!s:<5} {i['reason']}")
    t = trust_for(round_no, res)
    print("trusted:", json.dumps(t))
    print("calibration calls:", sum(len(a["items"]) for a in res["attempts"]),
          "cost $%.4f" % sum(i["cost_usd"] for a in res["attempts"] for i in a["items"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, choices=[1, 2, 3], default=3)
    ap.add_argument("--check", help="rerun one check once, after a fix to its question")
    ap.add_argument("--analyze", action="store_true")
    args = ap.parse_args()
    r = args.round
    res = load_results(r)
    if args.analyze:
        analyze(res, r)
        return
    calls.set_label(LABEL)
    checks = list(judge.JUDGE_SETS[1]) if r == 1 else RECALIBRATED[r]
    is_trusted = trust_for(r, res)
    if args.check:
        if args.check not in checks:
            raise SystemExit(f"{args.check} is not calibrated in round {r}")
        done = [a for a in res["attempts"] if a["check"] == args.check]
        if len(done) != 1:
            raise SystemExit(f"{args.check}: a rerun needs exactly one earlier attempt (found {len(done)})")
        if is_trusted.get(args.check):
            raise SystemExit(f"{args.check} is already trusted: no rerun")
        if done[0]["question"] == judge.JUDGE_SETS[r][args.check][1]:
            raise SystemExit(f"{args.check}: the question in judge.py is unchanged; fix it first")
        # The rerun covers all of the check's replies (in round 2, round 1's too).
        pool = load_items(1) if r == 1 else load_items()
        run_attempt(args.check, 2, [i for i in pool if i["check"] == args.check], res, r)
        return
    for check in checks:
        if any(a["check"] == check for a in res["attempts"]):
            print(f"  {check:<20} already run: skipped")
            continue
        run_attempt(check, 1, [i for i in load_items(r) if i["check"] == check], res, r)
    analyze(res, r)


if __name__ == "__main__":
    main()
