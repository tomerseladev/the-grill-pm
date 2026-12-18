"""Grader client that grades a transcript the way the app does.

It copies `grade()` in artifact/template.html: the same single user message,
3 passes per transcript, and the same rules for combining the passes. Every
Anthropic call is counted, with its tokens and cost, in eval/.cache/usage.json.
Round 2 starts that count again at 0 (round 1's count is kept in usage-round1.json),
and the run stops at 120 calls or $10 (see docs/briefs/2026-12-18-brief-grader-tests-round2.md;
round 1 used 450 calls and $18).

Keys are read only from the environment: ANTHROPIC_API_KEY and LANGSMITH_API_KEY.
"""
import json
import math
import os
import random
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("LANGSMITH_TRACING", "true")
os.environ.setdefault("LANGSMITH_PROJECT", "grill-grader-tests")

import anthropic  # noqa: E402
import langsmith.env as _ls_env  # noqa: E402
from langsmith import traceable  # noqa: E402
from langsmith.wrappers import wrap_anthropic  # noqa: E402

# LangSmith's evaluate() copies git info into experiment metadata, including the last
# commit's author name and email. Keep personal details out of LangSmith.
_git_info = _ls_env.get_git_info


def _git_info_without_author(remote="origin"):
    info = dict(_git_info(remote) or {})
    info.pop("author_name", None)
    info.pop("author_email", None)
    return info


_ls_env.get_git_info = _git_info_without_author

EVAL = Path(__file__).resolve().parent
REPO = EVAL.parent
CACHE = EVAL / ".cache"
USAGE_FILE = CACHE / "usage.json"
CALLS_LOG = CACHE / "calls.jsonl"

# The app asks for the platform's "complex" tier without naming a model; Opus 5.5 is assumed.
MODEL = "claude-opus-5-5"
# A test setting: the app sets no limit of its own. High so thinking does not cut replies off.
MAX_TOKENS = 16000
# Round 2 caps (round 1: 450 calls, $18).
CALL_CAP = 120
COST_CAP = 10.0
# Dollars per million tokens, Opus 5.5.
PRICES = {"input": 4.0, "output": 20.0, "cache_write": 5.0, "cache_read": 0.20}
# Expected cost of a call before any call has finished; after that, the running average.
# A call starts only if the spend so far plus this much for it and for each call still in
# flight stays under the cost cap, so 4 calls at once do not carry the total past it.
FIRST_CALL_ESTIMATE = 0.10
RETRIES = 3
PASSES = 3


def _read_text(path):
    # Text mode turns CRLF into LF, as artifact/build.py does when it embeds these files.
    with open(path, encoding="utf-8") as f:
        return f.read()


GRADER_MD = _read_text(REPO / "prompts" / "grader.md")
RUBRIC = json.loads(_read_text(REPO / "rubric" / "rubric.json"))
SKILLS = [c["id"] for c in RUBRIC["criteria"]]


def js_json(obj):
    """JSON the way JavaScript's JSON.stringify writes it."""
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def load_scenario(scenario_id):
    hits = list((REPO / "scenarios").glob(f"*/{scenario_id}.json"))
    if len(hits) != 1:
        raise FileNotFoundError(f"scenario {scenario_id}: found {len(hits)} files")
    return json.loads(_read_text(hits[0]))


def transcript_text(turns):
    return "\n".join("[" + t["stage"] + "] " + t["who"] + ": " + t["text"] for t in turns)


def build_message(turns, scenario):
    """Return the app's single prompt string and the same text as two cacheable blocks."""
    full = ("# Instructions\n" + GRADER_MD + "\n\n# Rubric\n" + js_json(RUBRIC)
            + "\n\n# Scenario JSON\n" + js_json(scenario)
            + "\n\n# Transcript\n" + transcript_text(turns)
            + "\n\nReturn the single JSON object only.")
    head = ("# Instructions\n" + GRADER_MD + "\n\n# Rubric\n" + js_json(RUBRIC)
            + "\n\n# Scenario JSON\n" + js_json(scenario) + "\n\n")
    tail = "# Transcript\n" + transcript_text(turns) + "\n\nReturn the single JSON object only."
    assert head + tail == full, "cache split changed the prompt"
    blocks = [{"type": "text", "text": head, "cache_control": {"type": "ephemeral"}},
              {"type": "text", "text": tail}]
    return full, blocks


# ---------- usage and spending cap ----------

class BudgetExceeded(RuntimeError):
    """The call cap or the cost cap was reached."""


class SpendLimitReached(RuntimeError):
    """The account's spend limit refused a call. Not retried: the run stops."""


_lock = threading.Lock()
_inflight = 0
_label = "adhoc"


def set_label(label):
    """Name the experiment that the following calls belong to (for the usage breakdown)."""
    global _label
    _label = label


