"""STL 状态机：inbox/outbox、指认同步、同谋 tick。"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime
from typing import Any, Dict, Optional

from utils import fs_storage

from game import llm_meter, npc_ops
from game.atomic_json import atomic_write_json
from game.models import MAX_ACCUSE_ATTEMPTS, ROLE_ACCOMPLICE, ROLE_MURDERER
from game.detective import handle_advance_time
from game.evidence import evidence_log_for_state, handle_search_location
from game.persona_locale import localize_interview_entry, persona_label, persona_labels_map
from game.responses import write_response

_DISPATCH = {
  "greet": npc_ops.npc_greet,
  "ask": npc_ops.npc_answer,
  "press": npc_ops.npc_react_to_evidence,
  "confront": npc_ops.npc_react_to_evidence,
  "link_evidence": npc_ops.npc_judge_link,
  "accuse": npc_ops.npc_narrate_ending,
  "search_location": handle_search_location,
  "advance_time": handle_advance_time,
}

_FIRE_AND_FORGET = {"arrival", "place_bug"}


def _inbox_dir(rs):
  return os.path.join(fs_storage, rs.sim_code, "stl_inbox")


def _outbox_dir(rs):
  return os.path.join(fs_storage, rs.sim_code, "stl_outbox")


def _events_path(rs):
  return os.path.join(_outbox_dir(rs), "_events.jsonl")


def _state_path(rs):
  return os.path.join(_outbox_dir(rs), "_state.json")


def _append_event(rs, event: dict):
  path = _events_path(rs)
  os.makedirs(os.path.dirname(path), exist_ok=True)
  event = dict(event)
  event["ts"] = datetime.now().isoformat(timespec="seconds")
  with open(path, "a", encoding="utf-8") as outfile:
    outfile.write(json.dumps(event, ensure_ascii=False) + "\n")


_last_state_sig = {}
_last_state_write_at = 0.0


def reset_detective_runtime(rs):
  from game.models import DetectiveState
  from game import llm_meter

  global _last_state_sig, _last_state_write_at
  rs.scenario = None
  rs.case_id = None
  rs.game_phase = "INIT"
  rs.pending_ticks = 0
  rs.pending_advance_cmd_id = None
  rs.detective_state = DetectiveState()
  rs.scenario_ready = False
  llm_meter.reset_session()
  _last_state_sig.pop(getattr(rs, "sim_code", ""), None)
  _last_state_write_at = 0.0


def publish_state(rs):
  global _last_state_sig, _last_state_write_at
  ds = rs.detective_state
  case = getattr(rs, "scenario", None)
  payload = {
    "step": rs.step,
    "curr_time": rs.curr_time.strftime("%B %d, %Y, %H:%M:%S"),
    "game_time_hm": rs.curr_time.strftime("%H:%M"),
    "phase": getattr(rs, "game_phase", "RUNNING"),
    "scenario_ready": bool(getattr(rs, "scenario_ready", False)),
    "interview_ready": bool(
      getattr(rs, "scenario_ready", False)
      and not ds.game_over
      and getattr(rs, "game_phase", "") != "END"),
    "game_over": ds.game_over or getattr(rs, "game_phase", "") == "END",
    "accuse_attempts": ds.accuse_attempts,
    "accuse_attempts_max": MAX_ACCUSE_ATTEMPTS,
    "accuse_attempts_left": max(0, MAX_ACCUSE_ATTEMPTS - ds.accuse_attempts),
    "day": ds.day,
    "day_phase": ds.phase,
    "meter_snapshot": llm_meter.meter_snapshot(),
    "found_evidence_ids": list(ds.found_evidence_ids),
    "evidence_collected": list(ds.found_evidence_ids),
    "evidence_log": evidence_log_for_state(rs),
    "interview_log": [
      localize_interview_entry(e)
      for e in (getattr(ds, "interview_log", []) or [])],
    "case_id": getattr(rs, "case_id", None),
  }
  if case:
    payload["case_title"] = case.title
    payload["one_liner"] = case.one_liner
    payload["briefing_story"] = getattr(case, "briefing_story", "") or ""
    payload["murder_location"] = case.murder_location
    payload["victim"] = case.victim
    payload["victim_label"] = persona_label(case.victim)
    payload["persona_labels"] = persona_labels_map(list(rs.personas.keys()))
    from game.search_scene import location_search_label, search_location_options
    payload["search_button_label"] = location_search_label(case.murder_location)
    payload["search_locations"] = search_location_options(case.murder_location)
    if payload["game_over"]:
      payload["reveal"] = npc_ops.case_reveal(case)
      payload["accuse_history"] = list(ds.accuse_history)
  payload["timeout"] = ds.timeout
  sig = (
    payload["step"],
    payload["game_time_hm"],
    payload["phase"],
    payload["scenario_ready"],
    payload["game_over"],
    payload["accuse_attempts"],
    payload["day"],
    payload["day_phase"],
    tuple(payload["found_evidence_ids"]),
    len(payload.get("evidence_log") or []),
    len(payload.get("interview_log") or []),
  )
  now = time.time()
  if sig == _last_state_sig.get(rs.sim_code) and (now - _last_state_write_at) < 0.4:
    return
  path = _state_path(rs)
  try:
    atomic_write_json(path, payload)
    _last_state_sig[rs.sim_code] = sig
    _last_state_write_at = now
  except OSError as exc:
    try:
      import runtime_status
      runtime_status.log_event(
        "WARN", f"STL 状态文件写入失败（Windows 文件锁，将下次重试）：{exc}")
    except Exception:
      pass


def _handle_arrival(rs, cmd: dict):
  x = cmd.get("x", cmd.get("detective_pos", [58, 39])[0])
  y = cmd.get("y", cmd.get("detective_pos", [58, 39])[1])
  loc = cmd.get("location", "investigating")
  rs.detective_state.tile = (int(x), int(y))
  rs.maze.add_event_from_tile(
    ("Detective", "is at", loc, "investigating"), (int(x), int(y)))
  _append_event(rs, {"type": "arrival", "x": x, "y": y, "location": loc})
  if cmd.get("briefing_ack"):
    try:
      from game.scenario import inject_detective_arrival_notice
      inject_detective_arrival_notice(rs)
    except Exception:
      pass


def _handle_place_bug(rs, cmd: dict):
  loc = cmd.get("location_id", "")
  if loc and loc not in rs.detective_state.bugged_locations:
    rs.detective_state.bugged_locations.append(loc)
  _append_event(rs, {"type": "place_bug", "location": loc})


def _inbox_priority(fname: str) -> int:
  low = fname.lower()
  if "accuse_state_sync" in low or low.startswith("accuse_"):
    return 0
  if low == "boot.json" or low.startswith("boot_"):
    return 2
  return 1


def _apply_accuse_state_sync(rs, cmd: dict):
  patch = cmd.get("state_patch") or {}
  ds = rs.detective_state
  for key in (
      "accuse_attempts", "accuse_history", "game_over",
      "accused_finalized", "accuse_attempts_max", "accuse_attempts_left"):
    if key in patch:
      setattr(ds, key, patch[key])
  phase = cmd.get("game_phase")
  if phase:
    rs.game_phase = phase
  publish_state(rs)


def process_inbox(rs):
  inbox = _inbox_dir(rs)
  outbox = _outbox_dir(rs)
  if not os.path.isdir(inbox):
    return

  files = sorted(
    (f for f in os.listdir(inbox) if f.endswith(".json")),
    key=lambda f: (_inbox_priority(f), f))

  for fname in files:
    if not fname.endswith(".json"):
      continue
    path = os.path.join(inbox, fname)
    try:
      with open(path, encoding="utf-8") as infile:
        cmd = json.load(infile)
    except (json.JSONDecodeError, OSError):
      continue

    cmd_type = cmd.get("cmd_type", "")
    cmd_id = cmd.get("cmd_id", fname.replace(".json", ""))

    if cmd_type == "accuse_state_sync":
      try:
        _apply_accuse_state_sync(rs, cmd)
      except Exception as exc:
        _append_event(rs, {"type": "error", "cmd_type": cmd_type, "error": str(exc)})
      try:
        os.unlink(path)
      except OSError:
        pass
      continue

    if cmd_type == "boot":
      from game.scenario import generate_and_inject
      reset_detective_runtime(rs)
      try:
        generate_and_inject(
          rs,
          scenario_id=cmd.get("scenario_id"),
          seed_hint=cmd.get("seed_hint", ""),
          cmd_id=cmd_id,
        )
        rs.game_phase = "DAY_1_MORNING"
        try:
          os.unlink(path)
        except OSError:
          pass
      except Exception as exc:
        write_response(outbox, cmd_id, "boot", False, error=str(exc))
      continue

    if cmd_type in _FIRE_AND_FORGET:
      try:
        if cmd_type == "arrival":
          _handle_arrival(rs, cmd)
        elif cmd_type == "place_bug":
          _handle_place_bug(rs, cmd)
      except Exception as exc:
        _append_event(rs, {"type": "error", "cmd_type": cmd_type, "error": str(exc)})
      try:
        os.unlink(path)
      except OSError:
        pass
      continue

    if cmd_type == "advance_time":
      try:
        os.unlink(path)
      except OSError:
        pass
      rs.pending_ticks = int(cmd.get("ticks", 1))
      rs.pending_advance_cmd_id = cmd_id
      continue

    if cmd_type == "accuse" and rs.detective_state.game_over:
      write_response(outbox, cmd_id, cmd_type, False, error="游戏已结束")
      try:
        os.unlink(path)
      except OSError:
        pass
      continue

    handler = _DISPATCH.get(cmd_type)
    if not handler:
      write_response(outbox, cmd_id, cmd_type, False, error=f"unknown cmd_type {cmd_type}")
      try:
        os.unlink(path)
      except OSError:
        pass
      continue

    try:
      payload = handler(rs, cmd)
      write_response(outbox, cmd_id, cmd_type, True, payload=payload)
      if cmd_type == "accuse":
        publish_state(rs)
    except Exception as exc:
      write_response(outbox, cmd_id, cmd_type, False, error=str(exc))
    try:
      os.unlink(path)
    except OSError:
      pass


def _finish_pending_advance(rs):
  cmd_id = getattr(rs, "pending_advance_cmd_id", None)
  if not cmd_id:
    return
  outbox = _outbox_dir(rs)
  payload = handle_advance_time(rs, {"ticks": 1})
  write_response(outbox, cmd_id, "advance_time", True, payload=payload)
  rs.pending_advance_cmd_id = None
  rs.pending_ticks = 0


def tick_conspire(rs):
  roles = {ROLE_MURDERER, ROLE_ACCOMPLICE}
  tiles: Dict[tuple, list] = {}
  for name, persona in rs.personas.items():
    role = getattr(persona.scratch, "murder_role", "")
    if role not in roles:
      continue
    tile = rs.personas_tile.get(name)
    if tile:
      tiles.setdefault(tile, []).append(name)

  for tile, names in tiles.items():
    if len(names) < 2:
      continue
    a = rs.personas[names[0]]
    b = rs.personas[names[1]]
    data = a.conspire_with(b)
    _append_event(rs, {
      "type": "conspire",
      "tile": list(tile),
      "npcs": names[:2],
      "summary": data.get("event_summary", ""),
    })


def on_tick_end(rs):
  if getattr(rs, "pending_ticks", 0) > 0:
    rs.pending_ticks -= 1
    if rs.pending_ticks <= 0:
      _finish_pending_advance(rs)
  tick_conspire(rs)
  publish_state(rs)


def on_tick_start(rs):
  process_inbox(rs)
