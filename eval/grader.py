"""Grader client that grades a transcript the way the app does.

It copies `grade()` in artifact/template.html: the same single user message,
3 passes per transcript, and the same rules for combining the passes. Every
Anthropic call goes through eval/calls.py, which counts it, with its tokens and cost,
in eval/.cache/usage.json and stops the run at the caps set there (see that module).
Round 1 used 450 calls and $18, round 2 120 calls and $10.

Keys are read only from the environment: ANTHROPIC_API_KEY and LANGSMITH_API_KEY.
"""
import json
import math
import os
import re
import sys
from pathlib import Path

os.environ.setdefault("LANGSMITH_TRACING", "true")
os.environ.setdefault("LANGSMITH_PROJECT", "grill-grader-tests")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import calls  # noqa: E402  (also keeps git author details out of LangSmith)
from calls import (CACHE, EVAL, REPO, BudgetExceeded, SpendLimitReached,  # noqa: E402,F401
                   call_cost, client, load_usage, set_label)
from langsmith import traceable  # noqa: E402

# The app asks for the platform's "complex" tier without naming a model; Opus 5.5 is assumed.
MODEL = "claude-opus-5-5"
# A test setting: the app sets no limit of its own. High so thinking does not cut replies off.
MAX_TOKENS = 16000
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
    r = calls.create(MODEL, MAX_TOKENS, blocks, meta=meta)
    if r["resp"] is None:
        return {"ok": False, "cut_off": False, "stop_reason": None, "pass": None,
                "raw_text": None, "error": r["error"], "tokens": None, "cost_usd": 0.0}
    out = read_reply(r["resp"])
    out.update({"tokens": r["tokens"], "cost_usd": r["cost_usd"], "error": None})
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
