import os
import sys

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND not in sys.path:
  sys.path.insert(0, BACKEND)

from game.persona_locale import (
  has_abbreviated_names,
  localize_evidence_item,
  normalize_player_names_in_text,
  persona_label,
)


def test_persona_label_known():
  assert persona_label("Wolfgang Schulz") == "沃尔夫冈·舒尔茨"
  assert persona_label("Marcus Vale") == "马库斯·韦尔"


def test_localize_names_in_text():
  text = "Wolfgang Schulz 与 Isabella Rodriguez 争执。"
  out = normalize_player_names_in_text(text)
  assert "Wolfgang Schulz" not in out
  assert "沃尔夫冈·舒尔茨" in out
  assert "伊莎贝拉·罗德里格斯" in out


def test_localize_evidence_item_adds_label():
  item = localize_evidence_item({
    "evidence_id": "P1",
    "description": "Wolfgang Schulz 的围巾落在现场。",
    "points_to_npc": "Wolfgang Schulz",
  })
  assert item["points_to_npc_label"] == "沃尔夫冈·舒尔茨"
  assert "沃尔夫冈·舒尔茨" in item["description"]
  assert item["points_to_npc"] == "Wolfgang Schulz"


def test_expand_initials_in_notebook_draft():
  text = (
    "海莉·约翰逊的记事本草稿写着‘听见F.L.和R.P.吵架，声音很大’，"
    "随后划掉，但墨迹仍可辨认，暗示其知情且犹豫。")
  roster = ["Hailey Johnson", "Francisco Lopez", "Ryan Park"]
  out = normalize_player_names_in_text(text, roster)
  assert "F.L." not in out
  assert "R.P." not in out
  assert "弗朗西斯科·洛佩兹" in out
  assert "瑞安·朴" in out


def test_has_abbreviated_names():
  assert has_abbreviated_names("听见F.L.和R.P.吵架")
  assert not has_abbreviated_names("听见弗朗西斯科·洛佩兹和瑞安·朴吵架")