def _empty_bucket():
    return {"calls": 0, "failed_calls": 0, "cost_usd": 0.0, "cut_offs": 0,
            "tokens": {"input": 0, "output": 0, "cache_write": 0, "cache_read": 0},
            "stop_reasons": {}}


def load_usage():
    if USAGE_FILE.exists():
        return json.loads(USAGE_FILE.read_text(encoding="utf-8"))
    u = _empty_bucket()
    u.update({"by_label": {}, "stopped": None})
    return u


def _save_usage(u):
    CACHE.mkdir(parents=True, exist_ok=True)
    tmp = USAGE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(u, indent=2), encoding="utf-8")
    os.replace(tmp, USAGE_FILE)


def _stop(u, reason):
    if not u.get("stopped"):
        u["stopped"] = {"reason": reason, "at": datetime.now(timezone.utc).isoformat(),
                        "calls": u["calls"], "cost_usd": round(u["cost_usd"], 4)}


def _reserve():
    """Count one call before it is sent, or refuse it if a cap is reached."""
    global _inflight
    with _lock:
        u = load_usage()
        if u.get("stopped"):
            raise BudgetExceeded(f"run already stopped: {u['stopped']['reason']}")
        if u["calls"] >= CALL_CAP:
            _stop(u, f"call cap: {CALL_CAP} calls reached")
            _save_usage(u)
            raise BudgetExceeded(u["stopped"]["reason"])
        done = u["calls"] - _inflight
        per_call = u["cost_usd"] / done if done > 0 and u["cost_usd"] > 0 else FIRST_CALL_ESTIMATE
        if u["cost_usd"] + (_inflight + 1) * per_call >= COST_CAP:
            _stop(u, f"cost cap: ${u['cost_usd']:.2f} spent; with the calls in flight the next "
                     f"call would reach ${COST_CAP:.2f}")
            _save_usage(u)
            raise BudgetExceeded(u["stopped"]["reason"])
        u["calls"] += 1
        b = u["by_label"].setdefault(_label, _empty_bucket())
        b["calls"] += 1
        _inflight += 1
        _save_usage(u)


def call_cost(tokens):
    return sum(tokens[k] * PRICES[k] for k in PRICES) / 1e6


def _record(resp=None, error=None, meta=None):
    """Add a finished call's tokens and cost to the totals and the call log."""
    global _inflight
    tokens = {"input": 0, "output": 0, "cache_write": 0, "cache_read": 0}
    stop_reason = None
    if resp is not None:
        us = resp.usage
        tokens = {"input": us.input_tokens or 0, "output": us.output_tokens or 0,
                  "cache_write": us.cache_creation_input_tokens or 0,
                  "cache_read": us.cache_read_input_tokens or 0}
        stop_reason = resp.stop_reason
    cost = call_cost(tokens)
    with _lock:
        _inflight -= 1
        u = load_usage()
        b = u["by_label"].setdefault(_label, _empty_bucket())
        for bucket in (u, b):
            bucket["cost_usd"] += cost
            for k in tokens:
                bucket["tokens"][k] += tokens[k]
            if resp is None:
                bucket["failed_calls"] += 1
            else:
                bucket["stop_reasons"][stop_reason] = bucket["stop_reasons"].get(stop_reason, 0) + 1
                if stop_reason == "max_tokens":
                    bucket["cut_offs"] += 1
        _save_usage(u)
        with open(CALLS_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps({"at": datetime.now(timezone.utc).isoformat(), "label": _label,
                                "meta": meta or {}, "stop_reason": stop_reason, "tokens": tokens,
                                "cost_usd": round(cost, 6),
                                "error": (type(error).__name__ + ": " + str(error)[:300]) if error else None}) + "\n")
    return tokens, stop_reason, cost


def _is_spend_limit(e):
    if isinstance(e, (anthropic.EnforcedSpendLimitReachedError, anthropic.ContractSpendLimitReachedError,
                      anthropic.PaymentRequiredError)):
        return True
    msg = str(e).lower()
    return any(s in msg for s in ("spend limit", "usage limit", "credit balance", "billing"))


def _retry_after(e, attempt):
    try:
        ra = float(e.response.headers.get("retry-after"))
        return min(max(ra, 1.0), 120.0)
    except Exception:
        return 5 * 2 ** (attempt - 1) + random.uniform(0, 2)


_client = None


def client():
    global _client
    if _client is None:
        # max_retries=0: retries happen here, so that every attempt is counted.
        _client = wrap_anthropic(anthropic.Anthropic(max_retries=0, timeout=600))
    return _client


# ---------- one pass ----------

def parse_first_json(text):
    """Parse the first JSON object in the text, as the app's parser would find it."""
    i = text.find("{")
    dec = json.JSONDecoder()
    while i != -1:
        try:
            obj, _ = dec.raw_decode(text, i)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass
        i = text.find("{", i + 1)
    m = re.search(r"\{[\s\S]*\}", text)  # the app's own regex, as a last try
    if m:
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            return None
    return None


