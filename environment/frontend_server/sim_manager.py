"""
Live session bootstrap for the web launcher.
"""
import json
import os
import random
import shutil
import time

from django.conf import settings
from global_methods import copyanything

STORAGE_DIR = "storage"
TEMP_DIR = "temp_storage"
ACTIVE_SIM_FILE = os.path.join(TEMP_DIR, "active_sim.json")

MIN_AGENT_COUNT = 6
MAX_AGENT_COUNT = 12
DEFAULT_AGENT_COUNT = 6
FULL_ROSTER_BASE = "base_the_ville_n25"

LLM_RUNTIME_FILE = os.path.join(TEMP_DIR, "llm_runtime.json")

# BYOK provider presets (OpenRouter + DeepSeek defaults).
PROVIDER_PRESETS = {
  "openrouter": {
    "label": "OpenRouter",
    "api_base": "https://openrouter.ai/api/v1",
    "model": "qwen/qwen-plus-2025-07-28",
    "gpt4_model": "qwen/qwen-plus-2025-07-28",
    "key_placeholder": "sk-or-v1-…",
  },
  "deepseek": {
    "label": "DeepSeek",
    "api_base": "https://api.deepseek.com/v1",
    "model": "deepseek-chat",
    "gpt4_model": "deepseek-chat",
    "key_placeholder": "sk-…",
  },
}

