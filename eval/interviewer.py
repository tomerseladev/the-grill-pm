"""Interviewer client that asks for one interviewer turn the way the app does.

It copies `interviewerInput(note)`, `ask(input, tier)` and `aiTurn(note)` in artifact/template.html:
the same single user message (instructions, session block, optional event, scenario JSON without
`reviewed_by_human`, transcript, closing line), the same model tier per stage, and the app's way of
reading the reply. Every call goes through eval/calls.py (counting, caps, retries, spend-limit stop).

Fixed session values for the tests: mode Practice, no focus, no drill, the time left set per stage
in TIME_LEFT_SECONDS, and the persona, interruptions, pushback count and event given by each case.

Keys are read only from the environment: ANTHROPIC_API_KEY and LANGSMITH_API_KEY.
"""
import json
import math
import os
import re
import sys
from pathlib import Path

os.environ.setdefault("LANGSMITH_TRACING", "true")
os.environ.setdefault("LANGSMITH_PROJECT", "grill-interviewer-tests")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import calls  # noqa: E402  (also keeps git author details out of LangSmith)
from grader import _read_text, js_json, load_scenario  # noqa: E402
from langsmith import traceable  # noqa: E402

INTERVIEWER_MD = _read_text(calls.REPO / "prompts" / "interviewer.md")

# The app's stages (FULL in template.html): transcript lines carry the id, "Current stage" the name.
STAGE_NAMES = {"clarify": "Clarify", "think": "Think", "pitch": "Pitch", "pushback": "Pushback", "wrap": "Wrap"}
MODE = "Practice"
PERSONAS = ("Friendly", "Skeptical", "Silent")
# Time left in the whole session when the turn is asked (the app's fmt(TOTAL - elapsed)).
TIME_LEFT_SECONDS = {"clarify": 22 * 60, "pitch": 14 * 60, "pushback": 7 * 60, "wrap": 2 * 60}
# The app asks for the "quick" tier in Clarify and "default" everywhere else. It names tiers, not
# models, so this mapping is an assumption.
TIER_MODELS = {"quick": "claude-haiku-5-5", "default": "claude-sonnet-5-5"}
# A test setting: the app sets no limit of its own. High so thinking does not cut replies off.
MAX_TOKENS = 16000
SAY_LIMIT = 600
GESTURES = ("none", "nod", "tilt", "lean", "brow", "shake", "approve")

# Word for word from interviewerInput(): added when the stage is Clarify.
CLARIFY_STAGE_END = ("\nStage end: if the candidate says they have no more questions or are ready to move on "
                     "(\"I'm good\", \"that's all\", \"no more questions\"), reply with one short line telling them "
                     "to take a few minutes to plan, ask nothing, and set advance_stage to true. Only do this when "
                     "they clearly mean they are done asking.")
CLOSING = "\n\nReply now as the interviewer with the single JSON object only."

# Lines the app itself adds to the transcript (say() with log on).
APP_LINES = {
    "think": "Take a few minutes to plan. I will wait.",
    "pitch": "Go ahead. Walk me through your approach.",
    "wrap": "Let us wrap up. Give me your final summary in under a minute.",
}
# The app's notes for the turns it asks for itself (aiTurn(note)).
EVENTS = {
    "pushback_start": "Pushback stage has just started. Ask your first pressure question.",
    "full_pitch": ("The candidate has just finished their full pitch. Acknowledge it in one short sentence "
                   "without asking anything, and set advance_stage to true."),
    "pushback_time_up": ("Time is up for pushback. Acknowledge the answer in one short sentence, ask nothing, "
                         "and set advance_stage to true."),
}


def js_round(x):
    """JavaScript's Math.round: halves round up."""
    return math.floor(x + 0.5)


