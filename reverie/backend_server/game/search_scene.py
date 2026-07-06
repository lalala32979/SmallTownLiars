"""搜查场景叙事（LLM + 规则 fallback）。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from game.location_locale import (
  location_label as _location_label,
  location_search_short as location_search_label,
)

_PROMPT_DIR = Path(__file__).resolve().parent / "prompts"

_PHASE_ZH = {
  "morning": "上午",
  "afternoon": "下午",
  "night": "夜间",
}


def search_location_options(murder_location: str = "") -> List[Dict[str, str]]:
  murder = (murder_location or "").strip().lower()
  out: List[Dict[str, str]] = []
  try:
    pools_path = Path(__file__).resolve().parent / "scenario_pools.json"
    if pools_path.is_file():
      with open(pools_path, encoding="utf-8") as infile:
        pools = json.load(infile)
      for entry in pools.get("locations", []):
        lid = (entry.get("id") or "").strip()
        if not lid:
          continue
        label = _location_label(lid)
        display = f"{label}（案发地）" if lid.lower() == murder else label
        out.append({
          "id": lid,
          "label": label,
          "display_label": display,
        })
  except (OSError, ValueError, json.JSONDecodeError):
    pass
  if not out and murder_location:
    loc_label = _location_label(murder_location)
    out.append({
      "id": murder_location,
      "label": loc_label,
      "display_label": loc_label,
    })
  return out


def _fallback_narrative(
    case,
    location_label: str,
    newly_found: List[dict],
    already_found: List[str],
    empty_hint: str,
) -> Dict[str, Any]:
  if newly_found:
    lines = [f"你仔细搜查了{location_label}。"]
    if getattr(case, "briefing_story", ""):
      excerpt = case.briefing_story.strip().split("\n")[0][:80]
      if excerpt:
        lines.append(excerpt)
    lines.append("")
    notes = []
    for item in newly_found:
      desc = item.get("description", "")
      line = f"你在角落发现了异常：{desc}"
      notes.append({
        "evidence_id": item["evidence_id"],
        "discovery_line": line,
      })
      lines.append(f"· {desc}")
    return {
      "scene_narrative": "\n".join(lines).strip(),
      "evidence_notes": notes,
    }

  if already_found:
    narrative = (
      f"你再次走遍{location_label}的每个角落。"
      f"先前标记的线索仍在原位，暂时没有新的发现。"
    )
  else:
    narrative = empty_hint or f"你把{location_label}搜了一遍，暂未发现可用物证。"

  return {"scene_narrative": narrative, "evidence_notes": []}


def generate_search_scene(
    case,
    location_id: str,
    *,
    game_time_hm: str = "",
    day: int = 1,
    phase: str = "morning",
    newly_found: Optional[List[dict]] = None,
    already_found_at_location: Optional[List[str]] = None,
    empty_hint: str = "",
) -> Dict[str, Any]:
  newly_found = newly_found or []
  already_found_at_location = already_found_at_location or []
  location_label = _location_label(location_id)
  phase_zh = _PHASE_ZH.get(phase, phase)

  from utils import llm_configured

  if not llm_configured():
    out = _fallback_narrative(
      case, location_label, newly_found, already_found_at_location, empty_hint)
    out["location_label"] = location_label
    return out

  from persona.prompt_template import gpt_structure as gs

  prompt_path = _PROMPT_DIR / "search_scene_generate.txt"
  system = prompt_path.read_text(encoding="utf-8") if prompt_path.is_file() else ""

  pe_payload = [
    {
      "evidence_id": e.get("evidence_id"),
      "description": e.get("description"),
      "is_key": e.get("is_key"),
    }
    for e in newly_found
  ]
  already_desc = []
  for ev in getattr(case, "physical_evidence", []):
    if ev.evidence_id in already_found_at_location:
      if ev.location.lower() == location_id.lower():
        already_desc.append({
          "evidence_id": ev.evidence_id,
          "description": ev.description,
        })

  user = (
    f"{system}\n\n"
    f"案件标题：{case.title}\n"
    f"前情提要：{getattr(case, 'briefing_story', '') or case.one_liner}\n"
    f"死者：{case.victim}\n"
    f"案发地点：{case.murder_location}\n"
    f"案发时间：{case.murder_time}\n"
    f"当前搜查地点：{location_label}（{location_id}）\n"
    f"游戏时间：第{day}天 {phase_zh} {game_time_hm}\n"
    f"本次新发现物证：{json.dumps(pe_payload, ensure_ascii=False)}\n"
    f"该地点已掌握物证：{json.dumps(already_desc, ensure_ascii=False)}\n"
    f"搜查无果时的提示语（可参考）：{empty_hint}\n"
  )

  data = gs.chat_json(user, caller="search.scene", max_tokens=900)
  narrative = (data.get("scene_narrative") or "").strip()
  notes = data.get("evidence_notes") or []

  if not narrative or len(narrative) < 20:
    out = _fallback_narrative(
      case, location_label, newly_found, already_found_at_location, empty_hint)
  else:
    out = {"scene_narrative": narrative, "evidence_notes": notes}

  note_map = {
    str(n.get("evidence_id")): (n.get("discovery_line") or "").strip()
    for n in out.get("evidence_notes", [])
    if n.get("evidence_id")
  }
  for item in newly_found:
    eid = item.get("evidence_id", "")
    if eid in note_map and note_map[eid]:
      item["discovery_line"] = note_map[eid]

  out["location_label"] = location_label
  return out