# Curated model list per provider (OpenRouter slugs or native IDs).
# OpenRouter 国产项经实测筛选；group 用于启动页下拉分组。
MODEL_PRESETS = {
  "openrouter": [
    # —— 国产 · 推荐（实测可用）——
    {
      "id": "qwen/qwen-plus-2025-07-28",
      "label": "Qwen Plus 2025",
      "tag": "推荐",
      "group": "国产 · 推荐",
      "hint": "中文好、延迟低，多 NPC 首选",
    },
    {
      "id": "qwen/qwen-2.5-7b-instruct",
      "label": "Qwen 2.5 7B",
      "tag": "最快",
      "group": "国产 · 推荐",
      "hint": "实测 ~670ms，轻量",
    },
    {
      "id": "deepseek/deepseek-v4-flash",
      "label": "DeepSeek V4 Flash",
      "tag": "快",
      "group": "国产 · 推荐",
      "hint": "DeepSeek 新 Flash，延迟低",
    },
    {
      "id": "deepseek/deepseek-chat",
      "label": "DeepSeek Chat (V3)",
      "tag": "稳定",
      "group": "国产 · 推荐",
      "hint": "经 OpenRouter 调用 DeepSeek V3",
    },
    # —— 国产 · Qwen ——
    {
      "id": "qwen/qwen-plus",
      "label": "Qwen Plus",
      "tag": "中文",
      "group": "国产 · Qwen",
      "hint": "通义千问 Plus",
    },
    {
      "id": "qwen/qwen-2.5-72b-instruct",
      "label": "Qwen 2.5 72B",
      "tag": "中文",
      "group": "国产 · Qwen",
      "hint": "大参数量，中文较强",
    },
    {
      "id": "qwen/qwen3-30b-a3b",
      "label": "Qwen3 30B",
      "tag": "新",
      "group": "国产 · Qwen",
      "hint": "Qwen3 架构 30B",
    },
    {
      "id": "qwen/qwen3-235b-a22b",
      "label": "Qwen3 235B",
      "tag": "旗舰",
      "group": "国产 · Qwen",
      "hint": "Qwen3 超大 MoE",
    },
    {
      "id": "qwen/qwen3-14b",
      "label": "Qwen3 14B",
      "tag": "待测",
      "group": "国产 · Qwen",
      "hint": "部分账户可能返回空响应",
    },
    # —— 国产 · DeepSeek ——
    {
      "id": "deepseek/deepseek-v3.2",
      "label": "DeepSeek V3.2",
      "tag": "新版",
      "group": "国产 · DeepSeek",
      "hint": "V3.2，响应偏慢",
    },
    {
      "id": "deepseek/deepseek-r1",
      "label": "DeepSeek R1",
      "tag": "推理",
      "group": "国产 · DeepSeek",
      "hint": "适合复杂规划与推理",
    },
    # —— 国产 · 其他 ——
    {
      "id": "moonshotai/kimi-k2",
      "label": "Kimi K2",
      "tag": "长文本",
      "group": "国产 · 其他",
      "hint": "月之暗面 Kimi K2",
    },
    {
      "id": "moonshotai/kimi-k2.5",
      "label": "Kimi K2.5",
      "tag": "待测",
      "group": "国产 · 其他",
      "hint": "部分账户可能返回空响应",
    },
    {
      "id": "baidu/ernie-4.5-vl-424b-a47b",
      "label": "文心 ERNIE 4.5",
      "tag": "百度",
      "group": "国产 · 其他",
      "hint": "百度文心大模型",
    },
    {
      "id": "minimax/minimax-m2",
      "label": "MiniMax M2",
      "tag": "待测",
      "group": "国产 · 其他",
      "hint": "部分账户可能返回空响应",
    },
    {
      "id": "minimax/minimax-m2.5",
      "label": "MiniMax M2.5",
      "tag": "待测",
      "group": "国产 · 其他",
      "hint": "部分账户可能返回空响应",
    },
    # —— 国际（实测可用）——
    {
      "id": "openai/gpt-4o-mini",
      "label": "GPT-4o Mini",
      "tag": "经济",
      "group": "国际",
      "hint": "OpenAI 轻量",
    },
    {
      "id": "openai/gpt-4o",
      "label": "GPT-4o",
      "tag": "强",
      "group": "国际",
      "hint": "OpenAI 旗舰",
    },
    {
      "id": "anthropic/claude-3-haiku",
      "label": "Claude 3 Haiku",
      "tag": "经济",
      "group": "国际",
      "hint": "Anthropic 轻量",
    },
    # —— 国际 · 其他 ——
    {
      "id": "anthropic/claude-3.5-haiku",
      "label": "Claude 3.5 Haiku",
      "tag": "待测",
      "group": "国际 · 其他",
      "hint": "部分账户无端点",
    },
    {
      "id": "anthropic/claude-3.5-sonnet",
      "label": "Claude 3.5 Sonnet",
      "tag": "强",
      "group": "国际 · 其他",
      "hint": "部分账户无端点",
    },
    {
      "id": "google/gemini-2.0-flash-001",
      "label": "Gemini 2.0 Flash",
      "tag": "待测",
      "group": "国际 · 其他",
      "hint": "部分账户无端点",
    },
    {
      "id": "meta-llama/llama-3.3-70b-instruct",
      "label": "Llama 3.3 70B",
      "tag": "开源",
      "group": "国际 · 其他",
      "hint": "Meta 开源大模型",
    },
    {
      "id": "mistralai/mistral-small-3.1-24b-instruct",
      "label": "Mistral Small 3.1",
      "tag": "轻量",
      "group": "国际 · 其他",
      "hint": "欧洲开源小模型",
    },
  ],
  "deepseek": [
    {
      "id": "deepseek-chat",
      "label": "DeepSeek Chat",
      "tag": "推荐",
      "hint": "V3 对话模型，默认首选",
    },
    {
      "id": "deepseek-reasoner",
      "label": "DeepSeek Reasoner",
      "tag": "推理",
      "hint": "R1 推理模型，响应较慢",
    },
  ],
}

LIVE_BOOT_TIME = "February 13, 2023, 08:00:00"
# 2 real seconds = 1 game minute (see reverie/backend_server/utils.py).
LIVE_SEC_PER_STEP = 60
LIVE_REAL_SECONDS_PER_STEP = 2.0

CHARACTERS_DIR = os.path.join(
  settings.BASE_DIR, "static_dirs", "assets", "characters")


