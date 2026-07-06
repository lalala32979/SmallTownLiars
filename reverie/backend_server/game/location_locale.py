"""
Map location names (sector / arena / object) to Chinese for UI display.
Internal act_address keys stay English; only translate at presentation time.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Optional

_POOLS_PATH = Path(__file__).resolve().parent / "scenario_pools.json"

_WORLD_SKIP = {"the_ville", "theville", "the ville"}

_SECTOR_ZH: Dict[str, str] = {
  "artist's co-living space": "艺术家共居空间",
  "Arthur Burton's apartment": "Arthur Burton 的公寓",
  "Ryan Park's apartment": "Ryan Park 的公寓",
  "Isabella Rodriguez's apartment": "Isabella Rodriguez 的公寓",
  "Giorgio Rossi's apartment": "Giorgio Rossi 的公寓",
  "Carlos Gomez's apartment": "Carlos Gomez 的公寓",
  "The Rose and Crown Pub": "玫瑰与皇冠酒吧",
  "Rose and Crown Pub": "玫瑰与皇冠酒吧",
  "Hobbs Cafe": "霍布斯咖啡馆",
  "Oak Hill College": "Oak Hill 学院",
  "Johnson Park": "约翰逊公园",
  "Harvey Oak Supply Store": "Harvey Oak 五金店",
  "The Willows Market and Pharmacy": "柳树市场与药房",
  "Adam Smith's house": "Adam Smith 的家",
  "Yuriko Yamamoto's house": "Yuriko Yamamoto 的家",
  "Moore family's house": "摩尔家",
  "Tamara Taylor and Carmen Ortiz's house": "Tamara 与 Carmen 的家",
  "Moreno family's house": "莫雷诺家",
  "Lin family's house": "林家",
  "Dorm for Oak Hill College": "Oak Hill 学院宿舍",
  "Klaus Mueller's apartment": "Klaus Mueller 的公寓",
  "Maria Lopez's apartment": "Maria Lopez 的公寓",
  "Wolfgang Schulz's apartment": "Wolfgang Schulz 的公寓",
}

_ARENA_ZH: Dict[str, str] = {
  "main room": "主房间",
  "bathroom": "浴室",
  "kitchen": "厨房",
  "common room": "公共休息室",
  "garden": "花园",
  "pub": "酒吧大厅",
  "cafe": "咖啡馆内",
  "classroom": "教室",
  "library": "图书馆",
  "hallway": "走廊",
  "park": "公园",
  "supply store": "五金店",
  "store": "店铺",
  "Latoya Williams's room": "Latoya Williams 的房间",
  "Latoya Williams's bathroom": "Latoya Williams 的浴室",
  "Rajiv Patel's room": "Rajiv Patel 的房间",
  "Rajiv Patel's bathroom": "Rajiv Patel 的浴室",
  "Abigail Chen's room": "Abigail Chen 的房间",
  "Abigail Chen's bathroom": "Abigail Chen 的浴室",
  "Francisco Lopez's room": "Francisco Lopez 的房间",
  "Francisco Lopez's bathroom": "Francisco Lopez 的浴室",
  "Hailey Johnson's room": "Hailey Johnson 的房间",
  "Hailey Johnson's bathroom": "Hailey Johnson 的浴室",
  "Klaus Mueller's room": "Klaus Mueller 的宿舍",
  "Maria Lopez's room": "Maria Lopez 的宿舍",
  "Ayesha Khan's room": "Ayesha Khan 的宿舍",
  "Wolfgang Schulz's room": "Wolfgang Schulz 的宿舍",
  "man's bathroom": "男生浴室",
  "woman's bathroom": "女生浴室",
  "Tamara Taylor's room": "Tamara Taylor 的房间",
  "Carmen Ortiz's room": "Carmen Ortiz 的房间",
  "Tom and Jane Moreno's bedroom": "Tom 与 Jane 的卧室",
  "empty bedroom": "空卧室",
  "Mei and John Lin's bedroom": "Mei 与 John 的卧室",
  "Eddy Lin's bedroom": "Eddy Lin 的卧室",
}

_OBJECT_ZH: Dict[str, str] = {
  "bed": "床",
  "desk": "书桌",
  "closet": "衣柜",
  "shelf": "架子",
  "easel": "画架",
  "bathroom sink": "洗手台",
  "shower": "淋浴间",
  "toilet": "马桶",
  "kitchen sink": "厨房水槽",
  "refrigerator": "冰箱",
  "toaster": "烤面包机",
  "cooking area": "烹饪区",
  "common room table": "公共休息区桌子",
  "common room sofa": "公共休息区沙发",
  "guitar": "吉他",
  "microphone": "麦克风",
  "bar customer seating": "酒吧顾客座位",
  "behind the bar counter": "吧台后",
  "behind the cafe counter": "咖啡馆柜台后",
  "cafe customer seating": "咖啡馆顾客座位",
  "piano": "钢琴",
  "blackboard": "黑板",
  "game console": "游戏机",
  "computer desk": "电脑桌",
  "computer": "电脑",
  "library sofa": "图书馆沙发",
  "bookshelf": "书架",
  "library table": "图书馆桌子",
  "classroom student seating": "教室学生座位",
  "classroom podium": "讲台",
  "behind the pharmacy counter": "药房柜台后",
  "behind the grocery counter": "杂货柜台后",
  "pharmacy store shelf": "药房货架",
  "grocery store shelf": "杂货货架",
  "pharmacy store counter": "药房柜台",
  "grocery store counter": "杂货柜台",
  "supply store product shelf": "五金店货架",
  "behind the supply store counter": "五金店柜台后",
  "supply store counter": "五金店柜台",
  "dorm garden": "宿舍花园",
  "house garden": "庭院",
  "garden chair": "花园椅子",
  "park garden": "公园花园",
  "harp": "竖琴",
  "lifting weight": "健身器材",
  "pool table": "台球桌",
}

_pools_cache: Optional[dict] = None


def _norm_key(text: str) -> str:
  return " ".join(str(text or "").strip().lower().split())


def _lookup(table: Dict[str, str], key: str) -> Optional[str]:
  if not key:
    return None
  if key in table:
    return table[key]
  nk = _norm_key(key)
  for src, label in table.items():
    if _norm_key(src) == nk:
      return label
  return None


def _load_pools() -> dict:
  global _pools_cache
  if _pools_cache is not None:
    return _pools_cache
  try:
    if _POOLS_PATH.is_file():
      with open(_POOLS_PATH, encoding="utf-8") as infile:
        _pools_cache = json.load(infile)
        return _pools_cache
  except (OSError, ValueError, json.JSONDecodeError):
    pass
  _pools_cache = {}
  return _pools_cache


def location_label(location_id: str) -> str:
  """Translate a POI id (murder location, evidence location, etc.)."""
  loc = (location_id or "").strip()
  if not loc:
    return ""
  for entry in _load_pools().get("locations", []):
    if _norm_key(entry.get("id", "")) == _norm_key(loc):
      return entry.get("label", loc)
  sector = _lookup(_SECTOR_ZH, loc)
  if sector:
    return sector
  if ":" in loc:
    return translate_address(loc)
  return loc


def location_search_short(location_id: str) -> str:
  loc = (location_id or "").strip()
  for entry in _load_pools().get("locations", []):
    if _norm_key(entry.get("id", "")) == _norm_key(loc):
      return entry.get("search_button_short", "搜现场")
  return "搜现场"


def translate_location_part(part: str) -> str:
  text = (part or "").strip()
  if not text:
    return ""
  for table in (_SECTOR_ZH, _ARENA_ZH, _OBJECT_ZH):
    hit = _lookup(table, text)
    if hit:
      return hit
  return text


def translate_address(address: str) -> str:
  """Translate act_address or world:sector:arena[:object] paths for display."""
  addr = (address or "").strip()
  if not addr:
    return ""
  if addr.startswith("<persona>"):
    name = addr[len("<persona>"):].strip()
    return f"{name} 身边" if name else "与人交谈"
  if addr.startswith("<waiting>"):
    return "原地等待"

  parts = [p.strip() for p in addr.split(":") if p.strip()]
  if parts and _norm_key(parts[0]).replace(" ", "") in _WORLD_SKIP:
    parts = parts[1:]
  if not parts:
    return addr

  zh_parts = [translate_location_part(p) for p in parts]
  return " · ".join(zh_parts)


def format_action_description(action: str, address: str) -> str:
  """Build sidebar description with a localized location suffix."""
  act = (action or "").strip()
  loc = translate_address(address)
  if act and loc:
    return f"{act} @ {loc}"
  if act:
    return act
  return loc
