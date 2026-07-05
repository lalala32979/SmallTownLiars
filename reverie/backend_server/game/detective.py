"""
Detective state helpers on Reverie side.
"""
from __future__ import annotations

PHASES = ["morning", "afternoon", "night"]


def advance_phase(ds) -> bool:
  """Advance day/phase; return True if entered ACCUSATION."""
  idx = PHASES.index(ds.phase) if ds.phase in PHASES else 0
  if idx + 1 < len(PHASES):
    ds.phase = PHASES[idx + 1]
    return False
  if ds.day >= 3:
    ds.timeout = not ds.game_over
    return True
  ds.day += 1
  ds.phase = PHASES[0]
  return False


def handle_advance_time(rs, cmd: dict) -> dict:
  ds = rs.detective_state
  ticks = int(cmd.get("ticks", 1))
  forced_accusation = False
  for _ in range(max(1, ticks)):
    if advance_phase(ds):
      forced_accusation = True
      rs.game_phase = "ACCUSATION"
      if ds.timeout and not ds.game_over:
        ds.game_over = True
        ds.accused_finalized = True
        rs.game_phase = "END"
      break
  else:
    rs.game_phase = f"DAY_{ds.day}_{ds.phase.upper()}"
  return {
    "day": ds.day,
    "phase": ds.phase,
    "game_phase": rs.game_phase,
    "forced_accusation": forced_accusation,
    "game_over": ds.game_over,
    "timeout": ds.timeout,
  }