def reset_runtime_status_files(message="等待新游戏…", session_token=""):
  """
  Zero out LLM stats / server log / init progress on disk so the map page
  shows a fresh panel as soon as the user clicks Start Game.
  (Reverie will also reset its in-memory counters when it sees session_token.)
  """
  empty_analytics = {
    "success_rate": 100.0,
    "failure_rate": 0.0,
    "avg_elapsed_sec": 0,
    "avg_tokens": 0,
    "avg_prompt_tokens": 0,
    "avg_completion_tokens": 0,
    "prompt_share_pct": 0,
    "by_type": [],
    "by_owner": [],
    "by_category": {"npc": 0, "world": 0},
    "model": "",
    "last_request": None,
    "configured": False,
    "provider": "",
    "model_hint": "",
  }
  payloads = {
    "server_log.json": {"events": []},
    "llm_stats.json": {
      "requests": 0,
      "failures": 0,
      "prompt_tokens": 0,
      "completion_tokens": 0,
      "total_tokens": 0,
      "elapsed_seconds": 0.0,
      "estimated_cost": 0.0,
      "recent": [],
      "analytics": empty_analytics,
    },
    "init_progress.json": {
      "ready": False,
      "phase": "idle",
      "total": 0,
      "completed": 0,
      "percent": 0,
      "message": message,
      "current": [],
      "in_progress": [],
      "llm_done": 0,
      "llm_total": 0,
      "session_token": session_token or "",
      "interview_ready": False,
    },
    "sim_debug.json": {
      "status": "idle",
      "step": 0,
      "game_time": "",
      "game_time_hm": "",
      "agent_count": 0,
      "sec_per_step": LIVE_SEC_PER_STEP,
      "real_seconds_per_step": LIVE_REAL_SECONDS_PER_STEP,
      "minutes_per_game_hour": round(
        (3600 / LIVE_SEC_PER_STEP) * LIVE_REAL_SECONDS_PER_STEP / 60, 1),
      "last_step_seconds": 0,
    },
  }
  os.makedirs(TEMP_DIR, exist_ok=True)
  for name, body in payloads.items():
    path = os.path.join(TEMP_DIR, name)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as outfile:
      json.dump(body, outfile, ensure_ascii=False)
    os.replace(tmp, path)


def list_character_skins():
  if not os.path.isdir(CHARACTERS_DIR):
    return []
  skins = []
  for name in os.listdir(CHARACTERS_DIR):
    if name.endswith(".png"):
      skins.append(name[:-4])
  return sorted(skins)


def assign_random_skins(persona_names):
  skins = list_character_skins()
  if not skins:
    return {name: "Maria_Lopez" for name in persona_names}

  pool = skins[:]
  random.shuffle(pool)
  assigned = {}
  for index, persona_name in enumerate(persona_names):
    preferred = persona_name.replace(" ", "_")
    if preferred in skins and preferred not in assigned.values():
      assigned[persona_name] = preferred
    else:
      assigned[persona_name] = pool[index % len(pool)]
  return assigned


def _meta_path(sim_code):
  return os.path.join(STORAGE_DIR, sim_code, "reverie", "meta.json")


def _read_meta(sim_code):
  meta_file = _meta_path(sim_code)
  if not os.path.isfile(meta_file):
    return None
  with open(meta_file, encoding="utf-8") as infile:
    return json.load(infile)


def clamp_agent_count(agent_count):
  count = int(agent_count)
  if count < MIN_AGENT_COUNT or count > MAX_AGENT_COUNT:
    raise ValueError(
      f"居民人数须在 {MIN_AGENT_COUNT} 至 {MAX_AGENT_COUNT} 之间")
  return count


def _read_llm_runtime_raw():
  if not os.path.isfile(LLM_RUNTIME_FILE):
    return None
  try:
    with open(LLM_RUNTIME_FILE, encoding="utf-8") as infile:
      return json.load(infile)
  except (ValueError, OSError):
    return None


def read_llm_runtime_for_ui():
  """Safe subset for launcher pre-fill (never expose full API key)."""
  raw = _read_llm_runtime_raw()
  if not raw or not (raw.get("api_key") or "").strip():
    return {
      "configured": False,
      "provider": "openrouter",
      "model": PROVIDER_PRESETS["openrouter"]["model"],
      "key_hint": "",
    }
  key = str(raw.get("api_key", ""))
  hint = ("*" * max(0, len(key) - 4)) + key[-4:] if len(key) >= 4 else "****"
  provider = (raw.get("provider") or "deepseek").lower()
  if provider not in PROVIDER_PRESETS:
    provider = "deepseek"
  return {
    "configured": True,
    "provider": provider,
    "model": raw.get("model") or PROVIDER_PRESETS[provider]["model"],
    "key_hint": hint,
  }


