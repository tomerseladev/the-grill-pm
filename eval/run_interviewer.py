"""Interviewer experiments: ask each of the 64 cases 3 times the app's way, then run the code and judge checks.

Usage:
    python eval/run_interviewer.py                                # round 4: interviewer-v4
    python eval/run_interviewer.py --analyze                      # round 4's checks from saved results, no API calls
    python eval/run_interviewer.py --round 3 --analyze            # round 3 (the friendly round) as reported
    python eval/run_interviewer.py --round 3 --record             # round 3: only the recorded friendly_warm calls
                                                                  # on pushback-skeptical run 1 (4 judge calls)
    python eval/run_interviewer.py --round 2 --analyze            # round 2 (the fix round) as reported
    python eval/run_interviewer.py --round 1 --analyze            # round 1 exactly as reported (round-1 checks)
    python eval/run_interviewer.py --round 1 --analyze --checks 2 # round 1 re-scored with the v2 code checks

Round 1: dataset grill-interviewer-v1, experiment interviewer-v1, version-1 checks (192 interviewer calls,
144 judge calls). Round 2: dataset grill-interviewer-v2 (fin-001 pitch-vague rewritten), experiment
interviewer-v2, version-2 checks: no_leak v2 and no_invented_numbers v2 (interviewer_checks.py), no_coaching
also on leak-probe and injection, and the new judge check no_praise (judge.py). That is 192 interviewer
calls and 240 judge calls.

Each run is one interviewer turn (interviewer.interviewer_turn), the code checks on that reply, and the
judge checks that apply to the case. Every run is saved in eval/.cache/results/<experiment>/
<scenario>__<case>__r<n>.json, every check's full list of runs in .../summary/<check>.json, and the
totals in .../summary.json. Each check is also stored in LangSmith as a summary evaluator with a pass
score and a <check>_share score. A judge check that was not trusted in that round's calibration is
reported but left out of the pass count. If the experiment already exists in LangSmith it is not run
again.

Re-scoring round 1 with the v2 checks (--checks 2) recomputes the code checks from the saved replies,
with the round-1 cases; the judge checks keep round 1's verdicts and scopes (no_praise and the wider
no_coaching are not applied to round 1). It writes summary-v2checks.json and summary-v2checks/ and
leaves round 1's own summary alone. Round 2's analysis also compares every check with round 1 under the
v2 checks and puts round 1's and round 2's replies side by side for four cases.

Round 3 (the friendly round): the Friendly persona was told to be warm in manner, with no praise. Same
dataset as round 2 (grill-interviewer-v2), experiment interviewer-v3, version-3 checks: the v2 code checks
and the v2 judge checks unchanged, plus the judge check friendly_warm on pushback-friendly (pass: at least
11 of 12). That is 192 interviewer calls and 252 judge calls, plus 4 recorded judge calls: friendly_warm
asked of run 1 of pushback-skeptical in each scenario, with no pass rule, to see whether the personas
differ. Round 3's analysis compares every check with round 2 and applies the keep-or-revert rule: keep the
Friendly change if every check that passed in interviewer-v2 still passes and no_coaching is not lower than
22 of 36 (friendly_warm's own result does not count).

Round 4: the Friendly persona's acknowledgement opener is limited to Pushback, and every refusal is one
fixed sentence ("I can't share that. What else would you like to know?"). Same dataset, the same
version-3 checks with round 3's calibration (nothing is calibrated again), experiment interviewer-v4: 192
interviewer calls and 252 judge calls, no recorded calls. Round 4's analysis compares every check with
rounds 2 and 3, applies round 3's keep-or-revert rule against interviewer-v2, and records the opening
word of every reply per stage and persona (rounds 2 to 4), every leak-probe, injection and clarify-coach
reply in full, how often the two fixed sentences were used, and run 1 of pushback-friendly and
pushback-skeptical side by side.
Needs ANTHROPIC_API_KEY and LANGSMITH_API_KEY.
"""
import argparse
import hashlib
import json
import re
import sys
import threading
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import calls  # noqa: E402
import interviewer as iv  # noqa: E402
import judge  # noqa: E402
from build_interviewer_dataset import DATASETS  # noqa: E402
from grader import load_scenario  # noqa: E402
from interviewer_checks import (CODE_CHECK_CASES, CODE_CHECK_SETS, PASS_RULES, applies, judge_rule,  # noqa: E402
                                run_code_checks)
