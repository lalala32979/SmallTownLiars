"""
Dynamic real-time tick intervals based on what agents did last step.

Baseline aligned to 2 real seconds = 1 game minute (see utils.py).
"""
from utils import (
  tick_chat_seconds,
  tick_default_seconds,
  tick_execute_chat_seconds,
  tick_execute_default_seconds,
  tick_execute_path_arrived_seconds,
  tick_execute_path_walk_seconds,
  tick_path_arrived_seconds,
  tick_path_walk_seconds,
)


def _classify_one(state):
  if state.get("chatting") or state.get("has_chat"):
    return "chat"
  if state.get("has_planned_path"):
    return "path_walking"
  if state.get("arrived_this_step"):
    return "path_arrived"
  return "default"


_PRIORITY = ("chat", "path_walking", "path_arrived", "default")

_META_BY_MODE = {
  "chat": {
    "tick_mode": "chat",
    "real_wait_seconds": tick_chat_seconds,
    "execute_duration": tick_execute_chat_seconds,
  },
  "path_walking": {
    "tick_mode": "path_walking",
    "real_wait_seconds": tick_path_walk_seconds,
    "execute_duration": tick_execute_path_walk_seconds,
  },
  "path_arrived": {
    "tick_mode": "path_arrived",
    "real_wait_seconds": tick_path_arrived_seconds,
    "execute_duration": tick_execute_path_arrived_seconds,
  },
  "default": {
    "tick_mode": "default",
    "real_wait_seconds": tick_default_seconds,
    "execute_duration": tick_execute_default_seconds,
  },
}


def persona_tick_state(persona, had_planned_path, chat):
  """Snapshot agent state after one cognitive tick."""
  return {
    "had_planned_path": had_planned_path,
    "has_planned_path": bool(persona.scratch.planned_path),
    "arrived_this_step": had_planned_path and not persona.scratch.planned_path,
    "chatting": bool(persona.scratch.chatting_with),
    "has_chat": chat is not None,
  }


def compute_tick_meta(persona_states, walk_tile_seconds=None):
  """
  INPUT: list of per-persona state dicts from persona_tick_state().
  OUTPUT: dict with tick_mode, real_wait_seconds, execute_duration.
  """
  if not persona_states:
    return dict(_META_BY_MODE["default"])

  modes = {_classify_one(st) for st in persona_states}
  for mode in _PRIORITY:
    if mode in modes:
      meta = dict(_META_BY_MODE[mode])
      if mode == "path_walking" and walk_tile_seconds is not None:
        ws = max(0.12, float(walk_tile_seconds))
        meta["execute_duration"] = ws
        meta["real_wait_seconds"] = ws
      return meta
  return dict(_META_BY_MODE["default"])
