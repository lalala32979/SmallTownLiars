"""指认判定（纯规则，不走 LLM）。"""
from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict, Tuple

from game.models import MAX_ACCUSE_ATTEMPTS

_REVEAL_KEYS = (
  "title", "victim", "murderer", "motive_key", "motive_text",
  "method_key", "method_text", "murder_location", "one_liner",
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


def case_reveal_dict(case: Dict[str, Any]) -> Dict[str, Any]:
  if not case:
    return {}
  out = {k: case.get(k) for k in _REVEAL_KEYS}
  out["briefing_story"] = case.get("briefing_story") or ""
  try:
    from game.persona_locale import persona_label
    from game.location_locale import location_label
    if out.get("victim"):
      out["victim_label"] = persona_label(out["victim"])
    if out.get("murderer"):
      out["murderer_label"] = persona_label(out["murderer"])
    if out.get("murder_location"):
      out["murder_location_label"] = location_label(out["murder_location"])
  except ImportError:
    pass
  return out


def apply_accuse(
    case: Dict[str, Any],
    state: Dict[str, Any],
    cmd: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
  state = deepcopy(state or {})
  if state.get("game_over"):
    raise ValueError("游戏已结束，无法再次指认")

  accused = cmd.get("accused_npc") or cmd.get("suspect_name")
  motive_key = cmd.get("motive_key", "")
  method_key = cmd.get("method_key", "")

  outcome = "defeat_wrong_person"
  if case:
    murderer_ok = accused == case.get("murderer")
    motive_ok = motive_key == case.get("motive_key")
    method_ok = method_key == case.get("method_key")
    if murderer_ok and motive_ok and method_ok:
      outcome = "victory_perfect"
    elif murderer_ok:
      outcome = "victory_partial"
    elif state.get("timeout"):
      outcome = "defeat_timeout"

  endings = case.get("endings") or {}
  template = endings.get(outcome) or endings.get("defeat_wrong_person", "")
  if not template:
    template = DEFAULT_ENDINGS.get(outcome, "")
  narration = template or "案件已结案。"

  attempts = int(state.get("accuse_attempts") or 0) + 1
  history = list(state.get("accuse_history") or [])
  history.append({
    "attempt": attempts,
    "accused_npc": accused,
    "motive_key": motive_key,
    "method_key": method_key,
    "outcome": outcome,
  })

  game_over = False
  if outcome == "victory_perfect":
    game_over = True
  elif attempts >= MAX_ACCUSE_ATTEMPTS:
    game_over = True

  attempts_left = max(0, MAX_ACCUSE_ATTEMPTS - attempts)
  state.update({
    "accuse_attempts": attempts,
    "accuse_history": history,
    "game_over": game_over,
    "accused_finalized": game_over,
    "accuse_attempts_max": MAX_ACCUSE_ATTEMPTS,
    "accuse_attempts_left": attempts_left,
  })
  if game_over:
    state["phase"] = "END"

  result = {
    "outcome": outcome,
    "narration": narration,
    "accused_npc": accused,
    "accuse_attempt": attempts,
    "accuse_attempts_max": MAX_ACCUSE_ATTEMPTS,
    "accuse_attempts_left": attempts_left,
    "game_over": game_over,
  }
  if game_over and case:
    result["reveal"] = case_reveal_dict(case)
    result["meter_snapshot"] = dict(state.get("meter_snapshot") or {})
    result["truth_murderer"] = case.get("murderer")
    result["motive_key"] = case.get("motive_key")
    result["method_key"] = case.get("method_key")
    state["reveal"] = result["reveal"]

  return result, state
