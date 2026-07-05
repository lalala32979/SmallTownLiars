import sys
import os

import pytest

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND not in sys.path:
  sys.path.insert(0, BACKEND)

from game.models import ROLE_MURDERER, ROLE_WITNESS
from game.npc_ops import heuristic_answer


def test_murderer_lies_on_whereabouts():
  trials = 10
  lies = sum(
    1 for _ in range(trials)
    if heuristic_answer(ROLE_MURDERER, "whereabouts_night", ["whereabouts_night"])["internal_lying"]
  )
  assert lies / trials >= 0.9


def test_innocent_consistent():
  trials = 10
  honest = sum(
    1 for _ in range(trials)
    if not heuristic_answer(ROLE_WITNESS, "whereabouts_night", [])["internal_lying"]
  )
  assert honest / trials >= 0.8