def read_reply(resp):
    """Turn an API reply into a pass. A reply cut off at max_tokens is a failed pass."""
    text = "".join(b.text for b in resp.content if getattr(b, "type", None) == "text")
    cut = resp.stop_reason == "max_tokens"
    parsed = None if cut else parse_first_json(text)
    ok = isinstance(parsed, dict) and isinstance(parsed.get("criteria"), list)
    return {"ok": ok, "cut_off": cut, "stop_reason": resp.stop_reason,
            "pass": parsed if ok else None, "raw_text": None if ok else text}


@traceable(name="grader_pass", run_type="chain")
def grade_pass(turns, scenario, meta=None):
    """One grading request, with up to 3 retries on rate limits, server or network errors."""
    _, blocks = build_message(turns, scenario)
    attempt = 0
    while True:
        _reserve()
        try:
            resp = client().messages.create(
                model=MODEL, max_tokens=MAX_TOKENS,
                messages=[{"role": "user", "content": blocks}])
        except anthropic.APIStatusError as e:
            _record(error=e, meta=meta)
            if _is_spend_limit(e):
                with _lock:
                    u = load_usage()
                    _stop(u, "account spend limit reached")
                    _save_usage(u)
                raise SpendLimitReached(str(e)[:200]) from e
            if isinstance(e, (anthropic.RateLimitError, anthropic.InternalServerError)) or e.status_code >= 500:
                attempt += 1
                if attempt > RETRIES:
                    return {"ok": False, "cut_off": False, "stop_reason": None, "pass": None,
                            "raw_text": None, "error": f"{type(e).__name__} after {RETRIES} retries",
                            "tokens": None, "cost_usd": 0.0}
                time.sleep(_retry_after(e, attempt))
                continue
            raise
        except (anthropic.APIConnectionError, anthropic.APITimeoutError) as e:
            _record(error=e, meta=meta)
            attempt += 1
            if attempt > RETRIES:
                return {"ok": False, "cut_off": False, "stop_reason": None, "pass": None,
                        "raw_text": None, "error": f"{type(e).__name__} after {RETRIES} retries",
                        "tokens": None, "cost_usd": 0.0}
            time.sleep(5 * 2 ** (attempt - 1) + random.uniform(0, 2))
            continue
        tokens, stop_reason, cost = _record(resp=resp, meta=meta)
        out = read_reply(resp)
        out.update({"tokens": tokens, "cost_usd": cost, "error": None})
        return out


# ---------- combining passes, copied from grade() ----------

def js_round(x):
    """JavaScript's Math.round: halves round up."""
    return math.floor(x + 0.5)


def median(a):
    s = sorted(a)
    m = len(s) // 2
    return s[m] if len(s) % 2 else (s[m - 1] + s[m]) / 2


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def combine(runs):
    """Combine valid passes (each a dict with a `criteria` list) exactly as grade() does."""
    if not runs:
        return {"graded": False, "skills": {}, "overall": None, "runs": 0}
    skills = {}
    for sid in SKILLS:
        got = []
        for r in runs:
            hit = next((x for x in r["criteria"] if isinstance(x, dict) and x.get("id") == sid), None)
            if hit:
                got.append(hit)
        scored = [x for x in got if x.get("status") != "missing" and _is_number(x.get("score"))]
        if len(scored) * 2 <= len(got) or not scored:
            skills[sid] = {"status": "missing", "score": None, "evidence": []}
            continue
        med = median([x["score"] for x in scored])
        best = scored[0]
        for b in scored[1:]:
            if abs(b["score"] - med) < abs(best["score"] - med):
                best = b
        ev = best.get("evidence") or []
        if isinstance(ev, str):
            ev = [ev]
        skills[sid] = {"status": "scored", "score": js_round(med * 2) / 2, "evidence": ev}
    total = sum(1 if s["status"] == "missing" else s["score"] for s in skills.values())
    overall = js_round(total / len(SKILLS) * 10) / 10
    return {"graded": True, "skills": skills, "overall": overall, "runs": len(runs)}


@traceable(name="grade_three", run_type="chain")
def grade_three(transcript, scenario, meta=None):
    """Three passes, combined as the app does. `transcript` is the list of turns."""
    passes = [grade_pass(transcript, scenario, meta=dict(meta or {}, pass_index=i)) for i in range(PASSES)]
    result = combine([p["pass"] for p in passes if p["ok"]])
    result["passes"] = passes
    result["cut_offs"] = sum(1 for p in passes if p["cut_off"])
    return result


def skill_value(result, sid):
    """A skill's score with missing counted as 1, or None if the transcript was not graded."""
    if not result or not result.get("graded"):
        return None
    s = result["skills"][sid]
    return 1 if s["status"] == "missing" else s["score"]
