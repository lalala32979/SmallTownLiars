"""
Random scenario roll, skeleton build, and rule validation for dynamic cases.
"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from game.models import (
  ROLE_ACCOMPLICE,
  ROLE_MURDERER,
  ROLE_VICTIM,
  ROLE_WITNESS,
  CaseScenario,
  NPCSecret,
  PhysicalEvidence,
  TimelineEvent,
)

_POOLS_PATH = Path(__file__).parent / "scenario_pools.json"
_RELEASE_GATES = ["day1_morning", "day1_afternoon", "day2_morning"]


@dataclass
class RollResult:
  seed: str
  location: str
  location_label: str
  search_button_short: str
  motive_key: str
  motive_text: str
  method_key: str
  method_text: str
  weapon: str
  death_style: str
  murder_time: str
  victim: str
  murderer: str
  accomplice: Optional[str]
  witnesses: List[str] = field(default_factory=list)
  core_npcs: List[str] = field(default_factory=list)


def load_pools() -> dict:
  with open(_POOLS_PATH, encoding="utf-8") as infile:
    return json.load(infile)


def _rng(seed: str) -> random.Random:
  return random.Random(seed)


def _location_ids(pools: dict) -> Set[str]:
  return {loc["id"] for loc in pools.get("locations", [])}


def _loc_entry(pools: dict, loc_id: str) -> dict:
  for loc in pools.get("locations", []):
    if loc["id"] == loc_id:
      return loc
  return {"id": loc_id, "label": loc_id, "search_button_short": "搜现场"}


def roll_axes(pools: dict, personas: List[str], seed: str) -> RollResult:
  if len(personas) < 3:
    raise ValueError("need at least 3 personas to roll a case")

  rng = _rng(seed)
  locations = pools.get("locations", [])
  motives = pools.get("motives", [])
  methods = pools.get("methods", [])
  times = pools.get("murder_times", ["Day-1, 22:15"])

  loc = rng.choice(locations)
  motive = rng.choice(motives)
  methods_pool = methods
  if motive.get("key") == "accident":
    accident_methods = [
      m for m in methods if m.get("key") in ("fall", "blunt")]
    if accident_methods:
      methods_pool = accident_methods
  method = rng.choice(methods_pool)
  weapon = rng.choice(method.get("weapons") or ["unknown weapon"])
  death = rng.choice(method.get("death_descriptions") or ["died"])

  victim = rng.choice(personas)
  candidates = [p for p in personas if p != victim]
  murderer = rng.choice(candidates)
  remaining = [p for p in candidates if p != murderer]

  accomplice = None
  if remaining and rng.random() < 0.3:
    accomplice = rng.choice(remaining)
    remaining = [p for p in remaining if p != accomplice]

  preferred = list(loc.get("preferred_witnesses") or [])
  witnesses: List[str] = []
  for name in preferred:
    if name in remaining and name not in witnesses:
      witnesses.append(name)
  witness_count = rng.randint(3, min(5, len(remaining)))
  pool = [p for p in remaining if p not in witnesses]
  rng.shuffle(pool)
  while len(witnesses) < witness_count and pool:
    witnesses.append(pool.pop())

  core = [murderer]
  if accomplice:
    core.append(accomplice)
  for w in witnesses:
    if w not in core:
      core.append(w)
  core = core[:8]

  return RollResult(
    seed=seed,
    location=loc["id"],
    location_label=loc.get("label", loc["id"]),
    search_button_short=loc.get("search_button_short", "搜现场"),
    motive_key=motive["key"],
    motive_text=motive["text"],
    method_key=method["key"],
    method_text=method["text"],
    weapon=weapon,
    death_style=death,
    murder_time=rng.choice(times),
    victim=victim,
    murderer=murderer,
    accomplice=accomplice,
    witnesses=witnesses,
    core_npcs=core,
  )


def _victim_secret(roll: RollResult) -> NPCSecret:
  return NPCSecret(
    npc_name=roll.victim,
    role=ROLE_VICTIM,
    real_location_at_murder=roll.location,
    knows_facts=[
      f"Public: {roll.victim} died at {roll.location} around {roll.murder_time}.",
    ],
    injected_thoughts=[],
    nervousness_baseline=0.0,
  )


def _murderer_secret(roll: RollResult) -> NPCSecret:
  alibi_npc = roll.accomplice or roll.witnesses[0] if roll.witnesses else roll.murderer
  return NPCSecret(
    npc_name=roll.murderer,
    role=ROLE_MURDERER,
    real_location_at_murder=roll.location,
    claimed_location=f"{alibi_npc}'s apartment" if alibi_npc != roll.murderer else "home",
    knows_facts=[
      f"I killed {roll.victim} using {roll.weapon} ({roll.method_text}) at {roll.location}.",
      f"Motive: {roll.motive_text}.",
    ],
    will_lie_about=["whereabouts_night", "relationship_with_victim"],
    lie_reason="Avoid prison",
    nervousness_baseline=0.75,
    injected_thoughts=[
      f"I am responsible for {roll.victim}'s death at {roll.location}. "
      f"I must hide my whereabouts and deny any connection.",
    ],
  )


def _accomplice_secret(roll: RollResult) -> NPCSecret:
  return NPCSecret(
    npc_name=roll.accomplice,
    role=ROLE_ACCOMPLICE,
    real_location_at_murder=roll.location,
    claimed_location=f"{roll.accomplice}'s apartment",
    knows_facts=[
      f"{roll.murderer} asked me to cover their alibi after {roll.victim} died.",
    ],
    will_lie_about=["whereabouts_night", "alibi"],
    lie_reason=f"Protect {roll.murderer}",
    covers_for=roll.murderer,
    nervousness_baseline=0.55,
    injected_thoughts=[
      f"I will lie and say {roll.murderer} was with me on the night {roll.victim} died.",
    ],
  )


def _witness_secret(roll: RollResult, name: str) -> NPCSecret:
  at_scene = name in (roll.witnesses[:2])
  real_loc = roll.location if at_scene else f"{name}'s apartment"
  return NPCSecret(
    npc_name=name,
    role=ROLE_WITNESS,
    real_location_at_murder=real_loc,
    claimed_location=real_loc,
    knows_facts=[
      f"I saw or heard something about {roll.victim}'s death near {roll.location}.",
      f"{roll.murderer} was acting strangely that night.",
    ],
    witnessed_events=[f"{roll.victim} death"] if at_scene else [],
    will_lie_about=[] if at_scene else ["whereabouts_night"],
    lie_reason="",
    nervousness_baseline=0.35,
    injected_thoughts=[
      f"I remember events around {roll.victim}'s death at {roll.location}. "
      f"Use full names when speaking.",
    ],
  )


def _physical_evidence(roll: RollResult) -> List[PhysicalEvidence]:
  from game.persona_locale import persona_label

  murderer_zh = persona_label(roll.murderer)
  victim_zh = persona_label(roll.victim)
  items = [
    PhysicalEvidence(
      evidence_id="P1",
      location=roll.location,
      description=f"现场遗留的{roll.weapon}痕迹，与{roll.method_text}手法吻合",
      points_to_npc=roll.murderer,
      is_key=True,
      release_gate=_RELEASE_GATES[0],
    ),
    PhysicalEvidence(
      evidence_id="P2",
      location=roll.location,
      description=f"当晚账单或目击记录：{victim_zh} 在 {roll.murder_time} 出现在此地",
      points_to_npc=None,
      is_key=False,
      release_gate=_RELEASE_GATES[0],
    ),
    PhysicalEvidence(
      evidence_id="P3",
      location=roll.location,
      description=f"关键物证指向 {murderer_zh} 曾在案发时段出入",
      points_to_npc=roll.murderer,
      is_key=True,
      release_gate=_RELEASE_GATES[1],
    ),
  ]
  if roll.witnesses:
    witness = roll.witnesses[0]
    witness_zh = persona_label(witness)
    items.append(PhysicalEvidence(
      evidence_id="P4",
      location=roll.location,
      description=f"{witness_zh} 的证词草稿：曾见 {murderer_zh} 与 {victim_zh} 争执",
      points_to_npc=roll.murderer,
      is_key=False,
      release_gate=_RELEASE_GATES[2],
    ))
  return items


def default_briefing_story(roll: RollResult) -> str:
  pools = load_pools()
  rng = _rng(f"{roll.seed}:briefing")
  loc = _loc_entry(pools, roll.location)
  hook = ""
  loc_hooks = loc.get("scene_hooks") or []
  if loc_hooks:
    hook = rng.choice(loc_hooks)

  discoveries = pools.get("briefing_discoveries") or [
    "有人最先发现异样，现场很快围满人"]
  gossip_frames = pools.get("briefing_gossip_frames") or [
    "消息在镇上迅速传开，说法各异"]
  closings = pools.get("briefing_closings") or [
    "你抵达小镇时，所有人都在打量你"]

  discovery = rng.choice(discoveries)
  gossip = rng.choice(gossip_frames)
  closing = rng.choice(closings)

  witness_lines: List[str] = []
  for w in (roll.witnesses or [])[:3]:
    witness_lines.append(
      f"{w} 事后说法含混，只肯承认自己「当时不在附近」。")
  witness_block = " ".join(witness_lines) if witness_lines else ""

  time_part = roll.murder_time.replace("Day-", "第").replace(",", " 日")
  scene_open = (
    f"{time_part}，{roll.location_label}"
    f"{('——' + hook) if hook else ''}。"
    f"{roll.victim} {roll.death_style}。"
    f"{discovery}。"
  )
  motive_hint = ""
  if roll.motive_key == "accident":
    motive_hint = "有人低声说像是争执中失手，但没人敢把话说死。"
  elif roll.motive_key == "jealousy":
    motive_hint = "关于情感纠葛的猜测在暗地里流传。"
  elif roll.motive_key == "blackmail":
    motive_hint = "债主与把柄之类的耳语若隐若现。"
  elif roll.motive_key == "revenge":
    motive_hint = "旧怨被翻出来，却没人敢指名道姓。"
  elif roll.motive_key == "cover_up":
    motive_hint = "有人暗示死者可能知道了不该知道的事。"

  return (
    f"{scene_open}\n\n"
    f"{gossip}"
    f"{(' ' + motive_hint) if motive_hint else ''}"
    f"{(' ' + witness_block) if witness_block else ''}\n\n"
    f"{closing}。"
  )


_SKELETON_BRIEFING_MARKERS = (
  "你作为外来侦探踏入小镇时",
  "灯火在雨后的街道上摇曳",
  "他们愿意开口，却未必说实话",
  "喧闹声像被掐断",
  "酒吧与咖啡馆里只剩下压低的耳语",
)


def is_skeleton_briefing(text: str) -> bool:
  """True when briefing still matches the old one-size-fits-all template."""
  t = (text or "").strip()
  if not t:
    return True
  hits = sum(1 for m in _SKELETON_BRIEFING_MARKERS if m in t)
  return hits >= 2


def default_endings(roll: RollResult) -> dict:
  victim = roll.victim
  loc = roll.location_label
  return {
    "victory_perfect": (
      f"你指认了真凶，动机与手法完全吻合。"
      f"围绕 {victim} 在 {loc} 的命案终于水落石出，"
      f"小镇在屈辱与释然之间暂时安静下来。"
    ),
    "victory_partial": (
      f"你抓住了真凶，但动机或手法的推理仍有偏差。"
      f"尽管如此，关键证据足以让凶手无法脱罪——"
      f"而你已把 {victim} 之死背后的谎言撕开了一半。"
    ),
    "defeat_wrong_person": (
      f"你指认的人喊冤，证据链难以自洽。真凶趁乱隐入人群，"
      f"{victim} 一案沦为悬案。也许下一次，该更仔细地听每个人说话。"
    ),
    "defeat_timeout": (
      f"三天期限已到，{victim} 之死仍未查明。"
      f"小镇继续运转，仿佛什么都没发生。"
    ),
  }


def build_skeleton(roll: RollResult, sim_code: str, pools: dict) -> CaseScenario:
  tiles = pools.get("location_tiles", {})
  tile = tuple(tiles.get(roll.location, [58, 39])[:2])

  secrets: Dict[str, NPCSecret] = {
    roll.victim: _victim_secret(roll),
    roll.murderer: _murderer_secret(roll),
  }
  if roll.accomplice:
    secrets[roll.accomplice] = _accomplice_secret(roll)
  for w in roll.witnesses:
    if w not in secrets:
      secrets[w] = _witness_secret(roll, w)

  accomplices = [roll.accomplice] if roll.accomplice else []
  physical = _physical_evidence(roll)
  title = f"{roll.location_label}谜案"
  one_liner = (
    f"{roll.victim} 在 {roll.location_label} {roll.death_style}。"
    f"动机或与{roll.motive_text}有关。"
  )

  return CaseScenario(
    case_id=CaseScenario.new_id(title),
    sim_code=sim_code,
    title=title,
    seed_hint=roll.seed,
    victim=roll.victim,
    victim_backstory=f"{roll.victim} 是镇上居民，案发前与他人存在矛盾。",
    murderer=roll.murderer,
    murderer_motive=roll.motive_text,
    accomplices=accomplices,
    witnesses=list(roll.witnesses),
    murder_time=roll.murder_time,
    murder_location=roll.location,
    murder_method=f"{roll.method_text}: {roll.weapon}",
    npc_secrets=secrets,
    timeline=[
      TimelineEvent(
        time_label=roll.murder_time,
        description=f"{roll.victim} {roll.death_style} at {roll.location}",
        involved_npcs=[roll.victim, roll.murderer],
        is_public=True,
      ),
    ],
    max_days=3,
    one_liner=one_liner,
    briefing_story=default_briefing_story(roll),
    motive_key=roll.motive_key,
    motive_text=roll.motive_text,
    method_key=roll.method_key,
    method_text=roll.method_text,
    detective_start_tile=tile,
    physical_evidence=physical,
    motive_options=list(pools.get("motive_options", [])),
    method_options=list(pools.get("method_options", [])),
    core_npcs=list(roll.core_npcs),
    endings=default_endings(roll),
    created_at=datetime.now().isoformat(timespec="seconds"),
  )


def briefing_char_count(text: str) -> int:
  return len((text or "").replace("\n", "").strip())


def narrative_quality_issues(case: CaseScenario, personas: List[str]) -> List[str]:
  """Fast local checks before LLM review (length, spoiler, generic title)."""
  from game.persona_locale import has_abbreviated_names
  issues: List[str] = []
  blen = briefing_char_count(case.briefing_story)
  if blen < 180:
    issues.append(f"briefing_story too short ({blen} < 180)")
  elif blen > 420:
    issues.append(f"briefing_story too long ({blen} > 420)")

  murderer = (case.murderer or "").strip()
  if murderer:
    for field_name, text in (
        ("briefing_story", case.briefing_story),
        ("one_liner", case.one_liner),
    ):
      if text and murderer.lower() in text.lower():
        issues.append(f"murderer English name in {field_name}")

  title = (case.title or "").strip()
  if title.endswith("谜案") and len(title) <= 14:
    issues.append(f"generic title pattern: {title}")

  for ev in case.physical_evidence or []:
    desc = ev.description or ""
    if has_abbreviated_names(desc):
      issues.append(f"abbreviated names in evidence {ev.evidence_id}")
    for en in personas:
      if en in desc:
        issues.append(f"English full name in evidence {ev.evidence_id}")

  return issues


def validate_rules(
    case: CaseScenario,
    personas: List[str],
    pools: Optional[dict] = None,
) -> List[str]:
  pools = pools or load_pools()
  issues: List[str] = []
  loc_ids = _location_ids(pools)
  motive_keys = {m["key"] for m in pools.get("motives", [])}
  method_keys = {m["key"] for m in pools.get("methods", [])}
  persona_set = set(personas)

  if case.murderer not in persona_set:
    issues.append(f"murderer {case.murderer} not in roster")
  if case.victim not in persona_set:
    issues.append(f"victim {case.victim} not in roster")
  if case.murderer == case.victim:
    issues.append("murderer equals victim")
  if case.murder_location not in loc_ids:
    issues.append(f"location {case.murder_location} not in pools")
  if case.motive_key not in motive_keys:
    issues.append(f"motive_key {case.motive_key} invalid")
  if case.method_key not in method_keys:
    issues.append(f"method_key {case.method_key} invalid")
  if not case.murderer or not case.motive_key or not case.method_key:
    issues.append("accuse fields incomplete")

  pe = case.physical_evidence or []
  if len(pe) < 3:
    issues.append("need at least 3 physical_evidence")
  key_count = sum(
    1 for e in pe if e.is_key and e.points_to_npc == case.murderer)
  if key_count < 2:
    issues.append("need at least 2 key evidence pointing to murderer")

  for ev in pe:
    if ev.location not in loc_ids:
      issues.append(f"evidence location {ev.location} not in pools")
    if ev.points_to_npc and ev.points_to_npc not in persona_set:
      issues.append(f"evidence points_to unknown npc {ev.points_to_npc}")

  for name in case.core_npcs or []:
    if name == case.victim:
      sec = case.npc_secrets.get(name)
      if not sec or sec.role != ROLE_VICTIM:
        issues.append(f"victim {name} missing VICTIM role")
      continue
    sec = case.npc_secrets.get(name)
    if not sec:
      issues.append(f"core npc {name} missing secret")
    elif not sec.injected_thoughts:
      issues.append(f"core npc {name} missing injected_thoughts")

  return issues


def merge_narrative(case: CaseScenario, narrative: dict, roll: RollResult) -> None:
  """Apply LLM narrative fields onto skeleton case in-place."""
  if narrative.get("title"):
    case.title = narrative["title"]
  if narrative.get("one_liner"):
    case.one_liner = narrative["one_liner"]
  if narrative.get("briefing_story"):
    case.briefing_story = narrative["briefing_story"].strip()
  if narrative.get("victim_backstory"):
    case.victim_backstory = narrative["victim_backstory"]
  if narrative.get("murderer_motive"):
    case.murderer_motive = narrative["murderer_motive"]

  for item in narrative.get("physical_evidence") or []:
    eid = item.get("evidence_id")
    if not eid:
      continue
    for ev in case.physical_evidence:
      if ev.evidence_id == eid and item.get("description"):
        ev.description = item["description"]

  for name, patch in (narrative.get("npc_secrets") or {}).items():
    if name not in case.npc_secrets:
      continue
    sec = case.npc_secrets[name]
    if patch.get("knows_facts"):
      sec.knows_facts = list(patch["knows_facts"])
    if patch.get("injected_thoughts"):
      sec.injected_thoughts = list(patch["injected_thoughts"])
    if patch.get("will_lie_about") is not None:
      sec.will_lie_about = list(patch["will_lie_about"])
    if patch.get("lie_reason") is not None:
      sec.lie_reason = patch["lie_reason"]

  from game.persona_locale import normalize_case_evidence
  roster = list(roll.core_npcs or []) + [roll.victim, roll.murderer]
  roster.extend(roll.witnesses or [])
  normalize_case_evidence(case, roster)


def apply_validation_patches(case: CaseScenario, patches: dict) -> None:
  merge_narrative(case, patches, RollResult(
    seed="", location=case.murder_location, location_label="",
    search_button_short="", motive_key=case.motive_key,
    motive_text=case.motive_text, method_key=case.method_key,
    method_text=case.method_text, weapon="", death_style="",
    murder_time=case.murder_time, victim=case.victim,
    murderer=case.murderer, accomplice=None,
  ))


def roll_to_dict(roll: RollResult) -> Dict[str, Any]:
  return {
    "seed": roll.seed,
    "location": roll.location,
    "motive_key": roll.motive_key,
    "motive_text": roll.motive_text,
    "method_key": roll.method_key,
    "method_text": roll.method_text,
    "weapon": roll.weapon,
    "death_style": roll.death_style,
    "murder_time": roll.murder_time,
    "victim": roll.victim,
    "murderer": roll.murderer,
    "accomplice": roll.accomplice,
    "witnesses": roll.witnesses,
    "core_npcs": roll.core_npcs,
  }
