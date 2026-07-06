"""剧本加载、生成与秘密注入。"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from utils import fs_storage, fs_storage_path, stl_cases_dir, stl_default_scenario_id

from game.name_context import (
  attach_case_context,
  build_public_gossip_thought,
  fallback_daily_plan,
)
from game.models import (
  ROLE_ACCOMPLICE,
  ROLE_MURDERER,
  ROLE_UNRELATED,
  ROLE_VICTIM,
  ROLE_WITNESS,
  CaseScenario,
  Evidence,
  NPCSecret,
  PhysicalEvidence,
  TimelineEvent,
  PERSONA_NAMES,
)
from game.responses import write_response
from game import scenario_roll as sr

logger = logging.getLogger("stl.scenario")

_PROMPT_DIR = Path(__file__).parent / "prompts"
_SCENARIOS_DIR = Path(__file__).parent / "scenarios"
_FALLBACK_SCENARIO = "night_at_the_bar"
_RANDOM_IDS = frozenset({"random", "dynamic"})


def _cases_root():
  return fs_storage_path(stl_cases_dir)


def _set_active_case(case_id: str):
  root = _cases_root()
  os.makedirs(root, exist_ok=True)
  with open(os.path.join(root, "_active.txt"), "w", encoding="utf-8") as f:
    f.write(case_id)


def _sim_case_path(sim_code: str) -> str:
  return fs_storage_path(sim_code, "stl_case.json")


def _save_sim_case_mirror(case: CaseScenario, sim_code: str) -> None:
  path = _sim_case_path(sim_code)
  os.makedirs(os.path.dirname(path), exist_ok=True)
  case.save(path)


def get_active_case_id() -> Optional[str]:
  path = os.path.join(_cases_root(), "_active.txt")
  if not os.path.isfile(path):
    return None
  with open(path, encoding="utf-8") as f:
    return f.read().strip() or None


class ScenarioGenerator:
  def __init__(self, seed_hint: str = "", model: Optional[str] = None):
    self.seed_hint = seed_hint
    self.model = model

  @classmethod
  def load_or_generate(
    cls,
    scenario_id: str,
    sim_code: str,
    available_personas: Optional[List[str]] = None,
    seed_hint: str = "",
  ) -> CaseScenario:
    personas = available_personas or PERSONA_NAMES
    if scenario_id in _RANDOM_IDS:
      logger.info("generating random scenario seed=%s", seed_hint)
      return cls.generate_from_roll(sim_code, personas, seed_hint=seed_hint)

    preset = _SCENARIOS_DIR / f"{scenario_id}.json"
    if preset.is_file():
      logger.info("loading preset scenario %s", scenario_id)
      case = cls._load_preset(preset, sim_code)
    else:
      gen = cls(seed_hint=seed_hint)
      case = gen.generate(sim_code, personas)
    return case

  @classmethod
  def generate_from_roll(
    cls,
    sim_code: str,
    personas: List[str],
    seed_hint: str = "",
  ) -> CaseScenario:
    pools = sr.load_pools()
    base_seed = seed_hint or sim_code
    gen = cls(seed_hint=base_seed)

    try:
      from utils import fast_detective_boot
    except ImportError:
      fast_detective_boot = False

    for attempt in range(3):
      roll_seed = f"{base_seed}:{attempt}"
      roll = sr.roll_axes(pools, personas, roll_seed)
      case = sr.build_skeleton(roll, sim_code, pools)
      narrative = gen._llm_fill_narrative(roll, case, personas)
      if narrative:
        sr.merge_narrative(case, narrative, roll)

      issues = sr.validate_rules(case, personas, pools)
      if issues:
        logger.warning("roll validate rules attempt %s: %s", attempt, issues)
        continue

      if fast_detective_boot:
        case.seed_hint = roll_seed
        logger.info(
          "fast boot: accepted roll %s (narrative_llm=%s)",
          roll_seed, bool(narrative))
        return case

      if narrative:
        nq = sr.narrative_quality_issues(case, personas)
        if nq:
          logger.warning("narrative quality attempt %s: %s", attempt, nq)
          continue

      review = gen._llm_validate(roll, case, personas)
      if review.get("fixed_fields"):
        sr.apply_validation_patches(case, review["fixed_fields"])
        issues = sr.validate_rules(case, personas, pools)
        if issues:
          logger.warning("post-patch rules failed: %s", issues)
          continue

      if review.get("ok", False):
        case.seed_hint = roll_seed
        logger.info("generated case from roll %s", roll_seed)
        return case
      logger.warning("LLM review rejected attempt %s: %s",
                     attempt, review.get("issues"))

    logger.warning("roll generation failed; falling back to %s", _FALLBACK_SCENARIO)
    fallback = cls._load_preset(
      _SCENARIOS_DIR / f"{_FALLBACK_SCENARIO}.json", sim_code)
    fallback.one_liner = (
      f"【系统回退预设案】{fallback.one_liner}")
    fallback.seed_hint = f"fallback:{base_seed}"
    return fallback

  def _llm_fill_narrative(self, roll: sr.RollResult, case: CaseScenario,
                          personas: List[str]) -> dict:
    from persona.prompt_template import gpt_structure as gs
    from utils import llm_configured

    if not llm_configured():
      return {}

    prompt_path = _PROMPT_DIR / "scenario_roll_generate.txt"
    system = ""
    if prompt_path.is_file():
      system = prompt_path.read_text(encoding="utf-8")

    pe_summary = [
      {"evidence_id": e.evidence_id, "description": e.description}
      for e in case.physical_evidence
    ]
    core_secrets = {
      name: {
        "role": case.npc_secrets[name].role,
        "knows_facts": case.npc_secrets[name].knows_facts,
        "injected_thoughts": case.npc_secrets[name].injected_thoughts,
      }
      for name in (case.core_npcs or [])
      if name in case.npc_secrets
    }
    roll_ctx = {
      **sr.roll_to_dict(roll),
      "location_label": roll.location_label,
      "motive_text": roll.motive_text,
      "method_text": roll.method_text,
    }
    user = (
      f"{system}\n\n"
      f"Roll: {json.dumps(roll_ctx, ensure_ascii=False)}\n"
      f"Roster (English keys for npc_secrets): {', '.join(personas)}\n"
      f"Skeleton title: {case.title}\n"
      f"PRIVATE murderer (player-facing text must NOT name them): "
      f"{roll.murderer}\n"
      f"physical_evidence: {json.dumps(pe_summary, ensure_ascii=False)}\n"
      f"core npc_secrets: {json.dumps(core_secrets, ensure_ascii=False)}\n"
    )
    return gs.chat_json(
      user, caller="scenario.roll_generate", max_tokens=2048)

  def _llm_validate(self, roll: sr.RollResult, case: CaseScenario,
                    personas: List[str]) -> dict:
    from persona.prompt_template import gpt_structure as gs
    from utils import llm_configured

    if not llm_configured():
      return {"ok": True, "issues": [], "fixed_fields": {}}

    prompt_path = _PROMPT_DIR / "scenario_roll_validate.txt"
    system = ""
    if prompt_path.is_file():
      system = prompt_path.read_text(encoding="utf-8")

    public_case = {
      "title": case.title,
      "one_liner": case.one_liner,
      "victim": case.victim,
      "victim_backstory": case.victim_backstory,
      "murder_time": case.murder_time,
      "murder_location": case.murder_location,
      "motive_key": case.motive_key,
      "method_key": case.method_key,
      "physical_evidence": [e.to_dict() for e in case.physical_evidence],
      "npc_secrets": {
        k: {
          "role": v.role,
          "knows_facts": v.knows_facts,
          "injected_thoughts": v.injected_thoughts,
        }
        for k, v in case.npc_secrets.items()
      },
    }
    roll_ctx = {
      **sr.roll_to_dict(roll),
      "location_label": roll.location_label,
      "motive_text": roll.motive_text,
      "method_text": roll.method_text,
    }
    user = (
      f"{system}\n\n"
      f"Roll: {json.dumps(roll_ctx, ensure_ascii=False)}\n"
      f"Roster: {', '.join(personas)}\n"
      f"PRIVATE murderer (spoiler check only): {case.murderer}\n"
      f"Case: {json.dumps(public_case, ensure_ascii=False)}\n"
    )
    result = gs.chat_json(
      user, caller="scenario.roll_validate", max_tokens=1024)
    if not result:
      return {"ok": True, "issues": [], "fixed_fields": {}}
    return result

  @classmethod
  def _load_preset(cls, path: Path, sim_code: str) -> CaseScenario:
    with open(path, encoding="utf-8") as infile:
      raw = json.load(infile)
    raw["sim_code"] = sim_code
    if not raw.get("case_id"):
      raw["case_id"] = CaseScenario.new_id(raw.get("title", ""))
    if not raw.get("created_at"):
      raw["created_at"] = datetime.now().isoformat(timespec="seconds")

    secrets_raw = raw.pop("npc_secrets", {})
    if secrets_raw and isinstance(next(iter(secrets_raw.values()), None), str):
      secrets_raw = cls._expand_shorthand_secrets(secrets_raw)

    npc_secrets = {k: NPCSecret(**v) for k, v in secrets_raw.items()}
    evidence = [Evidence(**e) for e in raw.pop("evidence", [])]
    timeline = [TimelineEvent(**t) for t in raw.pop("timeline", [])]
    physical = [
      PhysicalEvidence(**p) for p in raw.pop("physical_evidence", [])
    ]

    dst = raw.pop("detective_start_tile", [58, 39])
    if isinstance(dst, dict):
      dst = (dst.get("x", 58), dst.get("y", 39))
    elif isinstance(dst, list):
      dst = tuple(dst[:2])

    motive_opts = raw.pop("motive_options", [])
    for opt in motive_opts:
      if "text" not in opt and "label" in opt:
        opt["text"] = opt["label"]
    method_opts = raw.pop("method_options", [])
    for opt in method_opts:
      if "text" not in opt and "label" in opt:
        opt["text"] = opt["label"]

    case = CaseScenario(
      npc_secrets=npc_secrets,
      evidence=evidence,
      timeline=timeline,
      physical_evidence=physical,
      detective_start_tile=tuple(dst),
      motive_options=motive_opts,
      method_options=method_opts,
      **{k: v for k, v in raw.items()
         if k in CaseScenario.__dataclass_fields__},
    )
    if not case.motive_text and case.murderer_motive:
      case.motive_text = case.murderer_motive
    if not case.method_text and case.murder_method:
      case.method_text = case.murder_method
    if not case.physical_evidence and case.evidence:
      case.physical_evidence = case.visible_evidence
    return case

  @staticmethod
  def _expand_shorthand_secrets(secrets_raw):
    expanded = {}
    for name, val in secrets_raw.items():
      if isinstance(val, dict):
        expanded[name] = val
      else:
        expanded[name] = {
          "npc_name": name,
          "role": ROLE_UNRELATED,
          "injected_thoughts": [str(val)],
        }
    return expanded

  def generate(self, sim_code: str,
               available_personas: Optional[List[str]] = None) -> CaseScenario:
    from persona.prompt_template import gpt_structure as gs

    personas = available_personas or PERSONA_NAMES
    prompt_path = _PROMPT_DIR / "scenario_generate.txt"
    system = ""
    if prompt_path.is_file():
      system = prompt_path.read_text(encoding="utf-8")

    user = (
      "Generate a murder mystery JSON for Smallville.\n"
      f"Personas: {', '.join(personas)}\n"
      f"Hint: {self.seed_hint or 'free form'}\n"
    )
    data = gs.chat_json(
      system + "\n" + user,
      caller="scenario.generate",
    )
    case = self._parse_llm(data, sim_code, personas)
    self._validate(case, personas)
    return case

  def _parse_llm(self, data: dict, sim_code: str,
                 personas: List[str]) -> CaseScenario:
    secrets = {}
    for name, sec in (data.get("npc_secrets") or {}).items():
      sec = dict(sec)
      sec["npc_name"] = name
      secrets[name] = NPCSecret(**sec)
    for name in personas:
      if name not in secrets:
        secrets[name] = NPCSecret(npc_name=name, role=ROLE_UNRELATED)

    case = CaseScenario(
      case_id=CaseScenario.new_id(data.get("title", "")),
      sim_code=sim_code,
      title=data.get("title", "Generated Case"),
      seed_hint=self.seed_hint,
      victim=data.get("victim", "Unknown"),
      victim_backstory=data.get("victim_backstory", ""),
      murderer=data.get("murderer", personas[0]),
      murderer_motive=data.get("murderer_motive", data.get("motive_text", "")),
      accomplices=list(data.get("accomplices") or []),
      witnesses=list(data.get("witnesses") or []),
      murder_time=data.get("murder_time", "Day 1, 22:00"),
      murder_location=data.get("murder_location", "Hobbs Cafe"),
      murder_method=data.get("murder_method", data.get("method_text", "")),
      npc_secrets=secrets,
      evidence=[Evidence(**e) for e in (data.get("evidence") or [])],
      timeline=[TimelineEvent(**t) for t in (data.get("timeline") or [])],
      motive_key=data.get("motive_key", ""),
      motive_text=data.get("motive_text", data.get("murderer_motive", "")),
      method_key=data.get("method_key", ""),
      method_text=data.get("method_text", data.get("murder_method", "")),
      one_liner=data.get("one_liner", ""),
      created_at=datetime.now().isoformat(timespec="seconds"),
    )
    case.physical_evidence = case.visible_evidence
    return case

  def _validate(self, case: CaseScenario, personas: List[str]):
    if case.murderer not in personas:
      raise ValueError(f"murderer {case.murderer} not in roster")
    if len(case.npc_secrets) < len(personas):
      for name in personas:
        if name not in case.npc_secrets:
          case.npc_secrets[name] = _minimal_unrelated_secret(name, case)


def _minimal_unrelated_secret(persona_name: str, case: CaseScenario) -> NPCSecret:
  victim = case.victim or "the victim"
  loc = case.murder_location or "town"
  when = case.murder_time or "recently"
  return NPCSecret(
    npc_name=persona_name,
    role=ROLE_UNRELATED,
    knows_facts=[
      f"公开消息：{victim} 在 {loc} 附近遇害（{when}）。",
      f"我是 {persona_name}，不是核心证人，只知道镇上八卦和自己亲眼所见。",
    ],
    injected_thoughts=[
      f"全镇都在议论 {victim} 的死。我是 {persona_name}。"
      f"和人聊天时要用名单里的全名，可能会聊到命案与昨晚的行踪。",
    ],
  )


def _inject_persona(rs, persona_name: str, secret: NPCSecret, case: CaseScenario):
  if persona_name not in rs.personas:
    return
  persona = rs.personas[persona_name]
  scratch = persona.scratch

  scratch.murder_role = secret.role
  scratch.case_secret_json = json.dumps({
    "role": secret.role,
    "real_location_at_murder": secret.real_location_at_murder,
    "claimed_location": secret.claimed_location,
    "knows_facts": secret.knows_facts,
    "witnessed_events": secret.witnessed_events,
    "will_lie_about": secret.will_lie_about,
    "lie_reason": secret.lie_reason,
    "covers_for": secret.covers_for,
  }, ensure_ascii=False)
  scratch.nervousness = secret.nervousness_baseline
  scratch.will_lie_about = list(secret.will_lie_about)
  scratch.exposed_lies = []
  scratch.is_dead = persona_name == case.victim

  if case.npc_daily_plans.get(persona_name):
    scratch.daily_plan_req = case.npc_daily_plans[persona_name]

  tier = "core" if persona_name in (case.core_npcs or []) else "simplified"
  if secret.role == ROLE_VICTIM:
    tier = "simplified"
  scratch.cognitive_tier = tier
  attach_case_context(scratch, case, list(rs.personas.keys()))

  created = scratch.curr_time or datetime.strptime(
    "February 13, 2023, 08:00:00", "%B %d, %Y, %H:%M:%S")
  from persona.prompt_template.gpt_structure import get_embedding
  for thought_text in secret.injected_thoughts:
    persona.a_mem.add_thought(
      created,
      None,
      persona_name,
      "knows",
      "case secret",
      thought_text,
      set([thought_text[:40]]),
      5,
      (thought_text, get_embedding(thought_text)),
      None,
    )

  if persona_name != case.victim:
    gossip = build_public_gossip_thought(case, persona_name)
    persona.a_mem.add_thought(
      created,
      None,
      persona_name,
      "knows",
      "town gossip",
      gossip,
      set([gossip[:40]]),
      4,
      (gossip, get_embedding(gossip)),
      None,
    )


def inject_secrets(rs, case: CaseScenario):
  for name, secret in case.npc_secrets.items():
    _inject_persona(rs, name, secret, case)


def _fallback_briefing_story(case: CaseScenario) -> str:
  parts = [case.briefing_story, case.one_liner, case.victim_backstory]
  return "\n\n".join(p.strip() for p in parts if p and p.strip())


def ensure_npc_daily_plans(
    case: CaseScenario, personas: Optional[List[str]] = None) -> None:
  roster = personas or list(case.npc_secrets.keys())
  targets = list(case.core_npcs or [])
  if not targets:
    targets = [
      n for n in roster
      if n in case.npc_secrets
      and case.npc_secrets[n].role != ROLE_VICTIM
    ]
  missing = [
    n for n in targets
    if not (case.npc_daily_plans.get(n) or "").strip()
  ]
  if not missing:
    return

  try:
    from utils import fast_detective_boot
  except ImportError:
    fast_detective_boot = False

  if fast_detective_boot:
    for name in missing:
      sec = case.npc_secrets.get(name)
      case.npc_daily_plans[name] = fallback_daily_plan(
        name, case, sec or NPCSecret(npc_name=name, role=ROLE_UNRELATED))
    return

  from utils import llm_configured
  if llm_configured():
    from persona.prompt_template import gpt_structure as gs
    prompt_path = _PROMPT_DIR / "npc_daily_plans_generate.txt"
    system = prompt_path.read_text(encoding="utf-8") if prompt_path.is_file() else ""
    role_hints = {}
    for name in missing:
      sec = case.npc_secrets.get(name)
      if not sec:
        continue
      role_hints[name] = {
        "role": sec.role,
        "relation": sec.relation_to_victim or "",
        "claimed_location": sec.claimed_location or "",
      }
    user = (
      f"{system}\n\n"
      f"前情提要：\n{case.briefing_story or case.one_liner}\n\n"
      f"死者：{case.victim}\n"
      f"案发地点：{case.murder_location}\n"
      f"案发时间：{case.murder_time}\n\n"
      f"需规划日程的居民（含身份提示，勿在输出中暴露凶手）：\n"
      f"{json.dumps(role_hints, ensure_ascii=False)}\n"
    )
    try:
      data = gs.chat_json(user, caller="scenario.npc_daily_plans", max_tokens=2048)
      for name, plan in (data.get("plans") or {}).items():
        if name in missing and str(plan).strip():
          case.npc_daily_plans[name] = str(plan).strip()
    except Exception as exc:
      logger.warning("npc_daily_plans LLM failed: %s", exc)

  for name in missing:
    if (case.npc_daily_plans.get(name) or "").strip():
      continue
    sec = case.npc_secrets.get(name)
    case.npc_daily_plans[name] = fallback_daily_plan(
      name, case, sec or NPCSecret(npc_name=name, role=ROLE_UNRELATED))


def ensure_briefing_story(case: CaseScenario, personas: Optional[List[str]] = None) -> None:
  if case.briefing_story and sr.briefing_char_count(case.briefing_story) >= 180:
    return
  from utils import llm_configured

  if not llm_configured():
    case.briefing_story = _fallback_briefing_story(case)
    return

  from persona.prompt_template import gpt_structure as gs
  prompt_path = _PROMPT_DIR / "briefing_story_generate.txt"
  system = prompt_path.read_text(encoding="utf-8") if prompt_path.is_file() else ""
  roster = ", ".join(personas or [])
  witnesses = ", ".join(case.witnesses or [])
  user = (
    f"{system}\n\n"
    f"标题：{case.title}\n"
    f"死者：{case.victim}\n"
    f"案发地点：{case.murder_location}\n"
    f"案发时间：{case.murder_time}\n"
    f"案情一句：{case.one_liner}\n"
    f"死者背景：{case.victim_backstory}\n"
    f"动机类型：{case.motive_text}（{case.motive_key}）\n"
    f"手法类型：{case.method_text}（{case.method_key}）\n"
    f"证人：{witnesses}\n"
    f"本局种子（用于差异化意象，勿写入正文）：{case.seed_hint}\n"
    f"证人/相关居民 roster：{roster}\n"
    '输出 JSON：{"briefing_story": "正文"}'
  )
  data = gs.chat_json(user, caller="scenario.briefing_story", max_tokens=1024)
  story = (data.get("briefing_story") or "").strip()
  if story and len(story) >= 40:
    case.briefing_story = story
  else:
    case.briefing_story = _fallback_briefing_story(case)


def inject_detective_arrival_notice(rs) -> None:
  case = getattr(rs, "scenario", None)
  if not case:
    return
  from persona.prompt_template.gpt_structure import get_embedding

  victim = case.victim or "死者"
  thought = (
    f"外来侦探已到镇上查 {victim} 的命案。"
    f"我和乡亲说话时会更留意措辞，也会听到各种关于案情的议论。"
  )
  created = rs.curr_time
  for name, persona in rs.personas.items():
    if getattr(persona.scratch, "is_dead", False):
      continue
    persona.a_mem.add_thought(
      created,
      None,
      name,
      "knows",
      "detective arrival",
      thought,
      set([thought[:40]]),
      4,
      (thought, get_embedding(thought)),
      None,
    )


def generate_and_inject(rs, scenario_id: Optional[str] = None,
                        seed_hint: str = "", cmd_id: str = "boot") -> CaseScenario:
  import runtime_status

  scenario_id = scenario_id or stl_default_scenario_id
  personas = list(rs.personas.keys())
  runtime_status.begin_boot_init(len(personas), "正在生成剧本与案件…")

  case = ScenarioGenerator.load_or_generate(
    scenario_id, rs.sim_code, personas, seed_hint=seed_hint)
  runtime_status.set_boot_progress(32, "剧本骨架就绪，撰写前情提要…")

  try:
    from utils import fast_detective_boot
  except ImportError:
    fast_detective_boot = False

  if fast_detective_boot:
    needs_briefing = (
      not case.briefing_story
      or len(case.briefing_story.strip()) < 40
      or sr.is_skeleton_briefing(case.briefing_story))
    if needs_briefing:
      from utils import llm_configured
      if llm_configured():
        ensure_briefing_story(case, personas)
      else:
        case.briefing_story = _fallback_briefing_story(case)
  else:
    ensure_briefing_story(case, personas)
  runtime_status.set_boot_progress(48, "安排居民日程要求…")

  ensure_npc_daily_plans(case, personas)
  runtime_status.set_boot_progress(58, "保存案件档案…")

  root = _cases_root()
  os.makedirs(root, exist_ok=True)
  case_path = os.path.join(root, f"{case.case_id}.json")
  case.save(case_path)
  _set_active_case(case.case_id)
  _save_sim_case_mirror(case, rs.sim_code)

  for name in personas:
    if name not in case.npc_secrets:
      case.npc_secrets[name] = _minimal_unrelated_secret(name, case)
    else:
      sec = case.npc_secrets[name]
      if (sec.role == ROLE_UNRELATED and not sec.knows_facts
          and name not in (case.core_npcs or [])):
        case.npc_secrets[name] = _minimal_unrelated_secret(name, case)

  runtime_status.set_boot_progress(66, "注入案件秘密与记忆…")
  inject_secrets(rs, case)
  rs.scenario = case
  rs.case_id = case.case_id
  rs.scenario_ready = True
  rs.game_phase = "DAY_1_MORNING"
  runtime_status.mark_interview_ready("案件已就绪，可以开始询问")
  try:
    from game.orchestrator import publish_state
    publish_state(rs)
  except Exception:
    pass

  from persona.cognitive_modules.plan import prebootstrap_personas_at_case_boot
  runtime_status.enter_planning_phase("为居民生成可执行日程…")
  try:
    prebootstrap_personas_at_case_boot(rs, fast=fast_detective_boot)
  except Exception as exc:
    logger.exception("prebootstrap failed: %s", exc)
    try:
      import runtime_status
      runtime_status.finish_init("居民日程预生成失败，将边玩边生成")
    except Exception:
      pass
  try:
    from game.orchestrator import publish_state
    publish_state(rs)
  except Exception:
    pass

  if rs.detective_state and case.detective_start_tile:
    rs.detective_state.tile = tuple(case.detective_start_tile)

  outbox = os.path.join(fs_storage, rs.sim_code, "stl_outbox")
  write_response(
    outbox,
    cmd_id,
    "boot",
    True,
    payload={
      "case_id": case.case_id,
      "victim": case.victim,
      "murder_location": case.murder_location,
      "murder_time": case.murder_time,
      "title": case.title,
      "one_liner": case.one_liner,
    },
  )
  logger.info("injected case %s into %s", case.case_id, rs.sim_code)
  return case


if __name__ == "__main__":
  import argparse
  parser = argparse.ArgumentParser()
  parser.add_argument("--seed", default="42")
  parser.add_argument("--scenario", default=stl_default_scenario_id)
  args = parser.parse_args()
  case = ScenarioGenerator.load_or_generate(
    args.scenario, "preview_sim", seed_hint=args.seed)
  out = os.path.join(_cases_root(), f"preview_{args.seed}.json")
  os.makedirs(os.path.dirname(out), exist_ok=True)
  case.save(out)
  print(out)