def apply_llm_runtime_config(provider, api_key, model_id=""):
  """
  Persist BYOK settings from the web launcher.
  Empty api_key keeps the previously saved key (if any).
  """
  provider = (provider or "openrouter").lower()
  if provider not in PROVIDER_PRESETS:
    provider = "openrouter"
  preset = PROVIDER_PRESETS[provider]

  api_key = (api_key or "").strip()
  existing = _read_llm_runtime_raw() or {}
  if not api_key:
    api_key = (existing.get("api_key") or "").strip()

  if not api_key:
    if os.path.isfile(LLM_RUNTIME_FILE):
      try:
        os.remove(LLM_RUNTIME_FILE)
      except OSError:
        pass
    return {"configured": False, "provider": provider}

  model = (model_id or "").strip() or preset["model"]
  try:
    import llm_verify
    model = llm_verify.normalize_model_for_provider(provider, model)
  except ImportError:
    pass
  payload = {
    "provider": provider,
    "api_key": api_key,
    "api_base": preset["api_base"],
    "model": model,
    "gpt4_model": model,
    "updated_at": time.time(),
  }
  os.makedirs(TEMP_DIR, exist_ok=True)
  tmp = LLM_RUNTIME_FILE + ".tmp"
  with open(tmp, "w", encoding="utf-8") as outfile:
    json.dump(payload, outfile, ensure_ascii=False, indent=2)
  os.replace(tmp, LLM_RUNTIME_FILE)
  return {
    "configured": True,
    "provider": provider,
    "model": model,
    "key_hint": ("*" * max(0, len(api_key) - 4)) + api_key[-4:],
  }


def provider_presets_for_ui():
  return {
    name: {
      "label": preset["label"],
      "model": preset["model"],
      "api_base": preset["api_base"],
      "key_placeholder": preset["key_placeholder"],
      "models": model_presets_for_ui(name),
    }
    for name, preset in PROVIDER_PRESETS.items()
  }


def model_presets_for_ui(provider=None):
  if provider:
    return list(MODEL_PRESETS.get(provider, []))
  return {name: list(items) for name, items in MODEL_PRESETS.items()}


def resolve_llm_credentials(provider, api_key, model_id=""):
  """Merge form input with saved runtime config; returns (provider, key, base, model)."""
  provider = (provider or "openrouter").lower()
  if provider not in PROVIDER_PRESETS:
    provider = "openrouter"
  preset = PROVIDER_PRESETS[provider]

  api_key = (api_key or "").strip()
  existing = _read_llm_runtime_raw() or {}
  if not api_key:
    api_key = (existing.get("api_key") or "").strip()

  model = (model_id or "").strip() or preset["model"]
  try:
    import llm_verify
    model = llm_verify.normalize_model_for_provider(provider, model)
  except ImportError:
    pass
  api_base = preset["api_base"]
  return provider, api_key, api_base, model


def verify_llm_config(provider, api_key, model_id=""):
  """Probe chat API before starting a game session."""
  import llm_verify

  provider, api_key, api_base, model = resolve_llm_credentials(
    provider, api_key, model_id)
  if not api_key:
    return {
      "ok": False,
      "message": "请填写 API Key（或在启动页保存有效 Key 后留空沿用）",
      "latency_ms": 0,
    }
  result = llm_verify.probe_llm(provider, api_key, api_base, model)
  result["provider"] = provider
  result["model"] = llm_verify.normalize_model_for_provider(provider, model)
  return result


def _on_rm_error(func, path, exc_info):
  """Windows: clear read-only so rmtree can delete reverie-held files."""
  try:
    os.chmod(path, 0o777)
    func(path)
  except OSError:
    pass


def _safe_rmtree(path, retries=6, delay=0.35):
  """Delete a directory tree; retry when Reverie still holds file handles."""
  if not os.path.isdir(path):
    return
  last_err = None
  for attempt in range(retries):
    try:
      shutil.rmtree(path, onerror=_on_rm_error)
      if not os.path.isdir(path):
        return
    except OSError as exc:
      last_err = exc
      time.sleep(delay * (attempt + 1))
  if os.path.isdir(path):
    raise OSError(
      f"无法删除 {path}（请先 stop_all.bat 关闭 Reverie 再开新局）：{last_err}")


def get_base_sim_for_agent_count(agent_count):
  """Always fork from the full 25-person template; trim after copy."""
  clamp_agent_count(agent_count)
  return FULL_ROSTER_BASE


def _filter_persona_json(data, keep_names):
  if not isinstance(data, dict):
    return data
  return {name: data[name] for name in keep_names if name in data}


