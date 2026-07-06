"""
Per-NPC trace snapshots for the map detail panel (decision, timing, LLM log).
"""
import datetime


def _fmt_hm(dt):
  if not dt:
    return ""
  try:
    return dt.strftime("%H:%M")
  except (AttributeError, ValueError):
    return str(dt)


def _act_end_time(scratch):
  if not scratch.act_start_time or not scratch.act_duration:
    return None
  if scratch.chatting_with and scratch.chatting_end_time:
    return scratch.chatting_end_time
  x = scratch.act_start_time
  if x.second != 0:
    x = x.replace(second=0) + datetime.timedelta(minutes=1)
  return x + datetime.timedelta(minutes=int(scratch.act_duration or 0))


def act_remaining_minutes(scratch, curr_time):
  end = _act_end_time(scratch)
  if not end or not curr_time:
    return None
  try:
    delta = end - curr_time
    return max(0, int(delta.total_seconds() // 60))
  except TypeError:
    return None


def next_schedule_info(scratch):
  """Current hourly schedule slot and the following one."""
  if not scratch.f_daily_schedule:
    return {"current": "", "next": "", "next_in_min": None}

  try:
    idx = scratch.get_f_daily_schedule_index(advance=0)
  except Exception:
    idx = 0

  current = ""
  nxt = ""
  if 0 <= idx < len(scratch.f_daily_schedule):
    current = scratch.f_daily_schedule[idx][0]
  next_idx = idx + 1
  if next_idx < len(scratch.f_daily_schedule):
    nxt = scratch.f_daily_schedule[next_idx][0]

  next_in_min = None
  remaining = act_remaining_minutes(scratch, scratch.curr_time)
  if remaining is not None and nxt:
    next_in_min = remaining

  hourly_current = ""
  hourly_next = ""
  try:
    hidx = scratch.get_f_daily_schedule_hourly_org_index(advance=0)
    sched = scratch.f_daily_schedule_hourly_org or []
    if 0 <= hidx < len(sched):
      hourly_current = sched[hidx][0]
    if hidx + 1 < len(sched):
      hourly_next = sched[hidx + 1][0]
  except Exception:
    pass

  return {
    "current_block": current,
    "next_block": nxt or hourly_next,
    "hourly_current": hourly_current,
    "hourly_next": hourly_next,
    "next_in_min": next_in_min,
  }


def _translate_location(text):
  try:
    from game.location_locale import translate_address
    return translate_address(text)
  except ImportError:
    return text or ""


def build_snapshot(persona, move_payload, curr_time):
  """Build a JSON-serializable trace snapshot after one cognitive tick."""
  scratch = persona.scratch
  desc = (move_payload or {}).get("description") or ""
  act_part = desc.split("@")[0].strip() if desc else ""
  loc_part = desc.split("@")[1].strip() if "@" in desc else ""
  if not loc_part and scratch.act_address:
    loc_part = _translate_location(scratch.act_address)
  elif loc_part:
    loc_part = _translate_location(loc_part)

  end = _act_end_time(scratch)
  sched = next_schedule_info(scratch)

  return {
    "updated_at": curr_time.strftime("%H:%M:%S") if curr_time else "",
    "decision": {
      "current_action": act_part or scratch.act_description or "",
      "location": loc_part or _translate_location(scratch.act_address or ""),
      "pronunciatio": (move_payload or {}).get("pronunciatio")
        or scratch.act_pronunciatio or "",
      "tick_mode": (move_payload or {}).get("tick_mode") or "default",
      "seq": (move_payload or {}).get("seq"),
      "path_tiles_remaining": len(scratch.planned_path or []),
      "chatting_with": scratch.chatting_with or "",
      "description": desc,
    },
    "timing": {
      "game_time_hm": curr_time.strftime("%H:%M") if curr_time else "",
      "act_start_hm": _fmt_hm(scratch.act_start_time),
      "act_duration_min": scratch.act_duration,
      "act_remaining_min": act_remaining_minutes(scratch, curr_time),
      "act_end_hm": _fmt_hm(end),
      "execute_duration_sec": (move_payload or {}).get("execute_duration"),
    },
    "next": {
      "schedule_current": sched.get("hourly_current") or sched.get("current_block") or "",
      "schedule_next": sched.get("next_block") or sched.get("hourly_next") or "",
      "estimated_in_min": sched.get("next_in_min"),
    },
  }
