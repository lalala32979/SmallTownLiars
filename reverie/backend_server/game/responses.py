"""
Unified STL outbox writer — sole exit for command responses.
"""
import json
import os
from typing import Any, Dict, Optional

from game import llm_meter
from game.atomic_json import atomic_write_json


def _atomic_write(path: str, payload: dict):
  atomic_write_json(path, payload)


def write_response(
  outbox_dir: str,
  cmd_id: str,
  cmd_type: str,
  ok: bool,
  payload: Optional[Dict[str, Any]] = None,
  error: str = "",
):
  body = {
    "ok": ok,
    "cmd_type": cmd_type,
    "cmd_id": cmd_id,
    "payload": payload or {},
    "error": error or "",
    "_meter_delta": llm_meter.meter_delta(),
    "_meter_snapshot": llm_meter.meter_snapshot(),
  }
  os.makedirs(outbox_dir, exist_ok=True)
  _atomic_write(os.path.join(outbox_dir, f"{cmd_id}.json"), body)
  return body
