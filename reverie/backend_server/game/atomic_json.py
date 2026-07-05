"""
Cross-process JSON file I/O with Windows-safe atomic replace + retries.

On Windows, os.replace() fails with WinError 5 if another process (e.g. Django)
has _state.json open for reading. Writers retry; readers use short binary reads.
"""
import json
import os
import time

_WRITE_RETRIES = 12
_READ_RETRIES = 8
_RETRY_BASE_SEC = 0.02


def _replace_with_retry(src: str, dst: str) -> None:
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


def atomic_write_json(path, payload, indent=2, ensure_ascii=False):
  directory = os.path.dirname(path)
  if directory:
    os.makedirs(directory, exist_ok=True)
  tmp = f"{path}.{os.getpid()}.tmp"
  try:
    with open(tmp, "w", encoding="utf-8") as outfile:
      json.dump(payload, outfile, ensure_ascii=ensure_ascii, indent=indent)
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


def read_json(path, default=None):
  if default is None:
    default = {}
  if not os.path.isfile(path):
    return default
  for attempt in range(_READ_RETRIES):
    try:
      with open(path, "rb") as infile:
        raw = infile.read()
      if not raw.strip():
        return default
      return json.loads(raw.decode("utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
      time.sleep(_RETRY_BASE_SEC * (attempt + 1))
  return default
