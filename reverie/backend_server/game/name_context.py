"""
Build roster / case context for STL detective LLM prompts and persona scratch.
"""
from __future__ import annotations

from typing import List

from game.models import (
  ROLE_ACCOMPLICE,
  ROLE_MURDERER,
  ROLE_UNRELATED,
  ROLE_VICTIM,
  ROLE_WITNESS,
  CaseScenario,
  NPCSecret,
)

_ROLE_LABELS_ZH = {
  ROLE_MURDERER: "与命案有深层牵连（绝不可主动认罪或透露作案细节）",
  ROLE_ACCOMPLICE: "协助掩盖案情（勿暴露共谋）",
  ROLE_WITNESS: "掌握部分关键线索的证人",
  ROLE_VICTIM: "已死亡",
  ROLE_UNRELATED: "普通镇民，只知公开传闻",
}


def build_name_context(case: CaseScenario, roster: List[str]) -> str:
  victim = case.victim or "死者"
  names = sorted(n for n in roster if n)
  lines = [
    f"死者全名：{victim}（首次提及必须用全名，之后可简称 {victim.split()[0]}）。",
    "本局合法居民全名（提及他人时只能用下列全名，禁止编造或张冠李戴）：",
    "、".join(names) if names else "（无）",
    "提及他人时优先使用「名+姓」全名，不要只用一个常见名（如 Klaus）而不加姓。",
  ]
  if case.name_disambiguation:
    lines.append(case.name_disambiguation)
  return "\n".join(lines)


def build_public_case_brief(case: CaseScenario, max_chars: int = 420) -> str:
  victim = case.victim or "死者"
  try:
    from game.location_locale import location_label
    loc = location_label(case.murder_location or "") or "镇上"
  except ImportError:
    loc = case.murder_location or "镇上"
  when = case.murder_time or "近日"
  one = (case.one_liner or "").strip()
  story = (case.briefing_story or one or "").strip()
  if len(story) > max_chars:
    story = story[:max_chars].rstrip() + "…"
  lines = [
    f"【全镇皆知的命案】{victim} 在 {when} 于 {loc} 遇害，小镇人心惶惶。",
  ]
  if one:
    lines.append(f"传闻：{one}")
  if story:
    lines.append(f"前情：{story}")
  return "\n".join(lines)


def build_role_chat_hint(role: str, victim: str) -> str:
  label = _ROLE_LABELS_ZH.get(role or ROLE_UNRELATED, _ROLE_LABELS_ZH[ROLE_UNRELATED])
  victim = victim or "死者"
  return (
    f"你在此案中的立场：{label}。"
    f"与乡亲闲聊时很可能会谈到 {victim} 之死、昨夜的骚乱、谣言与彼此的不在场证明；"
    f"语气符合身份，勿剧透未公开的内幕。"
  )


def build_public_gossip_thought(case: CaseScenario, persona_name: str) -> str:
  victim = case.victim or "死者"
  excerpt = (case.briefing_story or case.one_liner or "").strip()
  if len(excerpt) > 220:
    excerpt = excerpt[:220].rstrip() + "…"
  return (
    f"全镇都在议论 {victim} 的死。{excerpt} "
    f"我（{persona_name}）知道这是公开消息；"
    f"和熟人碰面时很可能会聊起这个案子、昨晚各自在哪。"
  )


def fallback_daily_plan(
    persona_name: str, case: CaseScenario, secret: NPCSecret) -> str:
  try:
    from game.location_locale import location_label
    loc = location_label(case.murder_location or "") or "镇上公共场所"
  except ImportError:
    loc = case.murder_location or "镇上公共场所"
  victim = case.victim or "死者"
  role = secret.role if secret else ROLE_UNRELATED
  if role == ROLE_MURDERER:
    return (
      f"Day1: 尽量远离 {loc}，在学院或住处附近活动，听人议论时保持低调。"
      f" Day2: 照常上课或办事，避免与太多人深聊昨夜。"
      f" Day3: 在镇上露面但少谈命案。"
    )
  if role in (ROLE_WITNESS, ROLE_ACCOMPLICE):
    return (
      f"Day1: 在 {loc} 或咖啡馆附近活动，听人议论 {victim} 之死，谨慎与人交谈。"
      f" Day2: 照常上班或上学，有人提起命案时含糊应对。"
      f" Day3: 在镇上照常生活，留意侦探动向。"
    )
  if role == ROLE_VICTIM:
    return "（已死亡，无日程）"
  return (
    f"Day1: 在常去的地方活动，会听到关于 {victim} 的讨论。"
    f" Day2-3: 日常作息，偶尔和邻居聊起命案与镇上不安的气氛。"
  )


def attach_case_context(scratch, case: CaseScenario, roster: List[str]) -> None:
  scratch.case_victim_name = case.victim
  scratch.case_roster_json = __import__("json").dumps(sorted(roster), ensure_ascii=False)
  scratch.case_name_context = build_name_context(case, roster)
  scratch.case_public_brief = build_public_case_brief(case)
  scratch.case_murder_location = case.murder_location or ""
  scratch.case_murder_time = case.murder_time or ""
  role = getattr(scratch, "murder_role", "") or ROLE_UNRELATED
  scratch.case_chat_hint = build_role_chat_hint(role, case.victim)
