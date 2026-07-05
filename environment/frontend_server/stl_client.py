"""
Django-side STL command client — writes stl_inbox, polls stl_outbox.
"""
import json
import os
import time
import uuid

STORAGE = "storage"
POLL_INTERVAL = 0.25
POLL_TIMEOUT = 120.0
_WRITE_RETRIES = 12
_READ_RETRIES = 8
_RETRY_BASE_SEC = 0.02


def _replace_with_retry(src, dst):
  last_err = None
  for attempt in range(_WRITE_RETRIES):
    try:
      os.replace(src, dst)
      return
    except OSError as exc:
      last_err = exc
      winerr = getattr(exc, "winerror", None)
      if winerr not in (5, 32) and attempt == 0:
        raise
      time.sleep(_RETRY_BASE_SEC * (attempt + 1))
  raise last_err


def _atomic_write_json(path, payload):
  directory = os.path.dirname(path)
  if directory:
    os.makedirs(directory, exist_ok=True)
  tmp = f"{path}.{os.getpid()}.tmp"
  try:
    with open(tmp, "w", encoding="utf-8") as outfile:
      json.dump(payload, outfile, ensure_ascii=False, indent=2)
      outfile.flush()
      try:
        os.fsync(outfile.fileno())
      except OSError:
        pass
    _replace_with_retry(tmp, path)
  finally:
    try:
      if os.path.isfile(tmp):
        os.remove(tmp)
    except OSError:
      pass


def _read_json(path, default=None):
  if default is None:
    default = {}
  if not os.path.isfile(path):
    return default
  for _ in range(_READ_RETRIES):
    try:
      with open(path, "rb") as infile:
        raw = infile.read()
      if not raw.strip():
        return default
      return json.loads(raw.decode("utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
      time.sleep(_RETRY_BASE_SEC)
  return default


def _sim_path(sim_code, *parts):
  return os.path.join(STORAGE, sim_code, *parts)


def new_cmd_id(prefix="cmd"):
  return f"{prefix}_{int(time.time())}_{uuid.uuid4().hex[:6]}"


def write_inbox(sim_code, cmd_type, payload, cmd_id=None):
  cmd_id = cmd_id or new_cmd_id(cmd_type)
  inbox = _sim_path(sim_code, "stl_inbox")
  os.makedirs(inbox, exist_ok=True)
  body = dict(payload)
  body["cmd_type"] = cmd_type
  body["cmd_id"] = cmd_id
  path = os.path.join(inbox, f"{cmd_type}_{cmd_id}.json")
  _atomic_write_json(path, body)
  return cmd_id


def read_outbox(sim_code, cmd_id, delete=True):
  path = _sim_path(sim_code, "stl_outbox", f"{cmd_id}.json")
  if not os.path.isfile(path):
    return None
  with open(path, encoding="utf-8") as infile:
    data = json.load(infile)
  if delete:
    try:
      os.remove(path)
    except OSError:
      pass
  return data


def call_reverie(sim_code, cmd_type, payload, timeout=POLL_TIMEOUT):
  cmd_id = write_inbox(sim_code, cmd_type, payload)
  deadline = time.time() + timeout
  while time.time() < deadline:
    resp = read_outbox(sim_code, cmd_id)
    if resp is not None:
      return resp
    time.sleep(POLL_INTERVAL)
  return {"ok": False, "cmd_id": cmd_id, "error": "timeout waiting for reverie"}


def read_state(sim_code):
  path = _sim_path(sim_code, "stl_outbox", "_state.json")
  return _read_json(path, {})


def read_events(sim_code, since_line=0):
  path = _sim_path(sim_code, "stl_outbox", "_events.jsonl")
  if not os.path.isfile(path):
    return []
  lines = []
  with open(path, encoding="utf-8") as infile:
    for i, line in enumerate(infile):
      if i < since_line:
        continue
      line = line.strip()
      if line:
        try:
          lines.append(json.loads(line))
        except ValueError:
          pass
  return lines
