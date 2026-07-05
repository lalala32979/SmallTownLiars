"""
Live-mode day/night policy.

NPCs do not sleep; game time in [00:00, day_start_hour) is skipped instantly.
"""
try:
  from utils import night_skip_enabled, day_start_hour
except ImportError:
  night_skip_enabled = True
  day_start_hour = 8

NIGHT_SKIP_ACTIVITY = "overnight break (time skipped)"


def is_skipped_night_hour(hour_index):
  return night_skip_enabled and hour_index < day_start_hour


def is_skipped_night_time(dt):
  return night_skip_enabled and day_start_hour > 0 and dt.hour < day_start_hour


def skip_night_time(dt):
  """Jump to day_start_hour on the same calendar day if dt is in the night window."""
  if not is_skipped_night_time(dt):
    return dt, False
  return dt.replace(hour=day_start_hour, minute=0, second=0, microsecond=0), True


def sanitize_activity(activity):
  """Replace sleep / bed activities with awake alternatives."""
  if not night_skip_enabled or not activity:
    return activity
  low = str(activity).lower()
  sleep_markers = (
    "sleeping", "asleep", "in bed", "going to bed",
    "go to bed", "bedtime", "nap", "napping",
  )
  if any(marker in low for marker in sleep_markers):
    if "wake" in low or "morning" in low:
      return "completing morning routine"
    if "bed" in low or "sleep" in low:
      return "relaxing at home"
  return activity


def prepend_night_schedule_blocks(hourly, daily):
  """Pre-fill hours 00:00..(day_start-1) on both schedule lists."""
  if not night_skip_enabled or day_start_hour <= 0:
    return
  for _ in range(day_start_hour):
    hourly.append([NIGHT_SKIP_ACTIVITY, 60])
    daily.append([NIGHT_SKIP_ACTIVITY, 60])