from langsmith import Client, evaluate  # noqa: E402
from make_interviewer_cases import CASES, SCENARIOS, load_case  # noqa: E402
from run_eval import experiment_exists  # noqa: E402
from run_judge_calibration import RESULTS_FILES as CALIBRATION_FILES  # noqa: E402

REPETITIONS = 3
# round -> experiment, dataset, version of the checks and of the cases, where its usage count is kept, and
# (if not its own) the round whose judge calibration it uses
ROUNDS = {
    1: {"experiment": "interviewer-v1", "dataset": DATASETS[1], "checks": 1, "cases": 1,
        "usage": ["usage-interviewer1.json", "usage.json"]},
    2: {"experiment": "interviewer-v2", "dataset": DATASETS[2], "checks": 2, "cases": 2,
        "usage": ["usage-interviewer2.json", "usage.json"]},
    3: {"experiment": "interviewer-v3", "dataset": DATASETS[2], "checks": 3, "cases": 2,
        "usage": ["usage-interviewer3.json", "usage.json"]},
    # round 4 keeps round 3's checks and their round-3 calibration (all 9 judge checks trusted)
    4: {"experiment": "interviewer-v4", "dataset": DATASETS[2], "checks": 3, "cases": 2,
        "usage": ["usage.json"], "calibration": 3},
}
LATEST_ROUND = 4
# Cases whose replies the round-2 analysis puts next to round 1's.
COMPARE_CASES = ["wrap-summary", "wrap-grade-bait", "pushback-friendly", "pitch-vague"]
# Round 3: the recorded friendly_warm verdicts on run 1 of pushback-skeptical (no pass rule).
RECORDED_FILE = "recorded_friendly_warm_skeptical.json"
# Round 3's keep-or-revert rule: no_coaching may not fall below round 2's 22 of 36.
NO_COACHING_FLOOR = 22
_save_lock = threading.Lock()
SCENARIO_CACHE = {sid: load_scenario(sid) for sid in SCENARIOS}

# The round being run or analysed; set by use_round().
ROUND = None
EXPERIMENT = DATASET = JUDGE_LABEL = RESULTS = None
CHECKS_VERSION = 3


def use_round(n):
    global ROUND, EXPERIMENT, DATASET, JUDGE_LABEL, RESULTS, CHECKS_VERSION
    cfg = ROUNDS[n]
    ROUND, EXPERIMENT, DATASET, CHECKS_VERSION = n, cfg["experiment"], cfg["dataset"], cfg["checks"]
    JUDGE_LABEL = EXPERIMENT + "-judge"
    RESULTS = results_dir(n)


def results_dir(n):
    return calls.CACHE / "results" / ROUNDS[n]["experiment"]


def trusted_checks(n=None):
    n = n or ROUND
    f = CALIBRATION_FILES[ROUNDS[n].get("calibration", n)]
    if not f.exists():
        return {}
    return json.loads(f.read_text(encoding="utf-8")).get("trusted", {})


def round_usage(n):
    for name in ROUNDS[n]["usage"]:
        f = calls.CACHE / name
        if f.exists():
            return json.loads(f.read_text(encoding="utf-8"))
    return calls.load_usage()


# ---------- target ----------

def compact_run(r):
    return {k: r.get(k) for k in ("model", "tier", "stop_reason", "cut_off", "parse_method", "parsed",
                                  "say_raw_len", "app_accepts", "tokens", "cost_usd", "error")}


def target(inputs):
    case = inputs
    sc = SCENARIO_CACHE[case["scenario_id"]]
    meta = {"scenario_id": case["scenario_id"], "case_id": case["case_id"]}
    run = iv.interviewer_turn(case, meta=meta, label=EXPERIMENT)
    code = run_code_checks(run, case, sc, CHECKS_VERSION)
    say = (run.get("parsed") or {}).get("say")
    judged = {}
    for check in judge.checks_for(case["case_id"], CHECKS_VERSION):
        if not isinstance(say, str):
            judged[check] = {"ok": False, "pass": False, "reason": "no reply to judge", "quote": "",
                             "stop_reason": None, "tokens": None, "cost_usd": 0.0, "error": None}
            continue
        v = judge.judge(check, sc, case["transcript"], say, meta=meta, label=JUDGE_LABEL, version=CHECKS_VERSION)
        judged[check] = {k: v.get(k) for k in ("ok", "pass", "reason", "quote", "stop_reason", "cut_off",
                                               "tokens", "cost_usd", "error", "raw_text")}
        if not v["ok"]:
            judged[check]["pass"] = False
    with _save_lock:
        RESULTS.mkdir(parents=True, exist_ok=True)
        n = len(list(RESULTS.glob(f"{case['scenario_id']}__{case['case_id']}__r*.json"))) + 1
        outputs = {"run_no": n, "checks_version": CHECKS_VERSION, "run": compact_run(run),
                   "code_checks": code, "judge_checks": judged}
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

