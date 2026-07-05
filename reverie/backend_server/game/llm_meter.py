"""
STL LLM token metering — single source for _meter_delta / _meter_snapshot.
"""
import json
import os
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

try:
  from utils import (
    fs_storage,
    llm_price_completion_per_1m,
    llm_price_prompt_per_1m,
  )
except ImportError:
  fs_storage = "../../environment/frontend_server/storage"
  llm_price_prompt_per_1m = 2.0
  llm_price_completion_per_1m = 3.0

_LOCK = threading.Lock()
_tls = threading.local()
_session = {
  "requests": 0,
  "failures": 0,
  "prompt_tokens": 0,
  "completion_tokens": 0,
  "total_tokens": 0,
  "estimated_cost_cny": 0.0,
  "elapsed_ms": 0,
}
_last_delta: Dict[str, Any] = {}


def _set_thread_delta(delta: Dict[str, Any]):
  _tls.last_delta = dict(delta)


def _get_thread_delta() -> Dict[str, Any]:
  return dict(getattr(_tls, "last_delta", None) or _last_delta or {
    "prompt_tokens": 0,
    "completion_tokens": 0,
    "total_tokens": 0,
    "estimated_cost_cny": 0.0,
  })
_log_path_override: Optional[str] = None


@dataclass
class LLMCallRecord:
  ts: str
  caller: str
  model: str
  provider: str
  tokens_input: int
  tokens_output: int
  latency_ms: int
  ok: bool
  error: Optional[str] = None
  extra: Dict[str, Any] = field(default_factory=dict)


def _default_log_path():
  if _log_path_override:
    return _log_path_override
  base = os.path.normpath(
    os.path.join(os.path.dirname(__file__), fs_storage, "stl_token_log.jsonl"))
  os.makedirs(os.path.dirname(base), exist_ok=True)
  return base


def set_log_path(path: str):
  global _log_path_override
  _log_path_override = path


def _estimate_cost(prompt_tokens: int, completion_tokens: int) -> float:
  return (
    (prompt_tokens / 1_000_000.0) * llm_price_prompt_per_1m
    + (completion_tokens / 1_000_000.0) * llm_price_completion_per_1m
  )


def record_call(
  model: str,
  prompt_tokens: int,
  completion_tokens: int,
  latency_ms: int,
  ok: bool = True,
  caller: str = "gpt_structure",
  provider: str = "deepseek",
  error: Optional[str] = None,
  extra: Optional[Dict[str, Any]] = None,
):
  """Record one LLM call; append to jsonl and update session totals."""
  global _last_delta
  pt = int(prompt_tokens or 0)
  ct = int(completion_tokens or 0)
  cost = _estimate_cost(pt, ct)

  rec = LLMCallRecord(
    ts=datetime.now().isoformat(timespec="seconds"),
    caller=caller,
    model=str(model or ""),
    provider=provider,
    tokens_input=pt,
    tokens_output=ct,
    latency_ms=int(latency_ms or 0),
    ok=ok,
    error=error,
    extra=extra or {},
  )

  with _LOCK:
    _session["requests"] += 1
    if not ok:
      _session["failures"] += 1
    _session["prompt_tokens"] += pt
    _session["completion_tokens"] += ct
    _session["total_tokens"] = (
      _session["prompt_tokens"] + _session["completion_tokens"])
    _session["estimated_cost_cny"] += cost
    _session["elapsed_ms"] += int(latency_ms or 0)
    _last_delta = {
      "prompt_tokens": pt,
      "completion_tokens": ct,
      "total_tokens": pt + ct,
      "estimated_cost_cny": round(cost, 6),
      "caller": caller,
      "model": str(model or ""),
    }
    _set_thread_delta(_last_delta)

  try:
    path = _default_log_path()
    with open(path, "a", encoding="utf-8") as outfile:
      outfile.write(json.dumps(asdict(rec), ensure_ascii=False) + "\n")
  except OSError:
    pass

  return rec


def meter_snapshot() -> Dict[str, Any]:
  with _LOCK:
    return dict(_session)


def meter_delta() -> Dict[str, Any]:
  with _LOCK:
    return _get_thread_delta()


def reset_session():
  global _last_delta
  with _LOCK:
    for key in _session:
      if key == "estimated_cost_cny":
        _session[key] = 0.0
      elif isinstance(_session[key], float):
        _session[key] = 0.0
      else:
        _session[key] = 0
    _last_delta = {}
    _tls.last_delta = {}
