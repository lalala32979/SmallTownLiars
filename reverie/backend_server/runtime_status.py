"""
File: runtime_status.py
Description: Runtime status reporting for the live session.

Collects two kinds of runtime information and persists them as JSON files in
the frontend's temp_storage folder so the map page can poll them via Django:
  - server_log.json : curated, high-level event log (no per-step spam)
  - llm_stats.json  : LLM request count / token usage / recent calls

Both writers are thread-safe and write atomically (tmp file + os.replace) so
Django can read the files while the backend keeps appending.
"""
import datetime
import json
import os
import threading
from collections import deque

from utils import fs_temp_storage

try:
  from utils import llm_price_prompt_per_1m, llm_price_completion_per_1m
  from utils import bootstrap_llm_est_per_agent
except ImportError:
  llm_price_prompt_per_1m = 0.0
  llm_price_completion_per_1m = 0.0
  bootstrap_llm_est_per_agent = 10

_LOCK = threading.Lock()

_LOG_FILE = f"{fs_temp_storage}/server_log.json"
_LLM_FILE = f"{fs_temp_storage}/llm_stats.json"
_INIT_FILE = f"{fs_temp_storage}/init_progress.json"
_DEBUG_FILE = f"{fs_temp_storage}/sim_debug.json"
_PERSONA_TRACE_FILE = f"{fs_temp_storage}/persona_traces.json"

_persona_traces = {}
_PERSONA_EVENT_MAX = 80
_PERSONA_LLM_MAX = 30

_events = deque(maxlen=200)

_init_progress = {
  "ready": False,
  "phase": "idle",
  "total": 0,
  "completed": 0,
  "percent": 0,
  "message": "等待开始…",
  "current": [],
  "in_progress": [],
  "llm_done": 0,
  "llm_total": 0,
  "session_token": "",
  "interview_ready": False,
}

_llm_totals = {
  "requests": 0,
  "failures": 0,
  "prompt_tokens": 0,
  "completion_tokens": 0,
  "total_tokens": 0,
  "elapsed_seconds": 0.0,
}
_llm_recent = deque(maxlen=30)
_type_stats = {}
_owner_stats = {}
_category_stats = {"npc": 0, "world": 0}
_last_model = ""
_last_request = None

try:
  from utils import game_sec_per_step, real_seconds_per_step
except ImportError:
  game_sec_per_step = 60
  real_seconds_per_step = 2.0

_sim_debug = {
  "status": "idle",
  "step": 0,
  "game_time": "",
  "game_time_hm": "",
  "agent_count": 0,
  "sec_per_step": game_sec_per_step,
  "real_seconds_per_step": real_seconds_per_step,
  "minutes_per_game_hour": round(
    (3600 / game_sec_per_step) * real_seconds_per_step / 60, 1),
  "tick_mode": "default",
  "execute_duration": real_seconds_per_step,
  "last_step_seconds": 0,
  "init_phase": "idle",
}


def _persona_bucket(name):
  if name not in _persona_traces:
    _persona_traces[name] = {
      "snapshot": {},
      "events": deque(maxlen=_PERSONA_EVENT_MAX),
      "llm_calls": deque(maxlen=_PERSONA_LLM_MAX),
    }
  return _persona_traces[name]


def _write_persona_traces_unlocked():
  payload = {}
  for name, bucket in _persona_traces.items():
    snap = dict(bucket.get("snapshot") or {})
    snap["events"] = list(bucket["events"])
    snap["llm_calls"] = list(bucket["llm_calls"])
    payload[name] = snap
  _atomic_write(_PERSONA_TRACE_FILE, {
    "updated_at": _now_str(),
    "personas": payload,
  })


def publish_persona_trace(name, snapshot):
  """Persist latest cognitive snapshot for the map detail panel."""
  with _LOCK:
    bucket = _persona_bucket(name)
    bucket["snapshot"] = snapshot
    _write_persona_traces_unlocked()


def log_persona_event(name, level, message):
  with _LOCK:
    bucket = _persona_bucket(name)
    bucket["events"].append({
      "time": _now_str(),
      "level": level,
      "message": str(message),
    })
    _write_persona_traces_unlocked()


def get_persona_trace(name):
  with _LOCK:
    bucket = _persona_traces.get(name)
    if not bucket:
      return {}
    snap = dict(bucket.get("snapshot") or {})
    snap["events"] = list(bucket["events"])
    snap["llm_calls"] = list(bucket["llm_calls"])
    return snap