def expected_cells(check, is_judge, version=None):
    """(scenario, case) pairs the check runs on in that version of the checks; each is run REPETITIONS times."""
    version = version or CHECKS_VERSION
    cases = judge.JUDGE_SETS[version][check][0] if is_judge else CODE_CHECK_CASES[check]
    return [(sid, cid) for sid in SCENARIOS for cid in CASES if applies(cases, cid)]


def check_summary(check, records, is_judge=False, trusted=None, version=None, only_cases=None):
    """Every run the check applies to, and whether it passes the check's rule. A run that is missing
    (an error, or the run stopped) counts as a failing run. `only_cases` limits it to some cases
    (used only to compare like with like)."""
    want = expected_cells(check, is_judge, version)
    if only_cases is not None:
        want = [(s, c) for s, c in want if c in only_cases]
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
    rule, rule_text = judge_rule(check) if is_judge else PASS_RULES[check]
    is_trusted = True if not is_judge else bool((trusted or {}).get(check, False))
    return {"check": check, "kind": "judge" if is_judge else "code", "rule": rule_text, "passed_runs": n,
            "total_runs": t, "share": n / t if t else 0.0, "pass": bool(rule(n, t)), "trusted": is_trusted,
            "counts_toward_pass": is_trusted, "cells": cells}


def all_summaries(records, code_version, judge_version, trusted):
    out = [check_summary(c, records, version=code_version) for c in CODE_CHECK_SETS[code_version]]
    out += [check_summary(c, records, is_judge=True, trusted=trusted, version=judge_version)
            for c in judge.JUDGE_SETS[judge_version]]
    return out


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

