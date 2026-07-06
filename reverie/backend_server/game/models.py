"""STL 数据模型。"""
from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

ROLE_MURDERER = "MURDERER"
ROLE_ACCOMPLICE = "ACCOMPLICE"
ROLE_WITNESS = "WITNESS"
ROLE_UNRELATED = "UNRELATED"
ROLE_VICTIM = "VICTIM"

VALID_ROLES = {
  ROLE_MURDERER, ROLE_ACCOMPLICE, ROLE_WITNESS, ROLE_UNRELATED, ROLE_VICTIM,
}

PERSONA_NAMES = [
  "Isabella Rodriguez", "Maria Lopez", "Klaus Mueller", "Ayesha Khan",
  "Giorgio Rossi", "Carlos Gomez", "Wolfgang Schulz", "Mei Lin",
  "John Lin", "Eddy Lin", "Jane Moreno", "Tom Moreno", "Arthur Burton",
  "Sam Moore", "Jennifer Moore", "Francisco Lopez", "Hailey Johnson",
  "Rajiv Patel", "Latoya Williams", "Abigail Chen", "Adam Smith",
  "Yuriko Yamamoto", "Ryan Park", "Tamara Taylor", "Marcus Vale",
]

PUBLIC_LOCATIONS = [
  "Hobbs Cafe", "Rose and Crown Pub", "Harvey Oak Supply Store",
  "The Willows Market and Pharmacy", "Dorm for Oak Hill College",
  "Johnson Park", "Ryan Park's apartment", "Giorgio Rossi's apartment",
  "Arthur Burton's apartment", "Tamara Taylor and Carmen Ortiz's house",
  "Moreno family's house", "Lin family's house", "Moore family's house",
  "Klaus Mueller's apartment", "Maria Lopez's apartment",
  "Isabella Rodriguez's apartment", "Wolfgang Schulz's apartment",
  "Yuriko Yamamoto's house", "Adam Smith's house",
]


@dataclass
class TimelineEvent:
  time_label: str
  description: str
  involved_npcs: List[str] = field(default_factory=list)
  is_public: bool = True


@dataclass
class Evidence:
  evidence_id: str
  location: str
  description: str
  is_key: bool = False
  points_to_npc: Optional[str] = None
  is_red_herring: bool = False
  release_gate: str = "day1_morning"
  discovered_by_player: bool = False


@dataclass
class PhysicalEvidence:
  evidence_id: str
  location: str
  description: str
  is_key: bool = False
  points_to_npc: Optional[str] = None
  release_gate: str = "day1_morning"

  @classmethod
  def from_evidence(cls, e: Evidence) -> "PhysicalEvidence":
    if e.is_red_herring:
      raise ValueError("red herring cannot become PhysicalEvidence")
    return cls(
      evidence_id=e.evidence_id,
      location=e.location,
      description=e.description,
      is_key=bool(e.is_key),
      points_to_npc=e.points_to_npc,
      release_gate=e.release_gate,
    )

  def to_dict(self) -> Dict[str, Any]:
    return asdict(self)


@dataclass
class NPCSecret:
  npc_name: str
  role: str
  real_location_at_murder: str = ""
  claimed_location: str = ""
  knows_facts: List[str] = field(default_factory=list)
  witnessed_events: List[str] = field(default_factory=list)
  will_lie_about: List[str] = field(default_factory=list)
  lie_reason: str = ""
  covers_for: Optional[str] = None
  relation_to_victim: str = ""
  relation_to_murderer: str = ""
  nervousness_baseline: float = 0.2
  injected_thoughts: List[str] = field(default_factory=list)


MAX_ACCUSE_ATTEMPTS = 2


