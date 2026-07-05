"""
Reverie attach hook — minimal integration point for STL.
"""
import os

from utils import fs_storage

from game.models import DetectiveState
from game.scenario import generate_and_inject
from game.responses import write_response

_ATTACHED = set()


def _ensure_dirs(sim_code: str):
  base = os.path.normpath(
    os.path.join(os.path.dirname(__file__), fs_storage, sim_code))
  for sub in ("stl_inbox", "stl_outbox"):
    os.makedirs(os.path.join(base, sub), exist_ok=True)
  return base


def attach(rs):
  """Called once per ReverieServer after personas load."""
  key = rs.sim_code
  if key in _ATTACHED:
    return
  _ATTACHED.add(key)

  _ensure_dirs(rs.sim_code)
  rs.scenario = None
  rs.case_id = None
  rs.game_phase = "INIT"
  rs.pending_ticks = 0
  rs.pending_advance_cmd_id = None

  if not hasattr(rs, "detective_state") or rs.detective_state is None:
    rs.detective_state = DetectiveState()
  rs.scenario_ready = False

  boot_path = os.path.join(
    fs_storage, rs.sim_code, "stl_inbox", "boot.json")
  if os.path.isfile(boot_path):
    boot = {"cmd_id": "boot"}
    try:
      import json
      with open(boot_path, encoding="utf-8") as infile:
        boot = json.load(infile)
      generate_and_inject(
        rs,
        scenario_id=boot.get("scenario_id"),
        seed_hint=boot.get("seed_hint", ""),
        cmd_id=boot.get("cmd_id", "boot"),
      )
      os.remove(boot_path)
    except Exception as exc:
      import runtime_status
      runtime_status.log_event("ERROR", f"案件注入失败：{exc}")
      outbox = os.path.join(fs_storage, rs.sim_code, "stl_outbox")
      write_response(
        outbox,
        boot.get("cmd_id", "boot"),
        "boot",
        False,
        error=str(exc),
      )
