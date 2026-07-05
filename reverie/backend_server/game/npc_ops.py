"""
NPC operation facade — all detective-facing LLM calls go through here.
"""
from __future__ import annotations

import json
from typing import Any, Dict, Optional

from game.models import (
  MAX_ACCUSE_ATTEMPTS,
  ROLE_ACCOMPLICE,
  ROLE_MURDERER,
  ROLE_UNRELATED,
  ROLE_VICTIM,
  ROLE_WITNESS,
)


DEFAULT_ENDINGS = {
  "victory_perfect": (
    "你指认了真凶，动机与手法完全吻合。谎言像被一层层剥开，"
    "真相终于落地；小镇在屈辱与释然之间，暂时恢复了表面的平静。"
  ),
  "victory_partial": (
    "你抓住了真凶，但动机或手法的推理仍有偏差。"
    "尽管如此，关键证据足以让凶手无法脱罪——陪审团会补齐细节，"
    "而你已把这个小镇从谎言里拽出来了一半。"
  ),
  "defeat_wrong_person": (
    "你指认的人喊冤，证据链难以自洽。真凶趁乱隐入人群，案件沦为悬案。"
    "三天里收集的线索散落在笔记本上，像一堆拼不对的碎片。"
    "也许下一次，该更仔细地听每个人说话。"
  ),
  "defeat_timeout": (
    "三天期限已到。小镇继续运转，仿佛什么都没发生。"
    "只有案发现场的空气，提醒着那桩命案仍未了结。"
  ),
}


_TOPIC_KEYS = [
  "whereabouts_night",
  "relationship_with_victim",
  "any_weird_behavior",
  "alibi",
]

_GREET_BY_ROLE = {
  ROLE_MURDERER: "目光游移了一瞬，仍挤出笑容：「侦探，我配合——但请快一点。」",
  ROLE_ACCOMPLICE: "停下手里的事，声音略紧：「想问什么？我会尽量说清楚。」",
  ROLE_WITNESS: "认真地看着你：「我见过一些事，愿把知道的都说出来。」",
  ROLE_UNRELATED: "转过身来，神色平静：「你好，侦探。我会尽量帮忙。」",
  ROLE_VICTIM: "已无法开口。",
}


def _get_persona(rs, npc_name: str):
  if npc_name not in rs.personas:
    raise KeyError(f"unknown npc: {npc_name}")
  return rs.personas[npc_name]


def _case(rs):
  return getattr(rs, "scenario", None)


def npc_greet(rs, cmd: dict) -> dict:
  npc = _get_persona(rs, cmd["npc_name"])
  role = getattr(npc.scratch, "murder_role", ROLE_UNRELATED)
  full = npc.scratch.name
  tail = _GREET_BY_ROLE.get(role, _GREET_BY_ROLE[ROLE_UNRELATED])
  topics = [] if role == ROLE_VICTIM else list(_TOPIC_KEYS)
  return {
    "npc_name": full,
    "greeting": f"{full} {tail}",
    "murder_role": role,
    "topics_available": topics,
  }


def npc_answer(rs, cmd: dict) -> dict:
  npc = _get_persona(rs, cmd["npc_name"])
  topic = cmd.get("topic", "general")
  question = cmd.get("question", cmd.get("content", ""))
  result = npc.detective_qa(topic, question)
  return {
    "npc_name": npc.scratch.name,
    "topic": topic,
    "content": result.get("answer", ""),
    "tone": result.get("tone", "calm"),
    "internal_lying": bool(result.get("internal_lying")),
  }


def npc_react_to_evidence(rs, cmd: dict) -> dict:
  npc = _get_persona(rs, cmd["npc_name"])
  ev_id = cmd.get("evidence_id", "")
  desc = cmd.get("evidence_description", cmd.get("description", ev_id))
  result = npc.react_to_evidence(ev_id, desc)
  if cmd.get("cmd_type") == "confront":
    result["mode"] = "confront"
  elif cmd.get("cmd_type") == "press":
    result["mode"] = "press"
  if npc.scratch.name not in rs.detective_state.pressed_npcs:
    rs.detective_state.pressed_npcs.append(npc.scratch.name)
  return {
    "npc_name": npc.scratch.name,
    "content": result.get("reaction", ""),
    "tone": result.get("tone", "calm"),
    "internal_lying": bool(result.get("internal_lying")),
    "evidence_id": ev_id,
  }