def _append_persona_llm_unlocked(owner, entry):
  if not owner or owner in ("世界观", "world", "系统", ""):
    return
  bucket = _persona_bucket(owner)
  bucket["llm_calls"].append(dict(entry))


def _atomic_write(path, payload):
  tmp_path = path + ".tmp"
  try:
    with open(tmp_path, "w", encoding="utf-8") as outfile:
      json.dump(payload, outfile, ensure_ascii=False)
    os.replace(tmp_path, path)
  except OSError:
    pass


def _now_str():
  return datetime.datetime.now().strftime("%H:%M:%S")


def _init_payload():
  return dict(_init_progress)


def _write_init():
  _atomic_write(_INIT_FILE, _init_payload())


def _debug_payload():
  return dict(_sim_debug)


def _write_debug():
  _atomic_write(_DEBUG_FILE, _debug_payload())


def update_sim_debug(**kwargs):
  with _LOCK:
    _sim_debug.update(kwargs)
    _write_debug()


_LLM_PREVIEW_MAX = 8000

CALL_TYPE_LABELS = {
  "bootstrap_daily_plan": "首日日程",
  "wake_up_hour": "起床时间",
  "daily_plan": "每日计划",
  "generate_hourly_schedule": "小时计划",
  "task_decomp": "任务分解",
  "action_sector": "行动·区域",
  "action_arena": "行动·场所",
  "action_game_object": "行动·物体",
  "pronunciatio": "气泡表情",
  "event_triple": "事件描述",
  "act_obj_desc": "物体描述",
  "act_obj_event_triple": "物体事件",
  "new_decomp_schedule": "重排日程",
  "decide_to_talk": "是否对话",
  "decide_to_react": "是否反应",
  "create_conversation": "生成对话",
  "summarize_conversation": "对话摘要",
  "extract_keywords": "提取关键词",
  "keyword_to_thoughts": "关键词→想法",
  "convo_to_thoughts": "对话→想法",
  "event_poignancy": "事件重要性",
  "thought_poignancy": "想法重要性",
  "chat_poignancy": "聊天重要性",
  "focal_pt": "焦点记忆",
  "insight_and_guidance": "洞察引导",
  "agent_chat_summarize_ideas": "对话·想法摘要",
  "agent_chat_summarize_relationship": "对话·关系摘要",
  "agent_chat": "NPC 对话",
  "iterative_chat_utt": "逐句对话",
  "generate_safety_score": "安全评分",
  "summarize_ideas": "想法摘要",
  "generate_next_convo_line": "下一句对话",
  "generate_whisper_inner_thought": "内心独白",
  "planning_thought_on_convo": "对话反思",
  "memo_on_convo": "对话备忘",
  "revise_identity": "身份修订",
  "adhoc": "其他",
  "unknown": "未分类",
}

_llm_call_ctx = threading.local()


def _truncate_text(text, max_len=_LLM_PREVIEW_MAX):
  text = str(text or "")
  if len(text) <= max_len:
    return text
  return text[:max_len] + f"\n…（已截断，共 {len(text)} 字符）"


def call_type_label(call_type):
  key = str(call_type or "unknown")
  return CALL_TYPE_LABELS.get(key, key.replace("_", " "))


def push_llm_call_context(call_type, owner="", category=None):
  if category is None:
    category = "world" if not owner or owner in ("world", "世界观", "系统") else "npc"
  stack = getattr(_llm_call_ctx, "stack", None)
  if stack is None:
    stack = []
    _llm_call_ctx.stack = stack
  stack.append({
    "call_type": call_type or "unknown",
    "owner": owner or "世界观",
    "category": category,
  })


def pop_llm_call_context():
  stack = getattr(_llm_call_ctx, "stack", None)
  if stack:
    stack.pop()


def peek_llm_call_context():
  stack = getattr(_llm_call_ctx, "stack", None)
  if stack:
    return dict(stack[-1])
  return {}


class llm_call_context:
  def __init__(self, call_type, owner="", category=None):
    self.call_type = call_type
    self.owner = owner
    self.category = category

  def __enter__(self):
    push_llm_call_context(self.call_type, self.owner, self.category)
    return self

  def __exit__(self, exc_type, exc, tb):
    pop_llm_call_context()
    return False