def trim_live_session_personas(live_dir, agent_count):
  """
  Keep the first <agent_count> personas from the n25 roster; drop the rest
  from meta, persona folders, and spawn positions.
  """
  agent_count = clamp_agent_count(agent_count)
  meta = _read_meta(os.path.basename(live_dir))
  if not meta:
    raise ValueError("live 会话 meta 文件缺失")

  all_names = list(meta.get("persona_names", []))
  if len(all_names) < agent_count:
    raise ValueError(
      f"模板仅有 {len(all_names)} 名居民，至少需要 {agent_count} 名")

  keep = all_names[:agent_count]
  drop = set(all_names) - set(keep)

  meta["persona_names"] = keep
  with open(_meta_path(os.path.basename(live_dir)), "w", encoding="utf-8") as outfile:
    json.dump(meta, outfile, indent=2)

  personas_dir = os.path.join(live_dir, "personas")
  if os.path.isdir(personas_dir):
    for name in drop:
      path = os.path.join(personas_dir, name)
      if os.path.isdir(path):
        _safe_rmtree(path)

  env0_path = os.path.join(live_dir, "environment", "0.json")
  if os.path.isfile(env0_path):
    with open(env0_path, encoding="utf-8") as infile:
      env0 = json.load(infile)
    env0 = _filter_persona_json(env0, keep)
    with open(env0_path, "w", encoding="utf-8") as outfile:
      json.dump(env0, outfile, ensure_ascii=False, indent=2)

  init_path = os.path.join(live_dir, "init_positions.json")
  if os.path.isfile(init_path):
    with open(init_path, encoding="utf-8") as infile:
      init_pos = json.load(infile)
    init_pos = _filter_persona_json(init_pos, keep)
    with open(init_path, "w", encoding="utf-8") as outfile:
      json.dump(init_pos, outfile, ensure_ascii=False, indent=2)

  return keep


def set_active_sim(sim_code):
  meta = _read_meta(sim_code)
  if not meta:
    raise ValueError(f"找不到存档：{sim_code}")

  payload = {
    "sim_code": sim_code,
    "fork_sim_code": meta.get("fork_sim_code", sim_code),
    "agent_count": len(meta.get("persona_names", [])),
    "step": meta.get("step", 0),
  }

  active_path = ACTIVE_SIM_FILE
  if os.path.isfile(active_path):
    try:
      with open(active_path, encoding="utf-8") as infile:
        existing = json.load(infile)
      for key in ("session_token", "mode"):
        if key in existing:
          payload[key] = existing[key]
    except (ValueError, OSError):
      pass

  with open(os.path.join(TEMP_DIR, "curr_sim_code.json"), "w", encoding="utf-8") as outfile:
    json.dump({"sim_code": sim_code}, outfile, indent=2)

  with open(os.path.join(TEMP_DIR, "curr_step.json"), "w", encoding="utf-8") as outfile:
    json.dump({"step": payload["step"]}, outfile, indent=2)

  with open(ACTIVE_SIM_FILE, "w", encoding="utf-8") as outfile:
    json.dump(payload, outfile, indent=2)

  return payload


