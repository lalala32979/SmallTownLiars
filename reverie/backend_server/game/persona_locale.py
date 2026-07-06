"""
Player-facing Chinese labels for roster persona names.
Internal keys (English full names) stay unchanged for logic and APIs.
"""
from __future__ import annotations

import re
from typing import Dict, Optional

# 名·姓，与 scenario_roll_generate 示例一致
PERSONA_ZH: Dict[str, str] = {
  "Isabella Rodriguez": "伊莎贝拉·罗德里格斯",
  "Maria Lopez": "玛丽亚·洛佩兹",
  "Klaus Mueller": "克劳斯·穆勒",
  "Ayesha Khan": "阿伊莎·汗",
  "Giorgio Rossi": "乔治奥·罗西",
  "Carlos Gomez": "卡洛斯·戈麦斯",
  "Wolfgang Schulz": "沃尔夫冈·舒尔茨",
  "Mei Lin": "梅·林",
  "John Lin": "约翰·林",
  "Eddy Lin": "埃迪·林",
  "Jane Moreno": "简·莫雷诺",
  "Tom Moreno": "汤姆·莫雷诺",
  "Arthur Burton": "亚瑟·伯顿",
  "Sam Moore": "山姆·摩尔",
  "Jennifer Moore": "珍妮弗·摩尔",
  "Francisco Lopez": "弗朗西斯科·洛佩兹",
  "Hailey Johnson": "海莉·约翰逊",
  "Rajiv Patel": "拉吉夫·帕特尔",
  "Latoya Williams": "拉托亚·威廉姆斯",
  "Abigail Chen": "阿比盖尔·陈",
  "Adam Smith": "亚当·史密斯",
  "Yuriko Yamamoto": "山本百合子",
  "Ryan Park": "瑞安·朴",
  "Tamara Taylor": "塔玛拉·泰勒",
  "Marcus Vale": "马库斯·韦尔",
}

_SORTED_EN_NAMES = sorted(PERSONA_ZH.keys(), key=len, reverse=True)

_INITIALS_TOKEN_RE = re.compile(
  r"(?<![A-Za-z·])([A-Z])\.?\s*([A-Z])\.?(?![A-Za-z·])")


def persona_label(name: Optional[str]) -> str:
  if not name:
    return ""
  key = name.strip()
  return PERSONA_ZH.get(key, key)


def persona_labels_map(names=None) -> Dict[str, str]:
  if names is None:
    return dict(PERSONA_ZH)
  return {n: persona_label(n) for n in names if n}


def _initials_variants(en_name: str) -> list:
  parts = en_name.split()
  if len(parts) < 2:
    return []
  first, last = parts[0][0].upper(), parts[-1][0].upper()
  return [
    f"{first}.{last}.",
    f"{first}.{last}",
    f"{first} {last}.",
    f"{first}{last}",
  ]


def build_initials_to_zh(roster=None) -> Dict[str, str]:
  """Map initials like F.L. -> 弗朗西斯科·洛佩兹 (roster-unique only)."""
  names = list(roster) if roster else list(PERSONA_ZH.keys())
  out: Dict[str, str] = {}
  ambiguous: set = set()
  for en in names:
    zh = persona_label(en)
    if not zh or zh == en:
      continue
    for variant in _initials_variants(en):
      key = variant.upper()
      if key in out and out[key] != zh:
        ambiguous.add(key)
      else:
        out[key] = zh
  for key in ambiguous:
    out.pop(key, None)
  return out


def has_abbreviated_names(text: str) -> bool:
  if not text:
    return False
  return bool(_INITIALS_TOKEN_RE.search(text))


def expand_initials_in_text(text: str, roster=None) -> str:
  if not text:
    return text
  imap = build_initials_to_zh(roster)
  if not imap:
    return text
  out = text
  for pat in sorted(imap.keys(), key=len, reverse=True):
    zh = imap[pat]
    dotted = pat if "." in pat else f"{pat[0]}.{pat[1]}."
    for variant in {pat, dotted, pat.replace(".", ""), pat.replace(".", " ")}:
      if variant in out:
        out = out.replace(variant, zh)

  def _repl(m):
    key = f"{m.group(1)}.{m.group(2)}."
    return imap.get(key, imap.get(f"{m.group(1)}.{m.group(2)}", m.group(0)))

  return _INITIALS_TOKEN_RE.sub(_repl, out)


def normalize_player_names_in_text(text: str, roster=None) -> str:
  """Player-facing copy: expand initials, then English full names -> 中文全名."""
  if not text:
    return text
  out = expand_initials_in_text(text, roster)
  for en in _SORTED_EN_NAMES:
    zh = PERSONA_ZH[en]
    if en in out:
      out = out.replace(en, zh)
  return out


def normalize_case_evidence(case, roster=None) -> None:
  names = list(roster or [])
  if getattr(case, "core_npcs", None):
    names.extend(case.core_npcs)
  for attr in ("victim", "murderer", "witnesses"):
    val = getattr(case, attr, None)
    if isinstance(val, list):
      names.extend(val)
    elif val:
      names.append(val)
  names = list(dict.fromkeys(n for n in names if n))
  for ev in getattr(case, "physical_evidence", None) or []:
    if ev.description:
      ev.description = normalize_player_names_in_text(ev.description, names)


def localize_names_in_text(text: str) -> str:
  return normalize_player_names_in_text(text)


def localize_evidence_item(item: dict) -> dict:
  if not item:
    return item
  out = dict(item)
  pt = out.get("points_to_npc")
  if pt:
    out["points_to_npc_label"] = persona_label(pt)
  for field in ("description", "discovery_line"):
    if out.get(field):
      out[field] = normalize_player_names_in_text(str(out[field]))
  return out


def localize_interview_entry(entry: dict) -> dict:
  if not entry:
    return entry
  out = dict(entry)
  npc = out.get("npc_name")
  if npc:
    out["npc_display_name"] = persona_label(npc)
  if out.get("content"):
    out["content"] = normalize_player_names_in_text(str(out["content"]))
  return out