def _infer_llm_metadata(prompt, note=""):
  ctx = peek_llm_call_context()
  call_type = ctx.get("call_type", "unknown")
  owner = ctx.get("owner", "")
  category = ctx.get("category", "npc")
  if call_type != "unknown" and owner:
    return call_type, owner, category

  p = str(prompt or "").lower()
  if "plan" in p and "hourly" in p:
    call_type = call_type if call_type != "unknown" else "generate_hourly_schedule"
  elif "decompos" in p or "task" in p and "minute" in p:
    call_type = call_type if call_type != "unknown" else "task_decomp"
  elif "conversation" in p or "talking to" in p:
    call_type = call_type if call_type != "unknown" else "create_conversation"

  if not owner or owner == "世界观":
    for marker in ("persona", "name:", "is "):
      pass
    if category == "npc" and not owner:
      owner = "未知 NPC"

  if not owner:
    owner = "世界观"
    category = "world"

  return call_type, owner, category


def _recalc_init_percent():
  if _init_progress.get("phase") == "boot":
    pct = int(_init_progress.get("percent") or 0)
    if pct == 0:
      pct = 3
    if not _init_progress.get("ready"):
      pct = min(pct, 99)
    _init_progress["percent"] = pct
    return

  if _init_progress.get("phase") == "planning":
    total = _init_progress["total"] or 1
    completed = _init_progress["completed"]
    in_prog = len(_init_progress.get("in_progress") or [])
    virtual = completed + 0.35 * in_prog
    pct = int(100 * min(virtual, total) / total)
    if pct == 0 and in_prog > 0:
      pct = max(5, int(40 * in_prog / total))
    if not _init_progress.get("ready"):
      pct = min(pct, 99)
    _init_progress["percent"] = pct
    return

  total = _init_progress["total"] or 1
  completed = _init_progress["completed"]
  in_prog = len(_init_progress.get("in_progress") or [])
  virtual = completed + 0.5 * in_prog
  pct = int(100 * min(virtual, total) / total)
  if pct == 0 and in_prog > 0:
    pct = max(8, int(50 * in_prog / total))
  if not _init_progress.get("ready"):
    pct = min(pct, 99)
  _init_progress["percent"] = pct