@dataclass
class DetectiveState:
  tile: Tuple[int, int] = (58, 39)
  found_evidence_ids: List[str] = field(default_factory=list)
  evidence_journal: List[Dict[str, Any]] = field(default_factory=list)
  bugged_locations: List[str] = field(default_factory=list)
  pressed_npcs: List[str] = field(default_factory=list)
  accused_finalized: bool = False
  accuse_attempts: int = 0
  accuse_history: List[Dict[str, Any]] = field(default_factory=list)
  interview_log: List[Dict[str, Any]] = field(default_factory=list)
  game_over: bool = False
  day: int = 1
  phase: str = "morning"
  timeout: bool = False

  @property
  def game_day(self) -> int:
    return self.day

  def to_dict(self) -> Dict[str, Any]:
    d = asdict(self)
    d["tile"] = list(self.tile)
    d["game_day"] = self.game_day
    return d

  @classmethod
  def from_dict(cls, data: Dict[str, Any]) -> "DetectiveState":
    allowed = {
      "tile", "found_evidence_ids", "evidence_journal", "bugged_locations",
      "pressed_npcs", "accused_finalized", "accuse_attempts", "accuse_history",
      "interview_log",
      "game_over", "day", "phase", "timeout",
    }
    extra = set(data.keys()) - allowed - {"game_day"}
    if extra:
      raise ValueError(f"unknown DetectiveState keys: {extra}")
    tile = data.get("tile", [58, 39])
    return cls(
      tile=tuple(tile),
      found_evidence_ids=list(data.get("found_evidence_ids") or []),
      evidence_journal=list(data.get("evidence_journal") or []),
      bugged_locations=list(data.get("bugged_locations") or []),
      pressed_npcs=list(data.get("pressed_npcs") or []),
      accused_finalized=bool(data.get("accused_finalized", False)),
      accuse_attempts=int(data.get("accuse_attempts", 0)),
      accuse_history=list(data.get("accuse_history") or []),
      interview_log=list(data.get("interview_log") or []),
      game_over=bool(data.get("game_over", False)),
      day=int(data.get("day", 1)),
      phase=str(data.get("phase", "morning")),
      timeout=bool(data.get("timeout", False)),
    )


@dataclass
class CaseScenario:
  case_id: str
  sim_code: str
  title: str
  seed_hint: str
  victim: str
  victim_backstory: str
  murderer: str
  murderer_motive: str
  accomplices: List[str]
  witnesses: List[str]
  murder_time: str
  murder_location: str
  murder_method: str
  npc_secrets: Dict[str, NPCSecret] = field(default_factory=dict)
  evidence: List[Evidence] = field(default_factory=list)
  timeline: List[TimelineEvent] = field(default_factory=list)
  llm_model: str = ""
  llm_tokens_input: int = 0
  llm_tokens_output: int = 0
  created_at: str = ""
  max_days: int = 3
  one_liner: str = ""
  briefing_story: str = ""
  motive_key: str = ""
  motive_text: str = ""
  method_key: str = ""
  method_text: str = ""
  detective_start_tile: Tuple[int, int] = (58, 39)
  physical_evidence: List[PhysicalEvidence] = field(default_factory=list)
  scheduled_events: Dict[str, dict] = field(default_factory=dict)
  motive_options: List[Dict[str, str]] = field(default_factory=list)
  method_options: List[Dict[str, str]] = field(default_factory=list)
  npc_daily_plans: Dict[str, str] = field(default_factory=dict)
  endings: Dict[str, str] = field(default_factory=dict)
  core_npcs: List[str] = field(default_factory=list)
  name_disambiguation: str = ""

  @classmethod
  def new_id(cls, seed: str = "") -> str:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    h = hashlib.sha1(
      f"{ts}{seed or uuid.uuid4().hex}".encode("utf-8")).hexdigest()[:6]
    return f"case_{ts}_{h}"

  def to_dict(self) -> Dict[str, Any]:
    d = asdict(self)
    d["npc_secrets"] = {k: asdict(v) for k, v in self.npc_secrets.items()}
    d["detective_start_tile"] = list(self.detective_start_tile)
    d["physical_evidence"] = [p.to_dict() for p in self.physical_evidence]
    return d

  def to_json(self) -> str:
    return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

  def save(self, path: str) -> None:
    with open(path, "w", encoding="utf-8") as outfile:
      outfile.write(self.to_json())

  @classmethod
  def load(cls, path: str) -> "CaseScenario":
    with open(path, encoding="utf-8") as infile:
      data = json.load(infile)
    return cls.from_dict(data)

  @classmethod
  def from_dict(cls, data: Dict[str, Any]) -> "CaseScenario":
    data = dict(data)
    secrets = {
      k: NPCSecret(**v)
      for k, v in data.pop("npc_secrets", {}).items()
    }
    evidence = [Evidence(**e) for e in data.pop("evidence", [])]
    timeline = [TimelineEvent(**t) for t in data.pop("timeline", [])]
    physical = [
      PhysicalEvidence(**p) for p in data.pop("physical_evidence", [])
    ]
    dst = data.pop("detective_start_tile", None)
    if dst is not None:
      data["detective_start_tile"] = tuple(dst)
    return cls(
      npc_secrets=secrets,
      evidence=evidence,
      timeline=timeline,
      physical_evidence=physical,
      **data,
    )

  @property
  def visible_evidence(self) -> List[PhysicalEvidence]:
    if self.physical_evidence:
      return list(self.physical_evidence)
    return [
      PhysicalEvidence.from_evidence(e)
      for e in self.evidence if not e.is_red_herring
    ]
