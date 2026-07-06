"""
Fast-path helpers for step-0 bootstrap: resolve action locations without
extra LLM calls and synthesize lightweight action metadata heuristically.
"""
import random


def parse_living_area(living_area):
  """Parse 'world:sector:arena' (or shorter forms) from scratch.living_area."""
  parts = [p.strip() for p in str(living_area or "").split(":") if p.strip()]
  if len(parts) >= 3:
    return parts[0], parts[1], parts[2]
  if len(parts) == 2:
    return parts[0], parts[1], ""
  if len(parts) == 1:
    return parts[0], "", ""
  return "", "", ""


def effective_curr_tile(persona, tile_override=None):
  """Best available map tile for persona (scratch or explicit override)."""
  if tile_override:
    return tuple(tile_override[:2])
  t = getattr(getattr(persona, "scratch", None), "curr_tile", None)
  if t:
    return tuple(t[:2])
  return None


def safe_access_tile(persona, maze, tile_override=None):
  """
  maze.access_tile wrapper — scratch.curr_tile may be unset before first move.
  Falls back to living_area world when no tile is known yet.
  """
  tile = effective_curr_tile(persona, tile_override)
  if tile:
    return maze.access_tile(tile)
  world, sector, arena = parse_living_area(
    getattr(persona.scratch, "living_area", ""))
  if world:
    return {"world": world, "sector": sector, "arena": arena}
  raise ValueError(
    f"{getattr(persona.scratch, 'name', 'persona')} has no curr_tile or living_area")


def filter_accessible_sectors(persona, act_world):
  accessible = persona.s_mem.get_str_accessible_sectors(act_world)
  sectors = []
  for name in accessible.split(", "):
    if not name:
      continue
    if "'s house" in name:
      if persona.scratch.last_name in name:
        sectors.append(name)
    else:
      sectors.append(name)
  return sectors


def filter_accessible_arenas(persona, act_world, sector):
  prefix = f"{act_world}:{sector}"
  raw = persona.s_mem.get_str_accessible_sector_arenas(prefix)
  arenas = []
  for name in raw.split(", "):
    if not name:
      continue
    if "'s room" in name:
      if persona.scratch.last_name in name:
        arenas.append(name)
    else:
      arenas.append(name)
  return arenas


def resolve_action_location(persona, maze, sector, arena, game_object):
  """Validate LLM-picked location against spatial memory; fall back safely."""
  act_world = safe_access_tile(persona, maze)["world"]
  sectors = filter_accessible_sectors(persona, act_world)
  home_sector = persona.scratch.living_area.split(":")[1] if ":" in persona.scratch.living_area else ""

  if sectors and sector not in sectors:
    sector = home_sector if home_sector in sectors else random.choice(sectors)

  arenas = filter_accessible_arenas(persona, act_world, sector)
  if arenas and arena not in arenas:
    arena = random.choice(arenas)

  address = f"{act_world}:{sector}:{arena}"
  objects = [i.strip() for i in
             persona.s_mem.get_str_accessible_arena_game_objects(address).split(",")
             if i.strip()]
  if not objects:
    game_object = "<random>"
  elif game_object not in objects:
    game_object = random.choice(objects)

  return sector, arena, game_object


def default_home_location(persona, maze):
  act_world = safe_access_tile(persona, maze)["world"]
  _, home_sector, home_arena = parse_living_area(persona.scratch.living_area)
  sector = home_sector
  sectors = filter_accessible_sectors(persona, act_world)
  if sector not in sectors and sectors:
    sector = random.choice(sectors)
  elif not sector and sectors:
    sector = random.choice(sectors)
  arenas = filter_accessible_arenas(persona, act_world, sector)
  if home_arena and home_arena in arenas:
    arena = home_arena
  elif arenas:
    arena = random.choice(arenas)
  else:
    arena = "main room"
  _, _, game_object = resolve_action_location(persona, maze, sector, arena, "")
  return sector, arena, game_object


_EMOJI_MAP = (
  (("coffee", "breakfast", "eating", "lunch", "dinner", "cook", "cafe"), "🍽️"),
  (("work", "research", "study", "read", "write", "computer", "office"), "💻"),
  (("exercise", "run", "walk", "gym", "jog"), "🏃"),
  (("shop", "store", "buy", "market"), "🛒"),
  (("clean", "laundry", "dishes"), "🧹"),
  (("relax", "tv", "watch", "rest"), "📺"),
  (("morning", "wake", "routine", "shower"), "🌅"),
  (("garden", "park", "outside"), "🌳"),
  (("talk", "chat", "meet", "friend"), "💬"),
)


def heuristic_pronunciatio(act_desp):
  low = str(act_desp).lower()
  for keywords, emoji in _EMOJI_MAP:
    if any(k in low for k in keywords):
      return emoji
  return "🙂"


def heuristic_event_triple(act_desp, persona):
  low = str(act_desp).lower()
  verb = "is"
  obj = act_desp
  for v in ("working on", "reading", "eating", "drinking", "watching",
            "talking", "walking", "opening", "cleaning", "completing"):
    if v in low:
      verb = v
      obj = act_desp.split(v, 1)[-1].strip() or act_desp
      break
  return (persona.name, verb, obj[:40])


def heuristic_act_obj_desc(act_game_object, act_desp, persona):
  return f"{act_desp} ({act_game_object})"


def heuristic_act_obj_event_triple(act_game_object, act_obj_desc, persona):
  return (act_game_object, "is", "in use")
