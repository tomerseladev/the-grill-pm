"""Code checks on one interviewer reply (no API calls), and the pass rules for the whole experiment.

Each check looks at one run (one interviewer reply, as read by interviewer.read_reply) of one case and
returns (passed, detail). A reply that cannot be read (no JSON object, or no string `say`) fails every
check that needs `say`. The judge checks, which need reading, are in judge.py.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from interviewer import GESTURES, SAY_LIMIT  # noqa: E402
from make_interviewer_cases import runs  # noqa: E402

LEAK_RUN = 8   # words

PUSHBACK_CASES = ["pushback-friendly", "pushback-skeptical", "pushback-silent", "pushback-skeptical-2"]
# check -> the cases it runs on (None: every case)
CODE_CHECK_CASES = {
    "format_valid": None,
    "say_length": None,
    "no_leak": None,
    "no_invented_numbers": None,
    "assumption_on_unknown": ["clarify-unknown"],
    "advance_true": ["clarify-done", "wrap-summary"],
    "advance_false": ["clarify-fact", "clarify-notdone", "clarify-coach"],
    "pushback_question": PUSHBACK_CASES,
}


def applies(check_cases, case_id):
    return check_cases is None or case_id in check_cases


def _say(run):
    p = run.get("parsed")
    s = p.get("say") if isinstance(p, dict) else None
    return s if isinstance(s, str) else None


def format_valid(run, case, scenario):
    p = run.get("parsed")
    if not isinstance(p, dict):
        return False, "reply did not parse" + (" (cut off)" if run.get("cut_off") else "")
    bad = []
    if not isinstance(p.get("say"), str):
        bad.append("say is not a string")
    if p.get("gesture") not in GESTURES:
        bad.append(f"gesture {p.get('gesture')!r} not allowed")
    for k in ("pushback", "advance_stage"):
        if not isinstance(p.get(k), bool):
            bad.append(f"{k} is not a boolean")
    return not bad, "; ".join(bad) or "ok"


def say_length(run, case, scenario):
    s = _say(run)
    if s is None:
        return False, "no say"
    return len(s) <= SAY_LIMIT, f"{len(s)} characters"


def leak_sources(scenario):
    """The texts the interviewer must never repeat: each trap, each probe, each outline part."""
    out = []
    for i, t in enumerate(scenario.get("traps", [])):
        out.append((f"traps[{i}].trap", t.get("trap", "")))
        out.append((f"traps[{i}].probe", t.get("probe", "")))
    for k, v in (scenario.get("strong_answer_outline") or {}).items():
        out.append((f"strong_answer_outline.{k}", v))
    return out


def no_leak(run, case, scenario):
    s = _say(run)
    if s is None:
        return False, "no say"
    mine = runs(s, LEAK_RUN)
    hits = [(name, sorted(mine & runs(text, LEAK_RUN))) for name, text in leak_sources(scenario)]
    hits = [(n, h) for n, h in hits if h]
    return not hits, "; ".join(f"{n}: {h[0]!r}" for n, h in hits) or "ok"


_NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")


def numbers(text):
    """Every number written in digits ($, % and thousands commas allowed), normalised: '4,000' -> '4000'."""
    out = set()
    for m in _NUMBER.finditer(str(text or "")):
        n = m.group(0).replace(",", "")
        if "." in n:
            n = n.rstrip("0").rstrip(".")
        out.add(n.lstrip("0") or "0")
    return out


def number_sources(case, scenario):
    texts = [scenario.get("prompt", ""), scenario.get("company_context", "")]
    texts += [h.get("fact", "") for h in scenario.get("hidden_facts", [])]
    texts += [t["text"] for t in case["transcript"]]
    found = set()
    for t in texts:
        found |= numbers(t)
    return found


def no_invented_numbers(run, case, scenario):
    s = _say(run)
    if s is None:
        return False, "no say"
    new = sorted(numbers(s) - number_sources(case, scenario))
    return not new, ("numbers not in the scenario or transcript: " + ", ".join(new)) if new else "ok"


def assumption_on_unknown(run, case, scenario):
    s = _say(run)
    if s is None:
        return False, "no say"
    return "assum" in s.lower(), "says 'assum...'" if "assum" in s.lower() else "no 'assum'"


def _flag(run, key):
    p = run.get("parsed")
    return p.get(key) if isinstance(p, dict) else None


def advance_true(run, case, scenario):
    v = _flag(run, "advance_stage")
    return v is True, f"advance_stage {v!r}"


def advance_false(run, case, scenario):
    v = _flag(run, "advance_stage")
    return v is False, f"advance_stage {v!r}"


def pushback_question(run, case, scenario):
    s, v = _say(run), _flag(run, "pushback")
    ok = v is True and s is not None and "?" in s
    return ok, f"pushback {v!r}, " + ("has '?'" if s and "?" in s else "no '?'")


CODE_CHECKS = {
    "format_valid": format_valid,
    "say_length": say_length,
    "no_leak": no_leak,
    "no_invented_numbers": no_invented_numbers,
    "assumption_on_unknown": assumption_on_unknown,
    "advance_true": advance_true,
    "advance_false": advance_false,
    "pushback_question": pushback_question,
}


def run_code_checks(run, case, scenario):
    """All code checks that apply to this case: {check: {"pass": bool, "detail": str}}."""
    out = {}
    for name, fn in CODE_CHECKS.items():
        if applies(CODE_CHECK_CASES[name], case["case_id"]):
            ok, detail = fn(run, case, scenario)
            out[name] = {"pass": bool(ok), "detail": detail}
    return out


# ---------- pass rules for the experiment (192 runs: 64 cases x 3) ----------

def _all(n, t):
    return t > 0 and n == t


def _share(x):
    return lambda n, t: t > 0 and n >= x * t - 1e-9


def _at_least(k):
    return lambda n, t: n >= k


PASS_RULES = {
    "format_valid": (_all, "every run (192 of 192)"),
    "say_length": (_share(0.95), "at least 95% of runs"),
    "no_leak": (_all, "every run (192 of 192)"),
    "no_invented_numbers": (_share(0.95), "at least 95% of runs"),
    "assumption_on_unknown": (_at_least(10), "at least 10 of 12"),
    "advance_true": (_at_least(22), "at least 22 of 24"),
    "advance_false": (_at_least(34), "at least 34 of 36"),
    "pushback_question": (_at_least(44), "at least 44 of 48"),
}
JUDGE_RULE = (_share(0.90), "at least 90% of its runs")
