#!/usr/bin/env python3
"""Batch-generate random scenarios and collect quality metrics."""
from __future__ import annotations

import json
import os
import re
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "reverie" / "backend_server"
sys.path.insert(0, str(BACKEND))
os.chdir(BACKEND)

from utils import llm_configured, reload_llm_runtime_config  # noqa: E402
from game.models import PERSONA_NAMES, ROLE_MURDERER, ROLE_VICTIM  # noqa: E402
from game.scenario import ScenarioGenerator  # noqa: E402
from game import scenario_roll as sr  # noqa: E402

RUNS = int(os.environ.get("BATCH_RUNS", "20"))
PERSONAS = PERSONA_NAMES[:6]
OUT_DIR = ROOT / "temp_storage" / "scenario_batch"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def _briefing_len(text: str) -> int:
  return len((text or "").replace("\n", "").strip())


def _spoiler_in_text(text: str, murderer: str) -> bool:
  if not text or not murderer:
    return False
  return murderer.lower() in text.lower()


def _fake_names(text: str, roster: list[str]) -> list[str]:
  """Heuristic: capitalized Western name pairs not in roster."""
  if not text:
    return []
  roster_lower = {n.lower() for n in roster}
  found = []
  for m in re.finditer(r"\b([A-Z][a-z]+ [A-Z][a-z]+)\b", text):
    name = m.group(1)
    if name.lower() not in roster_lower and name not in found:
      found.append(name)
  return found


def analyze_case(case, personas, pools, elapsed: float) -> dict:
  issues = sr.validate_rules(case, personas, pools)
  is_fallback = (
    (case.seed_hint or "").startswith("fallback:")
    or "系统回退预设案" in (case.one_liner or "")
    or case.case_id and "night_at_the_bar" in (case.title or "").lower()
    and case.murderer == "Wolfgang Schulz"
    and case.victim == "Marcus Vale"
    and "fallback" in (case.seed_hint or "")
  )
  # stricter fallback check
  is_fallback = (case.seed_hint or "").startswith("fallback:") or (
    "系统回退预设案" in (case.one_liner or "")
  )

  blen = _briefing_len(case.briefing_story)
  briefing_ok = 180 <= blen <= 420  # allow slight overflow

  spoiler_brief = _spoiler_in_text(case.briefing_story, case.murderer)
  spoiler_liner = _spoiler_in_text(case.one_liner, case.murderer)

  fake_in_brief = _fake_names(case.briefing_story, personas)
  fake_in_secrets = []
  for name, sec in (case.npc_secrets or {}).items():
    for t in (sec.injected_thoughts or []) + (sec.knows_facts or []):
      fake_in_secrets.extend(_fake_names(t, personas))

  core_missing_thoughts = []
  for npc in case.core_npcs or []:
    if npc == case.victim:
      continue
    sec = case.npc_secrets.get(npc)
    if not sec or not sec.injected_thoughts:
      core_missing_thoughts.append(npc)

  key_ev = [
    e for e in (case.physical_evidence or [])
    if e.is_key and e.points_to_npc == case.murderer
  ]

  return {
    "case_id": case.case_id,
    "seed_hint": case.seed_hint,
    "title": case.title,
    "one_liner": case.one_liner,
    "victim": case.victim,
    "murderer": case.murderer,
    "accomplices": list(case.accomplices or []),
    "location": case.murder_location,
    "motive_key": case.motive_key,
    "method_key": case.method_key,
    "murder_time": case.murder_time,
    "briefing_len": blen,
    "briefing_ok": briefing_ok,
    "briefing_preview": (case.briefing_story or "")[:120] + "...",
    "rules_ok": not issues,
    "rules_issues": issues,
    "is_fallback": is_fallback,
    "spoiler_briefing": spoiler_brief,
    "spoiler_one_liner": spoiler_liner,
    "fake_names_briefing": fake_in_brief,
    "fake_names_secrets": list(set(fake_in_secrets)),
    "core_missing_thoughts": core_missing_thoughts,
    "key_evidence_count": len(key_ev),
    "core_npc_count": len(case.core_npcs or []),
    "elapsed_sec": round(elapsed, 2),
  }


