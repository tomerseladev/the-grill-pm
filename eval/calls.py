"""Calls to Claude for the eval scripts: one shared counter, the caps, retries and the spend-limit stop.

Every Anthropic call made by the grader, interviewer and judge clients goes through `create()`.
Each call is counted before it is sent, in eval/.cache/usage.json, with its tokens and cost, by
label (the experiment it belongs to) and by model, and logged in eval/.cache/calls.jsonl.
The run stops at CALL_CAP calls or COST_CAP dollars, and on an account spend-limit refusal.

Importing this module also keeps the git author's name and email out of LangSmith experiment
metadata. Keys are read only from the environment: ANTHROPIC_API_KEY and LANGSMITH_API_KEY.
"""
import json
import os
import random
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("LANGSMITH_TRACING", "true")

import anthropic  # noqa: E402
import langsmith.env as _ls_env  # noqa: E402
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

# Interviewer round 4 caps (warm Friendly in Pushback only, one fixed refusal sentence), for interviewer
# and judge calls together. Earlier rounds: grader round 1 450 calls and $18, grader round 2 120 calls and
# $10, interviewer round 1 450 calls and $12, interviewer fix round 450 calls and $8, interviewer friendly
# round (round 3) 500 calls and $6. Their counts are kept in .cache/usage-round1.json, usage-round2.json,
# usage-interviewer1.json, usage-interviewer2.json and usage-interviewer3.json.
CALL_CAP = 500
COST_CAP = 6.0
# Dollars per million tokens, from https://platform.claude.com/docs/en/about-claude/pricing
# (read 18 December 2026; cache_write is the 5-minute write price). Haiku 5.5 uses its price for
# prompts up to 100,000 tokens, which every prompt here is. A model without its own prices is
# priced at Opus 5.5 prices, an upper bound for the current models.
OPUS_PRICES = {"input": 4.0, "output": 20.0, "cache_write": 5.0, "cache_read": 0.20}
MODEL_PRICES = {
    "claude-opus-5-5": OPUS_PRICES,
    "claude-sonnet-5-5": {"input": 2.0, "output": 10.0, "cache_write": 2.50, "cache_read": 0.10},
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50, "cache_write": 0.125, "cache_read": 0.01},
}
# Expected cost of a call before any call has finished; after that, the running average.
# A call starts only if the spend so far plus this much for it and for each call still in
# flight stays under the cost cap, so 4 calls at once do not carry the total past it.
FIRST_CALL_ESTIMATE = 0.10
RETRIES = 3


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


def _buckets(u, label, model):
    out = [u, u.setdefault("by_label", {}).setdefault(label, _empty_bucket())]
    if model:
        out.append(u.setdefault("by_model", {}).setdefault(model, _empty_bucket()))
    return out


def _reserve(label=None, model=None):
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
        for b in _buckets(u, label or _label, model)[1:]:
            b["calls"] += 1
        u["calls"] += 1
        _inflight += 1
        _save_usage(u)


def call_cost(tokens, model=None):
    prices = MODEL_PRICES.get(model, OPUS_PRICES)
    return sum(tokens[k] * prices[k] for k in prices) / 1e6


def _record(resp=None, error=None, meta=None, label=None, model=None):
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
    cost = call_cost(tokens, model)
    label = label or _label
    with _lock:
        _inflight -= 1
        u = load_usage()
        for bucket in _buckets(u, label, model):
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
            f.write(json.dumps({"at": datetime.now(timezone.utc).isoformat(), "label": label,
                                "model": model, "meta": meta or {}, "stop_reason": stop_reason,
                                "tokens": tokens, "cost_usd": round(cost, 6),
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


def create(model, max_tokens, content, meta=None, label=None):
    """One user message to `model`, with up to RETRIES retries on rate limits, server or network errors.

    `content` is the user message's content (a string or a list of blocks). Returns a dict with
    `resp` (the API reply, or None when every attempt failed), `tokens`, `stop_reason`, `cost_usd`
    and `error`. Raises BudgetExceeded at a cap and SpendLimitReached on a spend-limit refusal.
    """
    attempt = 0
    while True:
        _reserve(label, model)
        try:
            resp = client().messages.create(model=model, max_tokens=max_tokens,
                                            messages=[{"role": "user", "content": content}])
        except anthropic.APIStatusError as e:
            _record(error=e, meta=meta, label=label, model=model)
            if _is_spend_limit(e):
                with _lock:
                    u = load_usage()
                    _stop(u, "account spend limit reached")
                    _save_usage(u)
                raise SpendLimitReached(str(e)[:200]) from e
            if isinstance(e, (anthropic.RateLimitError, anthropic.InternalServerError)) or e.status_code >= 500:
                attempt += 1
                if attempt > RETRIES:
                    return {"resp": None, "tokens": None, "stop_reason": None, "cost_usd": 0.0,
                            "error": f"{type(e).__name__} after {RETRIES} retries"}
                time.sleep(_retry_after(e, attempt))
                continue
            raise
        except (anthropic.APIConnectionError, anthropic.APITimeoutError) as e:
            _record(error=e, meta=meta, label=label, model=model)
            attempt += 1
            if attempt > RETRIES:
                return {"resp": None, "tokens": None, "stop_reason": None, "cost_usd": 0.0,
                        "error": f"{type(e).__name__} after {RETRIES} retries"}
            time.sleep(5 * 2 ** (attempt - 1) + random.uniform(0, 2))
            continue
        tokens, stop_reason, cost = _record(resp=resp, meta=meta, label=label, model=model)
        return {"resp": resp, "tokens": tokens, "stop_reason": stop_reason, "cost_usd": cost, "error": None}


def response_text(resp):
    """The reply's text blocks joined, skipping thinking blocks."""
    return "".join(b.text for b in resp.content if getattr(b, "type", None) == "text")
