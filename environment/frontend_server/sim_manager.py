"""
Simulation save management for the web launcher.
"""
import json
import os
import re
import shutil
from datetime import datetime

from global_methods import copyanything

STORAGE_DIR = "storage"
TEMP_DIR = "temp_storage"
ACTIVE_SIM_FILE = os.path.join(TEMP_DIR, "active_sim.json")

PROTECTED_SIMS = {
  "base_the_ville_isabella_maria_klaus",
  "base_the_ville_n25",
  "live_session",
}

BASE_BY_AGENT_COUNT = {
  3: "base_the_ville_isabella_maria_klaus",
  25: "base_the_ville_n25",
}

SIM_NAME_PATTERN = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$")


def _meta_path(sim_code):
  return os.path.join(STORAGE_DIR, sim_code, "reverie", "meta.json")


def _is_valid_sim_name(sim_code):
  if not sim_code or not SIM_NAME_PATTERN.match(sim_code):
    return False
  if sim_code.startswith("base_the_ville"):
    return False
  return True


def _read_meta(sim_code):
  meta_file = _meta_path(sim_code)
  if not os.path.isfile(meta_file):
    return None
  with open(meta_file, encoding="utf-8") as infile:
    return json.load(infile)


def get_base_sim_for_agent_count(agent_count):
  agent_count = int(agent_count)
  if agent_count not in BASE_BY_AGENT_COUNT:
    raise ValueError("agent_count must be 3 or 25")
  return BASE_BY_AGENT_COUNT[agent_count]


def list_saves():
  saves = []
  if not os.path.isdir(STORAGE_DIR):
    return saves

  for name in os.listdir(STORAGE_DIR):
    path = os.path.join(STORAGE_DIR, name)
    meta_file = _meta_path(name)
    if not os.path.isdir(path) or not os.path.isfile(meta_file):
      continue

    meta = _read_meta(name)
    if not meta:
      continue

    persona_names = meta.get("persona_names", [])
    mtime = os.path.getmtime(meta_file)
    saves.append({
      "sim_code": name,
      "agent_count": len(persona_names),
      "step": meta.get("step", 0),
      "fork_sim_code": meta.get("fork_sim_code", ""),
      "start_date": meta.get("start_date", ""),
      "curr_time": meta.get("curr_time", ""),
      "protected": name in PROTECTED_SIMS,
      "updated_at": datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M:%S"),
    })

  saves.sort(key=lambda item: (item["protected"], item["updated_at"]), reverse=True)
  return saves


def create_save(sim_code, agent_count):
  sim_code = sim_code.strip()
  if not _is_valid_sim_name(sim_code):
    raise ValueError("Invalid save name. Use letters, numbers, _ or - only.")

  target_dir = os.path.join(STORAGE_DIR, sim_code)
  if os.path.exists(target_dir):
    raise ValueError(f"Save already exists: {sim_code}")

  fork_sim = get_base_sim_for_agent_count(agent_count)
  fork_dir = os.path.join(STORAGE_DIR, fork_sim)
  if not os.path.isdir(fork_dir):
    raise ValueError(f"Base template not found: {fork_sim}")

  copyanything(fork_dir, target_dir)

  meta = _read_meta(sim_code)
  meta["fork_sim_code"] = fork_sim
  with open(_meta_path(sim_code), "w", encoding="utf-8") as outfile:
    json.dump(meta, outfile, indent=2)

  return {
    "sim_code": sim_code,
    "agent_count": len(meta.get("persona_names", [])),
    "fork_sim_code": fork_sim,
  }


def delete_save(sim_code):
  sim_code = sim_code.strip()
  if sim_code in PROTECTED_SIMS:
    raise ValueError("Cannot delete protected base templates.")

  target_dir = os.path.join(STORAGE_DIR, sim_code)
  if not os.path.isdir(target_dir):
    raise ValueError(f"Save not found: {sim_code}")

  shutil.rmtree(target_dir)
  return {"sim_code": sim_code}


def set_active_sim(sim_code):
  meta = _read_meta(sim_code)
  if not meta:
    raise ValueError(f"Save not found: {sim_code}")

  payload = {
    "sim_code": sim_code,
    "fork_sim_code": meta.get("fork_sim_code", sim_code),
    "agent_count": len(meta.get("persona_names", [])),
    "step": meta.get("step", 0),
  }

  with open(os.path.join(TEMP_DIR, "curr_sim_code.json"), "w", encoding="utf-8") as outfile:
    json.dump({"sim_code": sim_code}, outfile, indent=2)

  with open(os.path.join(TEMP_DIR, "curr_step.json"), "w", encoding="utf-8") as outfile:
    json.dump({"step": payload["step"]}, outfile, indent=2)

  with open(ACTIVE_SIM_FILE, "w", encoding="utf-8") as outfile:
    json.dump(payload, outfile, indent=2)

  return payload


def reset_live_session(agent_count):
  live_code = "live_session"
  live_dir = os.path.join(STORAGE_DIR, live_code)
  if os.path.isdir(live_dir):
    shutil.rmtree(live_dir)

  fork_sim = get_base_sim_for_agent_count(agent_count)
  fork_dir = os.path.join(STORAGE_DIR, fork_sim)
  if not os.path.isdir(fork_dir):
    raise ValueError(f"Base template not found: {fork_sim}")

  copyanything(fork_dir, live_dir)
  meta = _read_meta(live_code)
  meta["fork_sim_code"] = fork_sim
  meta["step"] = 0
  with open(_meta_path(live_code), "w", encoding="utf-8") as outfile:
    json.dump(meta, outfile, indent=2)

  env_dir = os.path.join(live_dir, "environment")
  env0_path = os.path.join(env_dir, "0.json")
  init_path = os.path.join(live_dir, "init_positions.json")
  if os.path.isfile(env0_path):
    shutil.copy(env0_path, init_path)
  if os.path.isdir(env_dir):
    for name in os.listdir(env_dir):
      if name.endswith(".json"):
        os.remove(os.path.join(env_dir, name))

  mov_dir = os.path.join(live_dir, "movement")
  if os.path.isdir(mov_dir):
    shutil.rmtree(mov_dir)
  os.makedirs(mov_dir, exist_ok=True)

  payload = {
    "sim_code": live_code,
    "fork_sim_code": fork_sim,
    "agent_count": len(meta.get("persona_names", [])),
    "step": 0,
    "mode": "live",
  }

  with open(os.path.join(TEMP_DIR, "curr_sim_code.json"), "w", encoding="utf-8") as outfile:
    json.dump({"sim_code": live_code}, outfile, indent=2)
  with open(os.path.join(TEMP_DIR, "curr_step.json"), "w", encoding="utf-8") as outfile:
    json.dump({"step": 0}, outfile, indent=2)
  with open(ACTIVE_SIM_FILE, "w", encoding="utf-8") as outfile:
    json.dump(payload, outfile, indent=2)

  return payload