def npc_judge_link(rs, cmd: dict) -> dict:
  case = _case(rs)
  ev_a = cmd.get("evidence_id_a") or cmd.get("evidence_a")
  ev_b = cmd.get("evidence_id_b") or cmd.get("evidence_b")
  npc_name = cmd.get("npc_name")
  valid = False
  hint = "这两份证据似乎无法形成有效关联。"
  if case:
    pe = {p.evidence_id: p for p in case.physical_evidence}
    a, b = pe.get(ev_a), pe.get(ev_b)
    if a and b and a.points_to_npc and a.points_to_npc == b.points_to_npc:
      valid = True
      hint = f"线索都指向 {a.points_to_npc}。"
  return {
    "valid": valid,
    "hint": hint,
    "npc_name": npc_name,
    "evidence_id_a": ev_a,
    "evidence_id_b": ev_b,
  }


def case_reveal(case) -> Dict[str, Any]:
  """Public truth payload for game-over screen."""
  if not case:
    return {}
  return {
    "title": case.title,
    "victim": case.victim,
    "murderer": case.murderer,
    "motive_key": case.motive_key,
    "motive_text": case.motive_text,
    "method_key": case.method_key,
    "method_text": case.method_text,
    "murder_location": case.murder_location,
    "briefing_story": getattr(case, "briefing_story", "") or "",
    "one_liner": case.one_liner,
  }


def npc_narrate_ending(rs, cmd: dict) -> dict:
  from game import llm_meter

  ds = rs.detective_state
  if ds.game_over:
    raise ValueError("游戏已结束，无法再次指认")

  case = _case(rs)
  accused = cmd.get("accused_npc") or cmd.get("suspect_name")
  motive_key = cmd.get("motive_key", "")
  method_key = cmd.get("method_key", "")

  outcome = "defeat_wrong_person"
  if case:
    murderer_ok = accused == case.murderer
    motive_ok = motive_key == case.motive_key
    method_ok = method_key == case.method_key
    if murderer_ok and motive_ok and method_ok:
      outcome = "victory_perfect"
    elif murderer_ok:
      outcome = "victory_partial"
    elif ds.timeout:
      outcome = "defeat_timeout"

  template = ""
  if case and case.endings:
    template = case.endings.get(outcome, case.endings.get("defeat_wrong_person", ""))
  if not template:
    template = DEFAULT_ENDINGS.get(outcome, "")

  narration = template or "案件已结案。"

  ds.accuse_attempts += 1
  ds.accuse_history.append({
    "attempt": ds.accuse_attempts,
    "accused_npc": accused,
    "motive_key": motive_key,
    "method_key": method_key,
    "outcome": outcome,
  })

  if outcome == "victory_perfect":
    ds.game_over = True
  elif ds.accuse_attempts >= MAX_ACCUSE_ATTEMPTS:
    ds.game_over = True

  if ds.game_over:
    ds.accused_finalized = True
    rs.game_phase = "END"

  attempts_left = max(0, MAX_ACCUSE_ATTEMPTS - ds.accuse_attempts)
  result = {
    "outcome": outcome,
    "narration": narration,
    "accused_npc": accused,
    "accuse_attempt": ds.accuse_attempts,
    "accuse_attempts_max": MAX_ACCUSE_ATTEMPTS,
    "accuse_attempts_left": attempts_left,
    "game_over": ds.game_over,
  }
  if ds.game_over and case:
    result["reveal"] = case_reveal(case)
    result["meter_snapshot"] = llm_meter.meter_snapshot()
    result["truth_murderer"] = case.murderer
    result["motive_key"] = case.motive_key
    result["method_key"] = case.method_key
  return result


def heuristic_answer(role: str, topic: str, will_lie: list) -> dict:
  """Deterministic fallback for unit tests without LLM."""
  lying = topic in will_lie or (role == ROLE_MURDERER and topic == "whereabouts_night")
  if lying:
    return {"answer": "我不在场，整晚都在家。", "internal_lying": True, "tone": "nervous"}
  return {"answer": "我会如实配合调查。", "internal_lying": False, "tone": "calm"}