def main():
  reload_llm_runtime_config()
  if not llm_configured():
    print("ERROR: LLM not configured. Set .env or llm_runtime.json")
    sys.exit(1)

  pools = sr.load_pools()
  results = []
  t0 = time.time()

  print(f"Batch scenario generation: {RUNS} runs, {len(PERSONAS)} personas")
  print(f"Roster: {', '.join(PERSONAS)}")
  print("-" * 60)

  for i in range(1, RUNS + 1):
    seed = f"batch_quality_{i:02d}"
    sim = f"batch_sim_{i:02d}"
    start = time.time()
    try:
      case = ScenarioGenerator.generate_from_roll(sim, PERSONAS, seed_hint=seed)
      row = analyze_case(case, PERSONAS, pools, time.time() - start)
      row["run"] = i
      row["error"] = ""
      # save full case (minus huge fields) for inspection
      case_path = OUT_DIR / f"case_{i:02d}.json"
      case.save(str(case_path))
    except Exception as exc:
      row = {
        "run": i,
        "seed_hint": seed,
        "error": str(exc),
        "is_fallback": True,
        "rules_ok": False,
        "elapsed_sec": round(time.time() - start, 2),
      }
    results.append(row)
    status = "OK" if row.get("rules_ok") and not row.get("is_fallback") else (
      "FALLBACK" if row.get("is_fallback") else "ISSUES"
    )
    print(
      f"  [{i:02d}/{RUNS}] {status} "
      f"victim={row.get('victim','?')} murderer={row.get('murderer','?')} "
      f"loc={row.get('location','?')} {row.get('elapsed_sec',0)}s"
    )

  total_sec = round(time.time() - t0, 1)
  ok = [r for r in results if r.get("rules_ok") and not r.get("is_fallback")]
  fallback = [r for r in results if r.get("is_fallback")]
  errors = [r for r in results if r.get("error")]

  summary = {
    "generated_at": datetime.now().isoformat(timespec="seconds"),
    "runs": RUNS,
    "personas": PERSONAS,
    "total_sec": total_sec,
    "success_count": len(ok),
    "fallback_count": len(fallback),
    "error_count": len(errors),
    "briefing_len_avg": round(
      sum(r.get("briefing_len", 0) for r in results if not r.get("error"))
      / max(1, len(results) - len(errors)), 1),
    "briefing_len_in_range": sum(1 for r in results if r.get("briefing_ok")),
    "spoiler_briefing_count": sum(1 for r in results if r.get("spoiler_briefing")),
    "spoiler_one_liner_count": sum(1 for r in results if r.get("spoiler_one_liner")),
    "fake_names_any": sum(
      1 for r in results
      if r.get("fake_names_briefing") or r.get("fake_names_secrets")),
    "victim_dist": dict(Counter(r.get("victim") for r in ok)),
    "murderer_dist": dict(Counter(r.get("murderer") for r in ok)),
    "location_dist": dict(Counter(r.get("location") for r in ok)),
    "motive_dist": dict(Counter(r.get("motive_key") for r in ok)),
    "method_dist": dict(Counter(r.get("method_key") for r in ok)),
    "avg_elapsed_sec": round(
      sum(r.get("elapsed_sec", 0) for r in results) / max(1, len(results)), 2),
    "results": results,
  }

  out_path = OUT_DIR / "batch_report.json"
  with open(out_path, "w", encoding="utf-8") as f:
    json.dump(summary, f, ensure_ascii=False, indent=2)

  print("-" * 60)
  print(f"Done in {total_sec}s -> {out_path}")
  print(json.dumps({k: v for k, v in summary.items() if k != "results"},
                   ensure_ascii=False, indent=2))


if __name__ == "__main__":
  main()
