"""
Simplified behavior for non-core NPCs (background characters).
"""


def simplified_move(persona, curr_tile, curr_time):
  """Case-aware idle behavior when cognitive_tier is simplified."""
  brief = getattr(persona.scratch, "case_public_brief", "") or ""
  if not brief:
    return (
      curr_tile,
      "🙂",
      "日常活动 @ the_ville",
      None,
    )

  victim = getattr(persona.scratch, "case_victim_name", "") or "死者"
  loc = getattr(persona.scratch, "case_murder_location", "") or "the_ville"
  hour = curr_time.hour if curr_time else 8
  options = [
    (f"和路人低声议论{victim}之死", "💬", f"谈论命案 @{loc}"),
    (f"在镇上闲逛，听关于命案的传闻", "🚶", f"听八卦 @{loc}"),
    (f"假装专注自己的事，避开过多议论", "😐", f"日常活动 @{loc}"),
  ]
  desc, emoji, address = options[hour % len(options)]
  return (curr_tile, emoji, f"{desc} @{loc}", None)
