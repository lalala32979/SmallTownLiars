import os
import sys

import pytest

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND not in sys.path:
  sys.path.insert(0, BACKEND)

from game.models import MAX_ACCUSE_ATTEMPTS, CaseScenario, DetectiveState
from game.npc_ops import npc_narrate_ending


class _FakeRS:
  def __init__(self, case=None):
    self.detective_state = DetectiveState()
    self.game_phase = "RUNNING"
    self.scenario = case


def _minimal_case(**overrides):
  base = dict(
    case_id="t",
    sim_code="live_session",
    title="Test",
    seed_hint="",
    victim="Alice",
    victim_backstory="",
    murderer="Bob",
    murderer_motive="greed",
    accomplices=[],
    witnesses=["Carol"],
    murder_location="Pub",
    murder_time="night",
    murder_method="poison",
    motive_key="greed",
    motive_text="贪婪",
    method_key="poison",
    method_text="投毒",
    one_liner="test",
    endings={},
  )
  base.update(overrides)
  return CaseScenario(**base)


def test_first_wrong_accuse_continues_game():
  rs = _FakeRS(_minimal_case())
  out = npc_narrate_ending(rs, {
    "accused_npc": "Carol",
    "motive_key": "greed",
    "method_key": "poison",
  })
  assert out["outcome"] == "defeat_wrong_person"
  assert out["accuse_attempt"] == 1
  assert out["accuse_attempts_left"] == 1
  assert out["game_over"] is False
  assert rs.game_phase == "RUNNING"


def test_second_accuse_ends_game():
  rs = _FakeRS(_minimal_case())
  npc_narrate_ending(rs, {
    "accused_npc": "Carol",
    "motive_key": "greed",
    "method_key": "poison",
  })
  out = npc_narrate_ending(rs, {
    "accused_npc": "Carol",
    "motive_key": "greed",
    "method_key": "poison",
  })
  assert out["accuse_attempt"] == MAX_ACCUSE_ATTEMPTS
  assert out["game_over"] is True
  assert rs.game_phase == "END"
  assert out["reveal"]["murderer"] == "Bob"


def test_perfect_accuse_ends_immediately():
  rs = _FakeRS(_minimal_case())
  out = npc_narrate_ending(rs, {
    "accused_npc": "Bob",
    "motive_key": "greed",
    "method_key": "poison",
  })
  assert out["outcome"] == "victory_perfect"
  assert out["game_over"] is True
  assert rs.game_phase == "END"


def test_accuse_blocked_after_game_over():
  rs = _FakeRS(_minimal_case())
  rs.detective_state.game_over = True
  with pytest.raises(ValueError, match="游戏已结束"):
    npc_narrate_ending(rs, {"accused_npc": "Bob"})