def reset_live_session(agent_count):
  agent_count = clamp_agent_count(agent_count)
  live_code = "live_session"
  live_dir = os.path.join(STORAGE_DIR, live_code)
  if os.path.isdir(live_dir):
    _safe_rmtree(live_dir)

  fork_sim = get_base_sim_for_agent_count(agent_count)
  fork_dir = os.path.join(STORAGE_DIR, fork_sim)
  if not os.path.isdir(fork_dir):
    raise ValueError(f"找不到基础模板：{fork_sim}")

  copyanything(fork_dir, live_dir)
  meta = _read_meta(live_code)
  meta["fork_sim_code"] = fork_sim
  meta["step"] = 0
  meta["curr_time"] = LIVE_BOOT_TIME
  meta["sec_per_step"] = LIVE_SEC_PER_STEP

  env_dir = os.path.join(live_dir, "environment")
  env0_path = os.path.join(env_dir, "0.json")
  init_path = os.path.join(live_dir, "init_positions.json")
  if os.path.isfile(env0_path):
    shutil.copy(env0_path, init_path)

  keep = trim_live_session_personas(live_dir, agent_count)
  meta = _read_meta(live_code)
  meta["fork_sim_code"] = fork_sim
  meta["step"] = 0
  meta["curr_time"] = LIVE_BOOT_TIME
  meta["sec_per_step"] = LIVE_SEC_PER_STEP
  meta["persona_names"] = keep

  with open(_meta_path(live_code), "w", encoding="utf-8") as outfile:
    json.dump(meta, outfile, indent=2)
  if os.path.isdir(env_dir):
    for name in os.listdir(env_dir):
      if name.endswith(".json"):
        os.remove(os.path.join(env_dir, name))

  mov_dir = os.path.join(live_dir, "movement")
  if os.path.isdir(mov_dir):
    _safe_rmtree(mov_dir)
  os.makedirs(mov_dir, exist_ok=True)

  # Per-NPC independent rendering channels (Live/detective realtime mode).
  # movement_live/{name}.json  : backend -> frontend, one file per NPC + seq
  # environment_live.json      : frontend -> backend, snapshot of all positions
  mov_live_dir = os.path.join(live_dir, "movement_live")
  if os.path.isdir(mov_live_dir):
    _safe_rmtree(mov_live_dir)
  os.makedirs(mov_live_dir, exist_ok=True)
  env_live_path = os.path.join(live_dir, "environment_live.json")
  if os.path.isfile(env_live_path):
    os.remove(env_live_path)

  session_token = str(time.time())
  reset_runtime_status_files(
    "正在初始化，等待后端…", session_token=session_token)

  payload = {
    "sim_code": live_code,
    "fork_sim_code": fork_sim,
    "agent_count": agent_count,
    "step": 0,
    "mode": "live",
    "session_token": session_token,
  }

  with open(os.path.join(TEMP_DIR, "curr_sim_code.json"), "w", encoding="utf-8") as outfile:
    json.dump({"sim_code": live_code}, outfile, indent=2)
  with open(os.path.join(TEMP_DIR, "curr_step.json"), "w", encoding="utf-8") as outfile:
    json.dump({"step": 0}, outfile, indent=2)
  with open(ACTIVE_SIM_FILE, "w", encoding="utf-8") as outfile:
    json.dump(payload, outfile, indent=2)

  return payload


def reset_detective_session(agent_count=DEFAULT_AGENT_COUNT, scenario_id=None):
  """Fork live session and queue boot command for reverie."""
  if scenario_id is None:
    scenario_id = os.environ.get("STL_DEFAULT_SCENARIO", "random")
  payload = reset_live_session(agent_count)
  sim_code = payload["sim_code"]
  session_token = payload.get("session_token", "")

  sim_case_path = os.path.join(STORAGE_DIR, sim_code, "stl_case.json")
  if os.path.isfile(sim_case_path):
    try:
      os.remove(sim_case_path)
    except OSError:
      pass

  outbox = os.path.join(STORAGE_DIR, sim_code, "stl_outbox")
  if os.path.isdir(outbox):
    _safe_rmtree(outbox)
  os.makedirs(outbox, exist_ok=True)
  fresh_state = {
    "step": 0,
    "phase": "INIT",
    "scenario_ready": False,
    "interview_ready": False,
    "game_over": False,
    "accuse_attempts": 0,
    "accuse_attempts_max": 2,
    "accuse_attempts_left": 2,
    "day": 1,
    "day_phase": "morning",
    "meter_snapshot": {
      "requests": 0,
      "failures": 0,
      "prompt_tokens": 0,
      "completion_tokens": 0,
      "total_tokens": 0,
      "estimated_cost_cny": 0.0,
      "elapsed_ms": 0,
    },
    "found_evidence_ids": [],
    "evidence_collected": [],
    "evidence_log": [],
  }
  with open(os.path.join(outbox, "_state.json"), "w", encoding="utf-8") as outfile:
    json.dump(fresh_state, outfile, ensure_ascii=False, indent=2)

  inbox = os.path.join(STORAGE_DIR, sim_code, "stl_inbox")
  os.makedirs(inbox, exist_ok=True)
  boot_path = os.path.join(inbox, "boot.json")
  with open(boot_path, "w", encoding="utf-8") as outfile:
    json.dump({
      "cmd_type": "boot",
      "cmd_id": "boot",
      "scenario_id": scenario_id,
      "seed_hint": session_token,
    }, outfile, indent=2)
  payload["mode"] = "detective"
  payload["scenario_id"] = scenario_id
  with open(ACTIVE_SIM_FILE, "w", encoding="utf-8") as outfile:
    json.dump(payload, outfile, indent=2)
  return payload
