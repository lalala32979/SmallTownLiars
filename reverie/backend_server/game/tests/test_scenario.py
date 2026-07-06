import json
import os
import sys

import pytest

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND not in sys.path:
  sys.path.insert(0, BACKEND)

from game.models import (
  CaseScenario, DetectiveState, ROLE_MURDERER, ROLE_VICTIM,
)
from game.scenario import ScenarioGenerator
from game import scenario_roll as sr


PERSONAS = [
  "Wolfgang Schulz", "Isabella Rodriguez", "John Lin",
  "Arthur Burton", "Ayesha Khan", "Klaus Mueller",
]


def test_roll_axes_deterministic():
  pools = sr.load_pools()
  a = sr.roll_axes(pools, PERSONAS, "seed42")
  b = sr.roll_axes(pools, PERSONAS, "seed42")
  assert a.victim == b.victim
  assert a.murderer == b.murderer
  assert a.location == b.location
  assert a.motive_key == b.motive_key


def test_validate_rules_catches_bad_location():
  pools = sr.load_pools()
  roll = sr.roll_axes(pools, PERSONAS, "badloc")
  case = sr.build_skeleton(roll, "test_sim", pools)
  case.murder_location = "Fake Place"
  issues = sr.validate_rules(case, PERSONAS, pools)
  assert any("location" in i for i in issues)


def test_roster_victim_gets_VICTIM_role():
  pools = sr.load_pools()
  roll = sr.roll_axes(pools, PERSONAS, "victimrole")
  case = sr.build_skeleton(roll, "test_sim", pools)
  sec = case.npc_secrets[roll.victim]
  assert sec.role == ROLE_VICTIM
  assert roll.victim in PERSONAS
  assert roll.murderer != roll.victim


def test_generate_from_roll_without_llm(monkeypatch):
  monkeypatch.setattr(
    "utils.llm_configured", lambda: False)
  case = ScenarioGenerator.generate_from_roll(
    "test_sim", PERSONAS, seed_hint="nollm")
  assert case.murderer in PERSONAS
  assert case.victim in PERSONAS
  assert len(case.physical_evidence) >= 3
  assert not sr.validate_rules(case, PERSONAS)


def test_random_scenario_id_uses_roll(monkeypatch):
  monkeypatch.setattr(
    "utils.llm_configured", lambda: False)
  case = ScenarioGenerator.load_or_generate(
    "random", "test_sim", PERSONAS, seed_hint="rid1")
  assert case.murderer in PERSONAS


def test_load_night_at_the_bar():
  case = ScenarioGenerator.load_or_generate(
    "night_at_the_bar", "test_sim", available_personas=[
      "Wolfgang Schulz", "Isabella Rodriguez", "John Lin",
    ])
  assert case.murderer == "Wolfgang Schulz"
  assert case.victim == "Marcus Vale"
  assert len(case.physical_evidence) >= 3
  secret = case.npc_secrets["Wolfgang Schulz"]
  assert secret.role == ROLE_MURDERER


def test_accident_motive_limits_methods():
  pools = sr.load_pools()
  methods_seen = set()
  for i in range(40):
    roll = sr.roll_axes(pools, PERSONAS, f"accident{i}")
    if roll.motive_key == "accident":
      methods_seen.add(roll.method_key)
  if methods_seen:
    assert methods_seen <= {"fall", "blunt"}


def test_narrative_quality_catches_short_briefing():
  pools = sr.load_pools()
  roll = sr.roll_axes(pools, PERSONAS, "shortbrief")
  case = sr.build_skeleton(roll, "test_sim", pools)
  case.briefing_story = "太短了。"
  issues = sr.narrative_quality_issues(case, PERSONAS)
  assert any("too short" in i for i in issues)


def test_default_briefing_varies_by_seed():
  pools = sr.load_pools()
  a = sr.roll_axes(pools, PERSONAS, "brief_a")
  b = sr.roll_axes(pools, PERSONAS, "brief_b")
  story_a = sr.default_briefing_story(a)
  story_b = sr.default_briefing_story(b)
  assert story_a != story_b
  assert not sr.is_skeleton_briefing(story_a)


def test_is_skeleton_briefing_detects_old_template():
  old = (
    "Day-1, 22:15，玫瑰与皇冠酒吧的灯火在雨后的街道上摇曳。"
    "喧闹声像被掐断。酒吧与咖啡馆里只剩下压低的耳语。"
    "你作为外来侦探踏入小镇时，他们愿意开口，却未必说实话。")
  assert sr.is_skeleton_briefing(old)


def test_narrative_quality_catches_initials_in_evidence():
  pools = sr.load_pools()
  roll = sr.roll_axes(pools, PERSONAS, "init_ev")
  case = sr.build_skeleton(roll, "test_sim", pools)
  case.physical_evidence[0].description = (
    "草稿写着听见F.L.和R.P.吵架")
  issues = sr.narrative_quality_issues(case, PERSONAS)
  assert any("abbreviated" in i for i in issues)


def test_narrative_quality_catches_murderer_in_one_liner():
  pools = sr.load_pools()
  roll = sr.roll_axes(pools, PERSONAS, "spoiler1")
  case = sr.build_skeleton(roll, "test_sim", pools)
  case.one_liner = f"{roll.murderer} 是凶手"
  issues = sr.narrative_quality_issues(case, PERSONAS)
  assert any("murderer" in i for i in issues)


def test_detective_state_rejects_unknown_keys():
  with pytest.raises(ValueError):
    DetectiveState.from_dict({"foo": 1})


def test_case_roundtrip(tmp_path):
  case = ScenarioGenerator.load_or_generate("night_at_the_bar", "test_sim")
  path = tmp_path / "case.json"
  case.save(str(path))
  loaded = CaseScenario.load(str(path))
  assert loaded.case_id == case.case_id
  assert loaded.murderer == case.murderer


def test_public_case_brief_from_story():
  from game.name_context import build_public_case_brief, fallback_daily_plan
  from game.models import NPCSecret
  from game.scenario import ensure_npc_daily_plans

  case = ScenarioGenerator.load_or_generate("night_at_the_bar", "test_sim")
  brief = build_public_case_brief(case)
  assert "Marcus Vale" in brief
  assert "Rose" in brief or "酒吧" in brief or "Pub" in brief

  case.npc_daily_plans = {}
  ensure_npc_daily_plans(case, PERSONAS)
  plan = case.npc_daily_plans.get("Wolfgang Schulz", "")
  assert plan
  assert "Day1" in plan

  fb = fallback_daily_plan(
    "John Lin", case, NPCSecret(npc_name="John Lin", role="WITNESS"))
  assert "Marcus" in fb or "命案" in fb
