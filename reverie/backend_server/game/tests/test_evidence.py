import os
import sys

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND not in sys.path:
  sys.path.insert(0, BACKEND)

from game.evidence import EvidenceBoard, evidence_log_for_state, handle_search_location
from game.models import CaseScenario, DetectiveState, PhysicalEvidence
from game.search_scene import generate_search_scene, location_search_label, search_location_options


class _Rs:
  def __init__(self, case):
    self.scenario = case
    self.detective_state = DetectiveState()
    from datetime import datetime
    self.curr_time = datetime(2023, 2, 13, 10, 30)


def _minimal_case():
  return CaseScenario(
    case_id="test_case",
    sim_code="test",
    title="测试谜案",
    seed_hint="",
    victim="Marcus Vale",
    victim_backstory="外来商人。",
    murderer="Wolfgang Schulz",
    murderer_motive="掩盖债务。",
    accomplices=[],
    witnesses=[],
    murder_time="Day-1, 22:15",
    murder_location="The Rose and Crown Pub",
    murder_method="poison",
    one_liner="酒吧中毒案。",
    briefing_story="夜色笼罩小镇，酒吧里传来惊呼，Marcus Vale 倒在吧台边。",
    physical_evidence=[
      PhysicalEvidence(
        evidence_id="P1",
        location="The Rose and Crown Pub",
        description="空药瓶",
        is_key=True,
        points_to_npc="Wolfgang Schulz",
      ),
    ],
  )


def test_search_finds_evidence_without_gate():
  case = _minimal_case()
  board = EvidenceBoard(case)
  result = board.search_location(
    "The Rose and Crown Pub", 1, "morning", [], ignore_gate=True)
  assert len(result["newly_found"]) == 1
  assert result["newly_found"][0]["evidence_id"] == "P1"


def test_search_skips_already_found():
  case = _minimal_case()
  board = EvidenceBoard(case)
  result = board.search_location(
    "The Rose and Crown Pub", 1, "morning", ["P1"], ignore_gate=True)
  assert result["newly_found"] == []
  assert "记录" in result["remaining_hint"] or "没有" in result["remaining_hint"]


def test_handle_search_location_returns_narrative():
  rs = _Rs(_minimal_case())
  out = handle_search_location(rs, {"location_id": "The Rose and Crown Pub"})
  assert out["scene_narrative"]
  assert len(out["newly_found"]) == 1
  assert "P1" in rs.detective_state.found_evidence_ids
  assert len(out["evidence_log"]) == 1
  assert rs.detective_state.evidence_journal


def test_research_skips_llm_and_returns_known():
  rs = _Rs(_minimal_case())
  handle_search_location(rs, {"location_id": "The Rose and Crown Pub"})
  out = handle_search_location(rs, {"location_id": "The Rose and Crown Pub"})
  assert out["newly_found"] == []
  assert out["scene_narrative"]
  assert len(out.get("known_at_location") or []) == 1
  assert out.get("notebook_hint")


def test_evidence_log_for_state():
  rs = _Rs(_minimal_case())
  handle_search_location(rs, {"location_id": "The Rose and Crown Pub"})
  log = evidence_log_for_state(rs)
  assert len(log) == 1
  assert log[0]["evidence_id"] == "P1"


def test_generate_search_scene_fallback():
  case = _minimal_case()
  scene = generate_search_scene(
    case,
    "The Rose and Crown Pub",
    newly_found=[{
      "evidence_id": "P1",
      "description": "空药瓶",
      "is_key": True,
    }],
  )
  assert "scene_narrative" in scene
  assert len(scene["scene_narrative"]) > 10


def test_location_search_label():
  assert location_search_label("The Rose and Crown Pub") == "搜酒吧"


def test_search_location_options_marks_murder_site():
  opts = search_location_options("The Rose and Crown Pub")
  assert len(opts) >= 5
  murder = next(o for o in opts if o["id"] == "The Rose and Crown Pub")
  assert "案发地" in murder["display_label"]


def test_location_locale_translates_address():
  from game.location_locale import location_label, translate_address
  assert location_label("The Rose and Crown Pub") == "玫瑰与皇冠酒吧"
  assert "霍布斯" in translate_address("the_ville:Hobbs Cafe:cafe:cooking area")
  assert "莫雷诺" in translate_address("the_ville:Moreno family's house:kitchen")
