"""NPC 询问/搜证/指认等侦探交互入口。"""
from __future__ import annotations

from typing import Any, Dict

from game.models import (
  ROLE_ACCOMPLICE,
  ROLE_MURDERER,
  ROLE_UNRELATED,
  ROLE_VICTIM,
  ROLE_WITNESS,
)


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


def _append_interview_log(rs, npc_name: str, role: str, kind: str, content: str, **extra):
  if not content:
    return
  ds = rs.detective_state
  log = getattr(ds, "interview_log", None)
  if log is None:
    ds.interview_log = []
    log = ds.interview_log
  entry = {
    "npc_name": npc_name,
    "role": role,
    "kind": kind,
    "content": content,
    "at": rs.curr_time.strftime("%H:%M"),
  }
  entry.update(extra)
  log.append(entry)


def npc_greet(rs, cmd: dict) -> dict:
  npc = _get_persona(rs, cmd["npc_name"])
  role = getattr(npc.scratch, "murder_role", ROLE_UNRELATED)
  full = npc.scratch.name
  tail = _GREET_BY_ROLE.get(role, _GREET_BY_ROLE[ROLE_UNRELATED])
  topics = [] if role == ROLE_VICTIM else list(_TOPIC_KEYS)
  greeting = f"{full} {tail}"
  _append_interview_log(rs, full, "npc", "greeting", greeting)
  return {
    "npc_name": full,
    "greeting": greeting,
    "murder_role": role,
    "topics_available": topics,
  }


def npc_answer(rs, cmd: dict) -> dict:
  npc = _get_persona(rs, cmd["npc_name"])
  topic = cmd.get("topic", "general")
  question = cmd.get("question", cmd.get("content", ""))
  _append_interview_log(
    rs, npc.scratch.name, "detective", "question", question, topic=topic)
  result = npc.detective_qa(topic, question)
  answer = result.get("answer", "")
  _append_interview_log(
    rs, npc.scratch.name, "npc", "answer", answer,
    topic=topic, tone=result.get("tone", "calm"))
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
      from game.persona_locale import persona_label
      hint = f"线索都指向 {persona_label(a.points_to_npc)}。"
  return {
    "valid": valid,
    "hint": hint,
    "npc_name": npc_name,
    "evidence_id_a": ev_a,
    "evidence_id_b": ev_b,
  }


def case_reveal(case) -> Dict[str, Any]:
  from game.accuse_resolve import case_reveal_dict
  if not case:
    return {}
  if hasattr(case, "to_dict"):
    return case_reveal_dict(case.to_dict())
  if isinstance(case, dict):
    return case_reveal_dict(case)
  return {}


def npc_narrate_ending(rs, cmd: dict) -> dict:
  from game.accuse_resolve import apply_accuse

  ds = rs.detective_state
  if ds.game_over:
    raise ValueError("游戏已结束，无法再次指认")

  case = _case(rs)
  case_d = case.to_dict() if case else {}
  state_d = ds.to_dict()
  result, new_state = apply_accuse(case_d, state_d, cmd)

  ds.accuse_attempts = new_state["accuse_attempts"]
  ds.accuse_history = new_state["accuse_history"]
  ds.game_over = new_state["game_over"]
  ds.accused_finalized = new_state.get("accused_finalized", False)

  if new_state.get("game_over"):
    rs.game_phase = "END"

  return result


def heuristic_answer(role: str, topic: str, will_lie: list) -> dict:
  lying = topic in will_lie or (role == ROLE_MURDERER and topic == "whereabouts_night")
  if lying:
    return {"answer": "我不在场，整晚都在家。", "internal_lying": True, "tone": "nervous"}
  return {"answer": "我会如实配合调查。", "internal_lying": False, "tone": "calm"}