def _tick_init_llm_progress(note=""):
  if (_init_progress.get("phase") != "planning"
      or _init_progress.get("ready")):
    return
  _init_progress["llm_done"] = int(_init_progress.get("llm_done") or 0) + 1
  done = _init_progress["llm_done"]
  agents = int(_init_progress.get("total") or 1)
  # Cap displayed total: ~1 call/agent target, small buffer for retries.
  llm_cap = max(agents, agents + max(3, agents // 4))
  llm_total = int(_init_progress.get("llm_total") or llm_cap)
  if done > llm_total:
    llm_total = min(done + 2, llm_cap * 2)
  _init_progress["llm_total"] = llm_total
  _recalc_init_percent()
  completed = _init_progress.get("completed", 0)
  short = (note or "").strip().replace("\n", " ")
  if len(short) > 48:
    short = short[:48] + "…"
  msg = f"已完成 {completed}/{agents} 位 · 模型请求 {done} 次"
  if short:
    msg += f" · {short}"
  _init_progress["message"] = msg
  _write_init()


def _read_active_session_token():
  path = f"{fs_temp_storage}/active_sim.json"
  if not os.path.isfile(path):
    return ""
  try:
    with open(path, encoding="utf-8") as infile:
      return str(json.load(infile).get("session_token") or "")
  except (ValueError, OSError):
    return ""


def _stamp_init_session_token():
  _init_progress["session_token"] = _read_active_session_token()


def begin_boot_init(total, message="正在生成剧本…"):
  """Start boot-phase progress (scenario LLM) before per-NPC planning."""
  with _LOCK:
    agent_count = int(total)
    _init_progress.update({
      "ready": False,
      "phase": "boot",
      "total": agent_count,
      "completed": 0,
      "percent": 3,
      "message": message,
      "current": [],
      "in_progress": [],
      "llm_done": 0,
      "llm_total": max(1, agent_count),
      "session_token": _read_active_session_token(),
      "interview_ready": False,
    })
    _sim_debug["init_phase"] = "boot"
    _sim_debug["status"] = "initializing"
    _write_init()
    _write_debug()


def set_boot_progress(percent, message=None):
  with _LOCK:
    if _init_progress.get("ready"):
      return
    _init_progress["phase"] = "boot"
    _init_progress["percent"] = min(99, max(3, int(percent)))
    if message:
      _init_progress["message"] = message
    _write_init()


def enter_planning_phase(message="正在为居民生成可执行日程…"):
  with _LOCK:
    if _init_progress.get("ready"):
      return
    _init_progress["phase"] = "planning"
    _init_progress["percent"] = max(int(_init_progress.get("percent") or 0), 68)
    _init_progress["message"] = message
    _recalc_init_percent()
    _sim_debug["init_phase"] = "planning"
    _write_init()
    _write_debug()


def begin_init(total, message="正在为居民生成初始计划…"):
  with _LOCK:
    agent_count = int(total)
    llm_total = max(1, agent_count)
    token = _read_active_session_token()
    if (_init_progress.get("ready")
        and token
        and _init_progress.get("session_token") == token):
      return
    if (not _init_progress.get("ready")
        and token
        and _init_progress.get("session_token") == token
        and _init_progress.get("phase") in ("boot", "planning")
        and int(_init_progress.get("percent") or 0) > 0):
      _init_progress.update({
        "total": agent_count,
        "llm_total": llm_total,
        "message": message,
        "phase": "planning",
        "session_token": token,
      })
      _recalc_init_percent()
      _sim_debug["init_phase"] = "planning"
      _sim_debug["status"] = "initializing"
      _write_init()
      _write_debug()
      return
    _init_progress.update({
      "ready": False,
      "phase": "planning",
      "total": agent_count,
      "completed": 0,
      "percent": 0,
      "message": message,
      "current": [],
      "in_progress": [],
      "llm_done": 0,
      "llm_total": llm_total,
      "session_token": _read_active_session_token(),
    })
    _recalc_init_percent()
    _sim_debug["init_phase"] = "planning"
    _sim_debug["status"] = "initializing"
    _write_init()
    _write_debug()


def init_persona_started(name):
  with _LOCK:
    first = name.split()[0] if name else name
    in_progress = _init_progress.setdefault("in_progress", [])
    if first and first not in in_progress:
      in_progress.append(first)
    _recalc_init_percent()
    active = "、".join(in_progress) if in_progress else first
    total = _init_progress["total"] or 1
    _init_progress["message"] = (
      f"规划中 ({len(in_progress)}/{total})：{active} …")
    _write_init()


def init_persona_done(name):
  with _LOCK:
    first = name.split()[0] if name else name
    in_progress = _init_progress.setdefault("in_progress", [])
    if first in in_progress:
      in_progress.remove(first)
    if first and first not in _init_progress["current"]:
      _init_progress["current"].append(first)
    _init_progress["completed"] = min(
      _init_progress["total"],
      _init_progress["completed"] + 1)
    total = _init_progress["total"] or 1
    _recalc_init_percent()
    _init_progress["message"] = (
      f"已完成 {_init_progress['completed']}/{total} 位居民")
    _write_init()


def init_persona_failed(name, error):
  with _LOCK:
    first = name.split()[0] if name else name
    _init_progress["message"] = f"{first} 规划失败：{error}"
    _write_init()
  log_event("ERROR", f"{name} 初始规划失败：{error}")


def mark_interview_ready(message=None):
  """Allow detective interview while persona schedules may still be building."""
  with _LOCK:
    _init_progress["interview_ready"] = True
    if message:
      _init_progress["message"] = message
    _write_init()


def finish_init(message="初始化完成，仿真开始运行"):
  with _LOCK:
    _stamp_init_session_token()
    _init_progress.update({
      "ready": True,
      "phase": "done",
      "percent": 100,
      "message": message,
      "interview_ready": True,
    })
    _sim_debug["init_phase"] = "done"
    _sim_debug["status"] = "running"
    _write_init()
    _write_debug()
  log_event("INFO", message)


def reset_init():
  with _LOCK:
    _init_progress.update({
      "ready": False,
      "phase": "idle",
      "total": 0,
      "completed": 0,
      "percent": 0,
      "message": "等待开始…",
      "current": [],
      "in_progress": [],
      "llm_done": 0,
      "llm_total": 0,
      "session_token": _read_active_session_token(),
    })
    _write_init()


def _reset_all_unlocked():
  """Must be called with _LOCK held."""
  global _last_model, _last_request
  _events.clear()
  _llm_recent.clear()
  _type_stats.clear()
  _owner_stats.clear()
  _category_stats["npc"] = 0
  _category_stats["world"] = 0
  _persona_traces.clear()
  _last_model = ""
  _last_request = None
  for key in _llm_totals:
    _llm_totals[key] = 0.0 if key == "elapsed_seconds" else 0
  _init_progress.update({
    "ready": False,
    "phase": "idle",
    "total": 0,
    "completed": 0,
    "percent": 0,
    "message": "等待开始…",
    "current": [],
    "in_progress": [],
    "llm_done": 0,
    "llm_total": 0,
    "session_token": _read_active_session_token(),
  })
  _sim_debug.update({
    "status": "idle",
    "step": 0,
    "game_time": "",
    "game_time_hm": "",
    "agent_count": 0,
    "sec_per_step": game_sec_per_step,
    "real_seconds_per_step": real_seconds_per_step,
    "minutes_per_game_hour": round(
      (3600 / game_sec_per_step) * real_seconds_per_step / 60, 1),
    "tick_mode": "default",
    "execute_duration": real_seconds_per_step,
    "last_step_seconds": 0,
    "init_phase": "idle",
  })
  _atomic_write(_LOG_FILE, {"events": []})
  _write_init()
  _atomic_write(_LLM_FILE, _llm_payload())
  _atomic_write(_PERSONA_TRACE_FILE, {"updated_at": _now_str(), "personas": {}})
  _write_debug()


def log_event(level, message):
  """
  Appends one entry to the curated server log.
  level: "INFO" / "WARN" / "ERROR".
  Keep messages high-level (planning done, chats, hour changes, errors);
  do NOT call this once per step or the UI panel will flood.
  """
  with _LOCK:
    _events.append({"time": _now_str(),
                    "level": level,
                    "message": str(message)})
    _atomic_write(_LOG_FILE, {"events": list(_events)})


def _bump_type_stats(call_type, type_label, prompt_tokens, completion_tokens,
                     elapsed, ok):
  key = str(call_type or "unknown")
  stats = _type_stats.setdefault(key, {
    "label": type_label,
    "count": 0,
    "failures": 0,
    "prompt_tokens": 0,
    "completion_tokens": 0,
    "elapsed": 0.0,
  })
  stats["label"] = type_label
  stats["count"] += 1
  if not ok:
    stats["failures"] += 1
  stats["prompt_tokens"] += int(prompt_tokens or 0)
  stats["completion_tokens"] += int(completion_tokens or 0)
  stats["elapsed"] = round(stats["elapsed"] + elapsed, 2)


def _bump_owner_stats(owner_short, owner, ok):
  key = str(owner_short or owner or "世界观")
  stats = _owner_stats.setdefault(key, {
    "name": owner or key,
    "count": 0,
    "failures": 0,
  })
  stats["name"] = owner or stats["name"]
  stats["count"] += 1
  if not ok:
    stats["failures"] += 1


def _llm_analytics():
  req = _llm_totals["requests"]
  fail = _llm_totals["failures"]
  total_tok = _llm_totals["total_tokens"]
  prompt_tok = _llm_totals["prompt_tokens"]
  by_type = sorted(
    [{"key": k, **v} for k, v in _type_stats.items()],
    key=lambda row: (-row["count"], row["label"]))
  by_owner = sorted(
    [{"key": k, **v} for k, v in _owner_stats.items()],
    key=lambda row: (-row["count"], row["name"]))
  configured, provider, model_hint = _read_llm_config_flags()
  return {
    "success_rate": round(100 * (req - fail) / req, 1) if req else 100.0,
    "failure_rate": round(100 * fail / req, 1) if req else 0.0,
    "avg_elapsed_sec": round(_llm_totals["elapsed_seconds"] / req, 2) if req else 0,
    "avg_tokens": round(total_tok / req) if req else 0,
    "avg_prompt_tokens": round(prompt_tok / req) if req else 0,
    "avg_completion_tokens": round(_llm_totals["completion_tokens"] / req) if req else 0,
    "prompt_share_pct": round(100 * prompt_tok / total_tok, 1) if total_tok else 0,
    "by_type": by_type[:8],
    "by_owner": by_owner[:8],
    "by_category": dict(_category_stats),
    "model": _last_model,
    "last_request": dict(_last_request) if _last_request else None,
    "configured": configured,
    "provider": provider,
    "model_hint": model_hint,
  }


def _read_llm_config_flags():
  try:
    import utils
    from game.llm_model_ids import normalize_model_id
    utils.reload_llm_runtime_config()
    model = normalize_model_id(utils.llm_provider_name, utils.chat_model)
    return bool(utils.llm_configured()), str(utils.llm_provider_name or ""), str(model or "")
  except ImportError:
    return False, "", ""


def sync_llm_configured():
  """Expose whether an API key is present so the map UI can explain empty stats."""
  configured, provider, model_hint = _read_llm_config_flags()
  with _LOCK:
    _sim_debug["llm_configured"] = configured
    _sim_debug["llm_provider"] = provider
    _sim_debug["llm_model_hint"] = model_hint
    _write_debug()
    _atomic_write(_LLM_FILE, _llm_payload())


def flush_llm_stats_file():
  """Rewrite llm_stats.json from in-memory counters (periodic HUD refresh)."""
  with _LOCK:
    _atomic_write(_LLM_FILE, _llm_payload())


def _llm_payload():
  payload = dict(_llm_totals)
  payload["elapsed_seconds"] = round(payload["elapsed_seconds"], 2)
  payload["estimated_cost"] = round(
    _llm_totals["prompt_tokens"] * llm_price_prompt_per_1m / 1e6
    + _llm_totals["completion_tokens"] * llm_price_completion_per_1m / 1e6, 4)
  payload["recent"] = list(_llm_recent)
  payload["analytics"] = _llm_analytics()
  return payload


def record_llm_call(model, prompt_tokens, completion_tokens, elapsed,
                    ok=True, note="", prompt="", response="",
                    call_type="", owner="", category=""):
  """Registers one chat-completion request in the running totals."""
  if not note and prompt:
    note = str(prompt).strip().replace("\n", " ")[:80]
  prompt_body = _truncate_text(prompt)
  response_body = _truncate_text(response)

  if not call_type or not owner:
    inferred_type, inferred_owner, inferred_cat = _infer_llm_metadata(
      prompt, note)
    call_type = call_type or inferred_type
    owner = owner or inferred_owner
    category = category or inferred_cat
  if not category:
    category = "world" if owner in ("世界观", "world", "系统", "") else "npc"
  if not owner:
    owner = "世界观"
    category = "world"

  owner_short = owner.split()[0] if owner and owner not in ("世界观", "world") else owner
  type_label = call_type_label(call_type)
  cat_key = "world" if category == "world" else "npc"

  with _LOCK:
    global _last_model, _last_request
    _last_model = str(model or "")
    _llm_totals["requests"] += 1
    if not ok:
      _llm_totals["failures"] += 1
    _llm_totals["prompt_tokens"] += int(prompt_tokens or 0)
    _llm_totals["completion_tokens"] += int(completion_tokens or 0)
    _llm_totals["total_tokens"] = (_llm_totals["prompt_tokens"]
                                   + _llm_totals["completion_tokens"])
    _llm_totals["elapsed_seconds"] += elapsed
    _category_stats[cat_key] = _category_stats.get(cat_key, 0) + 1
    _bump_type_stats(call_type, type_label, prompt_tokens, completion_tokens,
                     elapsed, ok)
    _bump_owner_stats(owner_short, owner, ok)
    entry = {
      "time": _now_str(),
      "model": model,
      "prompt_tokens": int(prompt_tokens or 0),
      "completion_tokens": int(completion_tokens or 0),
      "elapsed": round(elapsed, 2),
      "ok": ok,
      "note": note,
      "prompt": prompt_body,
      "response": response_body,
      "call_type": call_type,
      "call_type_label": type_label,
      "owner": owner,
      "owner_short": owner_short,
      "category": category,
    }
    _llm_recent.append(entry)
    if category == "npc" and owner:
      _append_persona_llm_unlocked(owner, entry)
      _write_persona_traces_unlocked()
    _last_request = {
      "time": entry["time"],
      "call_type_label": type_label,
      "owner": owner,
      "owner_short": owner_short,
      "ok": ok,
      "elapsed": entry["elapsed"],
      "prompt_tokens": entry["prompt_tokens"],
      "completion_tokens": entry["completion_tokens"],
    }
    _atomic_write(_LLM_FILE, _llm_payload())
    _tick_init_llm_progress(f"{type_label} · {owner_short}")


def reset_files():
  """
  Clears in-memory counters and on-disk status files.
  Called when Reverie starts or when a new live game session begins.
  """
  with _LOCK:
    _reset_all_unlocked()