def fmt(seconds):
    """The app's fmt(s): minutes and seconds, each at least two digits."""
    s = max(0, js_round(seconds))
    return str(s // 60).zfill(2) + ":" + str(s % 60).zfill(2)


def tier_for(stage):
    return "quick" if stage == "clarify" else "default"


def model_for(stage):
    return TIER_MODELS[tier_for(stage)]


def transcript_text(turns):
    return "\n".join("[" + t["stage"] + "] " + t["who"] + ": " + t["text"] for t in turns)


def build_message(case, scenario, instructions=None):
    """The app's interviewer message for one turn, as one string.

    `case` needs: stage, persona, transcript, and optionally event (the note), interruptions,
    pushes and time_left_seconds. `scenario` is the scenario dict as stored.
    """
    stage = case["stage"]
    sc = {k: v for k, v in scenario.items() if k != "reviewed_by_human"}
    secs = case.get("time_left_seconds", TIME_LEFT_SECONDS.get(stage, 0))
    note = case.get("event")
    return ("# Instructions\n" + (INTERVIEWER_MD if instructions is None else instructions)
            + "\n\n# Session\nPersona: " + case["persona"] + "\nMode: " + MODE
            + "\nCurrent stage: " + STAGE_NAMES[stage] + "\nTime left in session: " + fmt(secs)
            + "\nInterruptions used in Pitch: " + str(case.get("interruptions", 0))
            + "\nPushback questions asked so far: " + str(case.get("pushes", 0))
            + (CLARIFY_STAGE_END if stage == "clarify" else "")
            + ("\nEvent: " + note if note else "")
            + "\n\n# Scenario JSON (private to you)\n" + js_json(sc)
            + "\n\n# Transcript so far\n" + transcript_text(case["transcript"])
            + CLOSING)


# ---------- reading the reply ----------

def parse_reply(text):
    """Parse the reply text: the whole text as JSON first, then the app's parseJSON (the greedy
    first-`{`-to-last-`}` match). Returns (object or None, method)."""
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj, "whole"
    except (json.JSONDecodeError, TypeError):
        pass
    m = re.search(r"\{[\s\S]*\}", text or "")
    if m:
        try:
            obj = json.loads(m.group(0))
            if isinstance(obj, dict):
                return obj, "greedy"
        except json.JSONDecodeError:
            pass
    return None, None


def read_reply(text, stop_reason):
    """What the app would make of a reply: the parsed object, the raw `say` length and the app's cut."""
    cut_off = stop_reason == "max_tokens"
    parsed, method = parse_reply(text)
    say = parsed.get("say") if parsed else None
    out = {"stop_reason": stop_reason, "cut_off": cut_off, "parsed": parsed, "parse_method": method,
           "raw_text": text, "say_is_string": isinstance(say, str),
           "say_raw_len": len(say) if isinstance(say, str) else None,
           # aiTurn(): r.say.slice(0,600).trim()
           "say_app": say[:SAY_LIMIT].strip() if isinstance(say, str) else None,
           "app_accepts": isinstance(say, str)}
    return out


@traceable(name="interviewer_turn", run_type="chain")
def interviewer_turn(case, meta=None, label=None):
    """One interviewer turn for a test case, asked the app's way. Returns the reply as read by read_reply,
    plus the model, tokens and cost."""
    sc = load_scenario(case["scenario_id"])
    text = build_message(case, sc)
    model = model_for(case["stage"])
    r = calls.create(model, MAX_TOKENS, text, meta=dict(meta or {}, role="interviewer"), label=label)
    base = {"model": model, "tier": tier_for(case["stage"]), "tokens": r["tokens"],
            "cost_usd": r["cost_usd"], "error": r["error"]}
    if r["resp"] is None:
        base.update({"stop_reason": None, "cut_off": False, "parsed": None, "parse_method": None,
                     "raw_text": None, "say_is_string": False, "say_raw_len": None, "say_app": None,
                     "app_accepts": False})
        return base
    base.update(read_reply(calls.response_text(r["resp"]), r["stop_reason"]))
    return base
