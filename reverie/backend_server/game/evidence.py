"""
Evidence board and search logic.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from game.models import PhysicalEvidence
from game.search_scene import (
  _fallback_narrative,
  _location_label,
  generate_search_scene,
)
from game.persona_locale import localize_evidence_item


class EvidenceBoard:
  def __init__(self, case):
    self.case = case
    self.found: List[str] = []

  def gate_key(self, day: int, phase: str) -> str:
    return f"day{day}_{phase}"

  def available(self, day: int, phase: str) -> List[PhysicalEvidence]:
    gate = self.gate_key(day, phase)
    out = []
    for ev in self.case.physical_evidence:
      g = getattr(ev, "release_gate", "day1_morning")
      if self._gate_leq(g, gate):
        out.append(ev)
    return out

  def _gate_leq(self, ev_gate: str, current: str) -> bool:
    order = [
      "day1_morning", "day1_afternoon", "day1_night",
      "day2_morning", "day2_afternoon", "day2_night",
      "day3_morning", "day3_afternoon", "day3_night",
    ]
    try:
      return order.index(ev_gate) <= order.index(current)
    except ValueError:
      return True

  def at_location(self, location_id: str) -> List[PhysicalEvidence]:
    loc = location_id.strip().lower()
    return [
      ev for ev in self.case.physical_evidence
      if ev.location.lower() == loc
    ]

  def search_location(self, location_id: str, day: int, phase: str,
                      already_found: List[str],
                      *, ignore_gate: bool = True) -> Dict[str, Any]:
    loc = location_id.strip()
    pool = self.at_location(loc) if ignore_gate else self.available(day, phase)
    newly = []
    for ev in pool:
      if ev.location.lower() != loc.lower():
        continue
      if ev.evidence_id in already_found:
        continue
      newly.append({
        "evidence_id": ev.evidence_id,
        "location": ev.location,
        "description": ev.description,
        "is_key": ev.is_key,
        "points_to_npc": ev.points_to_npc,
      })

    already_here = [
      eid for eid in already_found
      if any(ev.evidence_id == eid for ev in self.at_location(loc))
    ]
    remaining = [
      ev for ev in pool
      if ev.evidence_id not in already_found
      and ev.evidence_id not in {n["evidence_id"] for n in newly}
    ]

    hint = ""
    if not newly:
      if remaining:
        hint = "似乎还有细节值得更仔细地搜查，换个角度再试试。"
      elif already_here:
        hint = "这里的线索你已经记录过了，暂时没有新发现。完整记录见右侧「线索本」。"
      elif not self.at_location(loc):
        hint = "此地与案情关联不大，或许该去别处看看。"
      else:
        hint = "仔细搜查后，暂未发现可用物证。"

    known_at_location = []
    for ev in self.at_location(loc):
      if ev.evidence_id in already_found:
        known_at_location.append({
          "evidence_id": ev.evidence_id,
          "location": ev.location,
          "description": ev.description,
          "is_key": ev.is_key,
          "points_to_npc": ev.points_to_npc,
        })

    return {
      "location": loc,
      "newly_found": newly,
      "remaining_hint": hint,
      "already_found_here": already_here,
      "known_at_location": known_at_location,
    }


def _journal_entry_for(ds, item: dict, *, location_label: str, found_at: str) -> dict:
  return localize_evidence_item({
    "evidence_id": item["evidence_id"],
    "description": item.get("description", ""),
    "location": item.get("location", ""),
    "location_label": location_label,
    "is_key": bool(item.get("is_key")),
    "points_to_npc": item.get("points_to_npc"),
    "discovery_line": item.get("discovery_line", ""),
    "found_at": found_at,
  })


def _append_journal(ds, entry: dict) -> None:
  journal = getattr(ds, "evidence_journal", None)
  if journal is None:
    ds.evidence_journal = []
    journal = ds.evidence_journal
  for i, row in enumerate(journal):
    if row.get("evidence_id") == entry.get("evidence_id"):
      journal[i] = {**row, **entry}
      return
  journal.append(entry)


def evidence_log_for_state(rs) -> List[Dict[str, Any]]:
  """Merge journal + case files for HUD / notebook."""
  case = getattr(rs, "scenario", None)
  ds = rs.detective_state
  if not case:
    return []

  journal_by_id = {
    row.get("evidence_id"): row
    for row in getattr(ds, "evidence_journal", [])
    if row.get("evidence_id")
  }
  out = []
  for eid in ds.found_evidence_ids:
    row = dict(journal_by_id.get(eid, {}))
    pe = next(
      (p for p in case.physical_evidence if p.evidence_id == eid), None)
    if not pe:
      if row:
        out.append(row)
      continue
    out.append(localize_evidence_item({
      "evidence_id": eid,
      "description": pe.description,
      "location": pe.location,
      "location_label": row.get("location_label") or _location_label(pe.location),
      "is_key": pe.is_key,
      "points_to_npc": pe.points_to_npc,
      "discovery_line": row.get("discovery_line", ""),
      "found_at": row.get("found_at", ""),
    }))
  return out


def handle_search_location(rs, cmd: dict) -> dict:
  case = getattr(rs, "scenario", None)
  loc = cmd.get("location_id", "")
  if not case:
    return {
      "location": loc,
      "location_label": loc,
      "newly_found": [],
      "known_at_location": [],
      "scene_narrative": "案件尚未加载，无法搜查。",
      "remaining_hint": "案件尚未加载。",
      "evidence_log": [],
    }

  board = EvidenceBoard(case)
  ds = rs.detective_state
  result = board.search_location(
    loc,
    ds.day,
    ds.phase,
    ds.found_evidence_ids,
    ignore_gate=True,
  )

  game_time_hm = ""
  try:
    game_time_hm = rs.curr_time.strftime("%H:%M")
  except Exception:
    pass

  location_label = _location_label(loc)

  # Re-search with no new items: skip LLM for instant feedback.
  if result["newly_found"]:
    try:
      scene = generate_search_scene(
        case,
        loc,
        game_time_hm=game_time_hm,
        day=ds.day,
        phase=ds.phase,
        newly_found=result["newly_found"],
        already_found_at_location=result.get("already_found_here", []),
        empty_hint=result.get("remaining_hint", ""),
      )
      location_label = scene.get("location_label", location_label)
    except Exception:
      scene = _fallback_narrative(
        case,
        location_label,
        result["newly_found"],
        result.get("already_found_here", []),
        result.get("remaining_hint", ""),
      )
      scene["location_label"] = location_label
  else:
    scene = _fallback_narrative(
      case,
      location_label,
      [],
      result.get("already_found_here", []),
      result.get("remaining_hint", ""),
    )
    scene["location_label"] = location_label

  found_stamp = f"第{ds.day}天 {game_time_hm}".strip()
  for item in result["newly_found"]:
    eid = item["evidence_id"]
    if eid not in ds.found_evidence_ids:
      ds.found_evidence_ids.append(eid)
    _append_journal(
      ds,
      _journal_entry_for(
        ds, item, location_label=location_label, found_at=found_stamp),
    )

  if cmd.get("detective_pos"):
    ds.tile = tuple(cmd["detective_pos"][:2])

  log = evidence_log_for_state(rs)
  return {
    "location": result["location"],
    "location_label": location_label,
    "newly_found": [localize_evidence_item(i) for i in result["newly_found"]],
    "known_at_location": [
      localize_evidence_item(i) for i in result.get("known_at_location", [])],
    "remaining_hint": result["remaining_hint"],
    "scene_narrative": scene.get("scene_narrative", ""),
    "evidence_count": len(ds.found_evidence_ids),
    "evidence_log": log,
    "notebook_hint": (
      "已记入线索本。" if result["newly_found"]
      else ("打开右侧「线索本」可查看已掌握的物证。" if log else "")
    ),
  }