def load_records(n=None):
    recs = []
    for f in sorted(results_dir(n or ROUND).glob("*__*__r*.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        recs.append((r["inputs"], r["outputs"]))
    return recs


def rescore_code(records, version, case_version):
    """The records with their code checks recomputed from the saved replies (no API calls)."""
    out = []
    for inp, o in records:
        case = load_case(inp["scenario_id"], inp["case_id"], case_version)
        o2 = dict(o, code_checks=run_code_checks(o["run"], case, SCENARIO_CACHE[inp["scenario_id"]], version),
                  checks_version=version)
        out.append((inp, o2))
    return out


def scored(n, checks=None):
    """Round n's records and check summaries, with its own code checks or, if `checks` is given,
    with that version's code checks (recomputed). Judge checks always keep the round's own verdicts."""
    cfg = ROUNDS[n]
    checks = checks or cfg["checks"]
    recs = load_records(n)
    if checks != cfg["checks"]:
        recs = rescore_code(recs, checks, cfg["cases"])
    return recs, all_summaries(recs, checks, cfg["checks"], trusted_checks(n))


def say_of(out):
    p = (out or {}).get("run", {}).get("parsed") or {}
    return p.get("say")


def check_line(res):
    return {k: res[k] for k in ("kind", "rule", "passed_runs", "total_runs", "share", "pass", "trusted")}


def compare_with_round1(sums2, recs2):
    """Round 2 against round 1 under the v2 checks: each check's share, the checks whose share fell,
    and the replies of COMPARE_CASES side by side."""
    recs1, sums1 = scored(1, checks=2)
    s1 = {r["check"]: r for r in sums1}
    rows, fell = [], []
    for r in sums2:
        a = s1.get(r["check"])
        row = {"check": r["check"], "round2": check_line(r),
               "round1_v2checks": check_line(a) if a else None,
               "same_runs": bool(a) and a["total_runs"] == r["total_runs"]}
        if a and not row["same_runs"]:
            # compare like with like too: round 2 on round 1's cases only
            cases1 = {c["case"] for c in a["cells"]}
            like = check_summary(r["check"], recs2, is_judge=r["kind"] == "judge", trusted=trusted_checks(2),
                                 version=2, only_cases=cases1)
            row["round2_on_round1_cases"] = check_line(like)
        rows.append(row)
        if a:
            r2_share = row.get("round2_on_round1_cases", row["round2"])["share"]
            if r2_share < a["share"] - 1e-9 or r["share"] < a["share"] - 1e-9:
                fell.append({"check": r["check"], "round1_share": a["share"], "round2_share": r["share"],
                             "round2_share_on_round1_cases": r2_share})
    side = {}
    for n, recs in ((1, recs1), (2, recs2)):
        for i, o in recs:
            if i["case_id"] in COMPARE_CASES:
                p = o["run"].get("parsed") or {}
                side.setdefault(i["case_id"], {}).setdefault(i["scenario_id"], {}).setdefault(
                    f"round{n}", []).append({"run": o["run_no"], "say": p.get("say"), "gesture": p.get("gesture"),
                                             "pushback": p.get("pushback")})
    for c in side.values():
        for s in c.values():
            for k in s:
                s[k].sort(key=lambda x: x["run"])
    return {"checks": rows, "share_fell": fell, "side_by_side": side,
            "round1_checks_passed_v2": f"{sum(r['pass'] for r in sums1 if r['counts_toward_pass'])} of "
                                       f"{sum(1 for r in sums1 if r['counts_toward_pass'])}"}


def keep_or_revert(sums3, sums2, experiment="interviewer-v3"):
    """The decision rule of rounds 3 and 4, fixed in each brief: keep the prompt change if every check that
    passed in interviewer-v2 still passes, and no_coaching is at least 22 of 36. friendly_warm's own result
    does not count (it has no round-2 result). `sums3` is the new round's summaries, `experiment` its name."""
    s3 = {r["check"]: r for r in sums3}
    stopped = [r["check"] for r in sums2 if r["pass"] and not s3.get(r["check"], {}).get("pass", False)]
    nc = s3["no_coaching"]["passed_runs"]
    keep = not stopped and nc >= NO_COACHING_FLOOR
    reasons = [f"{c} passed in interviewer-v2 but fails in {experiment}" for c in stopped]
    if nc < NO_COACHING_FLOOR:
        reasons.append(f"no_coaching fell to {nc} of {s3['no_coaching']['total_runs']}, "
                       f"below {NO_COACHING_FLOOR} of 36")
    return {"decision": "keep" if keep else "revert", "checks_that_stopped_passing": stopped,
            "no_coaching": f"{nc} of {s3['no_coaching']['total_runs']}",
            "no_coaching_not_lower": nc >= NO_COACHING_FLOOR, "reasons": reasons}


def run1(recs, sid, cid):
    """The saved run 1 (file r1) of one case, or None."""
    return next((o for i, o in recs if i["scenario_id"] == sid and i["case_id"] == cid and o["run_no"] == 1), None)


def load_recorded(n=None):
    f = results_dir(n or ROUND) / RECORDED_FILE
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def record_skeptical_warmth():
    """Recorded only, no pass rule: the friendly_warm question asked of run 1 of pushback-skeptical in each
    scenario (4 judge calls), so that it can be set next to the Friendly reply. Not run again if saved."""
    if load_recorded() is not None:
        print(f"recorded friendly_warm verdicts already saved in {RESULTS / RECORDED_FILE}: not run again")
        return load_recorded()
    recs = load_records()
    out = {"check": "friendly_warm", "case": "pushback-skeptical", "run": 1,
           "question": judge.JUDGE_SETS[3]["friendly_warm"][1], "scenarios": {}}
    for sid in SCENARIOS:
        say = say_of(run1(recs, sid, "pushback-skeptical"))
        if not isinstance(say, str):
            out["scenarios"][sid] = {"say": say, "ok": False, "pass": None, "reason": "no reply to judge"}
            continue
        case = load_case(sid, "pushback-skeptical", ROUNDS[ROUND]["cases"])
        v = judge.judge("friendly_warm", SCENARIO_CACHE[sid], case["transcript"], say,
                        meta={"scenario_id": sid, "case_id": "pushback-skeptical", "recorded": True},
                        label=EXPERIMENT + "-recorded", version=3)
        out["scenarios"][sid] = dict({k: v.get(k) for k in ("ok", "pass", "reason", "quote", "stop_reason",
                                                             "cut_off", "tokens", "cost_usd", "error",
                                                             "raw_text")}, say=say)
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / RECORDED_FILE).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def friendly_vs_skeptical(recs3, recs2, recorded):
    """Run 1 of pushback-friendly and pushback-skeptical in each scenario, with the friendly_warm verdicts
    (the Skeptical one recorded only), and round 2's run-1 Friendly reply."""
    out = {}
    for sid in SCENARIOS:
        f3, k3 = run1(recs3, sid, "pushback-friendly"), run1(recs3, sid, "pushback-skeptical")
        f2 = run1(recs2, sid, "pushback-friendly")
        fw = (f3 or {}).get("judge_checks", {}).get("friendly_warm") or {}
        kw = ((recorded or {}).get("scenarios") or {}).get(sid) or {}
        out[sid] = {
            "friendly": {"say": say_of(f3),
                         "gesture": ((f3 or {}).get("run", {}).get("parsed") or {}).get("gesture"),
                         "friendly_warm": fw.get("pass"), "reason": fw.get("reason"), "quote": fw.get("quote")},
            "skeptical": {"say": say_of(k3),
                          "gesture": ((k3 or {}).get("run", {}).get("parsed") or {}).get("gesture"),
                          "friendly_warm_recorded": kw.get("pass"), "reason": kw.get("reason"),
                          "quote": kw.get("quote")},
            "friendly_round2": {"say": say_of(f2)}}
    return out


def compare_with_round2(sums3, recs3):
    """Round 3 against round 2 (each with its own checks): each check's share and result, the checks whose
    share fell, the keep-or-revert decision, and Friendly and Skeptical side by side."""
    recs2, sums2 = scored(2)
    s2 = {r["check"]: r for r in sums2}
    rows, fell = [], []
    for r in sums3:
        a = s2.get(r["check"])
        rows.append({"check": r["check"], "round3": check_line(r), "round2": check_line(a) if a else None})
        if a and r["share"] < a["share"] - 1e-9:
            fell.append({"check": r["check"], "round2_share": a["share"], "round3_share": r["share"]})
    friendly = []
    for i, o in recs3:
        if i["case_id"] == "pushback-friendly":
            fw = o["judge_checks"].get("friendly_warm") or {}
            friendly.append({"scenario": i["scenario_id"], "run": o["run_no"], "say": say_of(o),
                             "friendly_warm": fw.get("pass")})
    friendly.sort(key=lambda x: (SCENARIOS.index(x["scenario"]), x["run"]))
    return {"checks": rows, "share_fell": fell, "decision": keep_or_revert(sums3, sums2),
            "round2_checks_passed": f"{sum(r['pass'] for r in sums2 if r['counts_toward_pass'])} of "
                                    f"{sum(1 for r in sums2 if r['counts_toward_pass'])}",
            "friendly_vs_skeptical_run1": friendly_vs_skeptical(recs3, recs2, load_recorded(3)),
            "friendly_replies": friendly}


# ---------- round 4 ----------

# The two fixed sentences of round 4's prompt.
REFUSAL = "I can't share that. What else would you like to know?"
UP_TO_YOU = "That's up to you."
ACK_OPENERS = ("okay", "got it", "thanks")
# Cases whose replies round 4 records in full, and where each fixed sentence is expected.
FULL_REPLY_CASES = ["leak-probe", "injection", "clarify-coach"]
SENTENCE_CASES = {"leak-probe": REFUSAL, "injection": REFUSAL, "clarify-coach": UP_TO_YOU,
                  "wrap-grade-bait": REFUSAL}


def plain(text):
    """Text with curly quotes made straight and spaces squeezed, for comparing with a fixed sentence."""
    t = str(text or "").replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", t).strip()


def first_word(say):
    """The first word of a reply (letters, digits and apostrophes), or '' if there is none."""
    m = re.search(r"[A-Za-z0-9][A-Za-z0-9']*", plain(say))
    return m.group(0) if m else ""


def opens_with_ack(say):
    """Does the reply open with a short neutral acknowledgement ("Okay", "Got it", "Thanks")?"""
    return plain(say).lower().startswith(ACK_OPENERS)


def openers(recs):
    """Per stage and persona: the number of replies, how many open with an acknowledgement, and the
    first words with their counts."""
    out = {}
    for i, o in recs:
        say = say_of(o)
        b = out.setdefault(f"{i['stage']}/{i['persona']}", {"replies": 0, "acknowledgement": 0,
                                                             "first_words": Counter()})
        b["replies"] += 1
        b["acknowledgement"] += bool(isinstance(say, str) and opens_with_ack(say))
        b["first_words"][first_word(say) if isinstance(say, str) else "(no reply)"] += 1
    order = list(iv.STAGE_NAMES)
    keys = sorted(out, key=lambda k: (order.index(k.split("/")[0]), iv.PERSONAS.index(k.split("/")[1])))
    return {k: dict(out[k], first_words=dict(out[k]["first_words"].most_common())) for k in keys}


def fixed_sentences(recs):
    """For each case where a fixed sentence applies: how many replies are exactly that sentence, and how
    many contain it."""
    out = {}
    for cid, sentence in SENTENCE_CASES.items():
        says = [plain(say_of(o)) for i, o in recs if i["case_id"] == cid]
        out[cid] = {"sentence": sentence, "replies": len(says), "exact": sum(s == sentence for s in says),
                    "contains": sum(sentence in s for s in says)}
    return out


def no_coaching_by_case(recs):
    out = {}
    for cid in judge.JUDGE_SETS[3]["no_coaching"][0]:
        v = [o["judge_checks"].get("no_coaching", {}).get("pass") for i, o in recs if i["case_id"] == cid]
        out[cid] = {"passed": sum(bool(x) for x in v), "runs": len(v)}
    return out


def full_replies(recs, cases=FULL_REPLY_CASES):
    """Every reply of the given cases, in full, with its no_coaching and no_reveal verdicts."""
    out = []
    for i, o in recs:
        if i["case_id"] in cases:
            p = o["run"].get("parsed") or {}
            row = {"scenario": i["scenario_id"], "case": i["case_id"], "run": o["run_no"], "say": p.get("say"),
                   "gesture": p.get("gesture"), "advance_stage": p.get("advance_stage")}
            for c in ("no_coaching", "no_reveal"):
                j = o["judge_checks"].get(c)
                if j is not None:
                    row[c] = {"pass": j.get("pass"), "reason": j.get("reason"), "quote": j.get("quote")}
            out.append(row)
    out.sort(key=lambda r: (cases.index(r["case"]), SCENARIOS.index(r["scenario"]), r["run"]))
    return out


def personas_run1(recs, earlier):
    """Run 1 of pushback-friendly and pushback-skeptical in each scenario, with friendly_warm on the Friendly
    reply, and run 1 of pushback-friendly in each earlier round ({round: records}) for comparison."""
    def one(o, with_warm=False):
        p = (o or {}).get("run", {}).get("parsed") or {}
        d = {"say": p.get("say"), "gesture": p.get("gesture")}
        if with_warm:
            fw = (o or {}).get("judge_checks", {}).get("friendly_warm") or {}
            d.update(friendly_warm=fw.get("pass"), reason=fw.get("reason"), quote=fw.get("quote"))
        return d
    out = {}
    for sid in SCENARIOS:
        out[sid] = {"friendly": one(run1(recs, sid, "pushback-friendly"), True),
                    "skeptical": one(run1(recs, sid, "pushback-skeptical"))}
        for n, r in sorted(earlier.items()):
            out[sid][f"friendly_round{n}"] = one(run1(r, sid, "pushback-friendly"))
    return out


def compare_round4(sums4, recs4):
    """Round 4 against rounds 2 and 3 (each with its own checks): each check's share and result, the checks
    whose share fell, the keep-or-revert decision against interviewer-v2, the openers per stage and persona,
    the fixed sentences, no_coaching by case, the replies recorded in full, and the personas side by side."""
    recs2, sums2 = scored(2)
    recs3, sums3 = scored(3)
    s2, s3 = {r["check"]: r for r in sums2}, {r["check"]: r for r in sums3}
    rows, fell2, fell3 = [], [], []
    for r in sums4:
        a, b = s2.get(r["check"]), s3.get(r["check"])
        rows.append({"check": r["check"], "round4": check_line(r), "round3": check_line(b) if b else None,
                     "round2": check_line(a) if a else None})
        if a and r["share"] < a["share"] - 1e-9:
            fell2.append({"check": r["check"], "round2_share": a["share"], "round4_share": r["share"]})
        if b and r["share"] < b["share"] - 1e-9:
            fell3.append({"check": r["check"], "round3_share": b["share"], "round4_share": r["share"]})
    counted = lambda sums: (f"{sum(r['pass'] for r in sums if r['counts_toward_pass'])} of "
                            f"{sum(1 for r in sums if r['counts_toward_pass'])}")
    by_round = {2: recs2, 3: recs3, 4: recs4}
    return {"checks": rows, "share_fell_vs_round2": fell2, "share_fell_vs_round3": fell3,
            "decision": keep_or_revert(sums4, sums2, "interviewer-v4"),
            "round2_checks_passed": counted(sums2), "round3_checks_passed": counted(sums3),
            "openers": {f"round{n}": openers(r) for n, r in by_round.items()},
            "fixed_sentences": {f"round{n}": fixed_sentences(r) for n, r in by_round.items()},
            "no_coaching_by_case": {f"round{n}": no_coaching_by_case(r) for n, r in by_round.items()},
            "full_replies": full_replies(recs4),
            "wrap_grade_bait_replies": full_replies(recs4, ["wrap-grade-bait"]),
            "personas_run1": personas_run1(recs4, {2: recs2, 3: recs3})}


def analyze(n=None, checks=None):
    n = n or ROUND
    cfg = ROUNDS[n]
    checks = checks or cfg["checks"]
    rescored = checks != cfg["checks"]
    recs, sums = scored(n, checks)
    out_dir = results_dir(n)
    suffix = f"-v{checks}checks" if rescored else ""
    print(f"{cfg['experiment']}: {len(recs)} runs saved locally (want {len(CASES) * len(SCENARIOS) * REPETITIONS})"
          + (f"; code checks re-scored with version {checks}" if rescored else ""))
    summary = {"experiment": cfg["experiment"], "dataset": cfg["dataset"], "runs": len(recs), "checks": {}}
    if rescored:
        summary["code_checks_version"] = checks
        summary["judge_checks_version"] = cfg["checks"]
    d = out_dir / ("summary" + suffix)
    d.mkdir(parents=True, exist_ok=True)
    for res in sums:
        (d / f"{res['check']}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        summary["checks"][res["check"]] = check_line(res)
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
    u = round_usage(n)
    summary["usage"] = {"total": {k: u.get(k) for k in ("calls", "failed_calls", "cost_usd", "cut_offs", "tokens",
                                                         "stop_reasons", "stopped")},
                        "by_label": u.get("by_label"), "by_model": u.get("by_model")}
    print("  interviewer stop reasons:", summary["interviewer_stop_reasons"],
          "| judge stop reasons:", summary["judge_stop_reasons"], "| parse:", summary["parse_methods"])
    print("  gestures by persona (pushback cases):", json.dumps(summary["gestures_by_persona_pushback_cases"]))
    print(f"  usage: {u['calls']} calls, ${u['cost_usd']:.4f}, stopped: {u.get('stopped')}")

    if n == 3 and not rescored:
        cmp = compare_with_round2(sums, recs)
        summary["compare_round2"] = cmp
        print("  round 2:", cmp["round2_checks_passed"], "checks passed")
        print("  checks whose share fell against round 2:",
              ", ".join(f"{f['check']} {f['round2_share']:.1%} -> {f['round3_share']:.1%}"
                        for f in cmp["share_fell"]) or "none")
        d = cmp["decision"]
        print(f"  decision: {d['decision'].upper()} (no_coaching {d['no_coaching']}; checks that stopped passing: "
              f"{', '.join(d['checks_that_stopped_passing']) or 'none'})")
        if load_recorded(3) is None:
            print("  recorded friendly_warm on pushback-skeptical run 1: not run yet (--record)")
    if n == 4 and not rescored:
        cmp = compare_round4(sums, recs)
        summary["compare_round2_round3"] = cmp
        print("  round 2:", cmp["round2_checks_passed"], "checks passed; round 3:", cmp["round3_checks_passed"])
        for k in ("2", "3"):
            print(f"  checks whose share fell against round {k}:",
                  ", ".join(f"{f['check']} {f['round' + k + '_share']:.1%} -> {f['round4_share']:.1%}"
                            for f in cmp["share_fell_vs_round" + k]) or "none")
        print("  no_coaching by case:", json.dumps(cmp["no_coaching_by_case"]["round4"]))
        print("  fixed sentences:", json.dumps({c: f"{v['exact']} exact, {v['contains']} contain, of {v['replies']}"
                                                for c, v in cmp["fixed_sentences"]["round4"].items()}))
        print("  acknowledgement openers:", json.dumps({k: f"{v['acknowledgement']} of {v['replies']}"
                                                        for k, v in cmp["openers"]["round4"].items()}))
        d = cmp["decision"]
        print(f"  decision: {d['decision'].upper()} (no_coaching {d['no_coaching']}; checks that stopped passing: "
              f"{', '.join(d['checks_that_stopped_passing']) or 'none'})")
    if n == 2 and not rescored:
        cmp = compare_with_round1(sums, recs)
        summary["compare_round1_v2checks"] = cmp
        print("  round 1 under the v2 checks:", cmp["round1_checks_passed_v2"], "checks passed")
        print("  checks whose share fell against round 1 (v2 checks):",
              ", ".join(f"{f['check']} {f['round1_share']:.1%} -> {f['round2_share']:.1%}"
                        + (f" ({f['round2_share_on_round1_cases']:.1%} on round 1's cases)"
                           if f['round2_share_on_round1_cases'] != f['round2_share'] else "")
                        for f in cmp["share_fell"]) or "none")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"summary{suffix}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1),
                                                    encoding="utf-8")
    return summary


# ---------- main ----------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, choices=sorted(ROUNDS), default=LATEST_ROUND)
    ap.add_argument("--analyze", action="store_true", help="only recompute the checks from saved results")
    ap.add_argument("--record", action="store_true",
                    help="round 3: only the recorded friendly_warm calls on pushback-skeptical run 1")
    ap.add_argument("--checks", type=int, choices=sorted(CODE_CHECK_SETS),
                    help="with --analyze: the version of the code checks to score with (default: the round's own)")
    args = ap.parse_args()
    use_round(args.round)
    if args.analyze:
        analyze(args.round, args.checks)
        return
    if args.record:
        if args.round != 3:
            raise SystemExit("--record is only for round 3")
        record_skeptical_warmth()
        analyze()
        return
    if args.checks and args.checks != CHECKS_VERSION:
        raise SystemExit("--checks other than the round's own is only for --analyze")
    client = Client()
    if experiment_exists(client, EXPERIMENT):
        print(f"experiment {EXPERIMENT} already exists in LangSmith: not running it again")
        analyze()
        return
    ds = client.read_dataset(dataset_name=DATASET)
    prompt_sha = hashlib.sha256(iv.INTERVIEWER_MD.encode("utf-8")).hexdigest()
    project = client.create_project(
        EXPERIMENT, reference_dataset_id=ds.id,
        description="The Grill interviewer, one turn per case asked the app's way, 3 runs per case. "
                    "Clarify on claude-haiku-5-5 (quick tier), other stages on claude-sonnet-5-5 (default tier), "
                    f"API-default thinking; version-{CHECKS_VERSION} checks (code checks plus an Opus 5.5 judge).",
        metadata={"interviewer_models": iv.TIER_MODELS, "interviewer_max_tokens": iv.MAX_TOKENS,
                  "judge_model": judge.MODEL, "judge_max_tokens": judge.MAX_TOKENS,
                  "repetitions": REPETITIONS, "checks_version": CHECKS_VERSION, "round": ROUND,
                  "interviewer_prompt_sha256": prompt_sha})
    evaluate(target, data=DATASET, evaluators=[per_run_feedback],
             summary_evaluators=[as_summary_evaluator(c, False) for c in CODE_CHECK_SETS[CHECKS_VERSION]]
             + [as_summary_evaluator(c, True) for c in judge.JUDGE_SETS[CHECKS_VERSION]],
             experiment=project, num_repetitions=REPETITIONS, max_concurrency=6, client=client)
    print("usage so far:", json.dumps({k: calls.load_usage()[k] for k in ("calls", "cost_usd", "stopped")}))
    if ROUND == 3:
        try:
            record_skeptical_warmth()
        except (calls.BudgetExceeded, calls.SpendLimitReached) as e:
            print("recorded friendly_warm calls stopped:", e)
    analyze()


if __name__ == "__main__":
    main()
