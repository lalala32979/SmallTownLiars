"""
Django-side wrapper for LLM credential probe (reuses reverie provider).
"""
import os
import sys


def _ensure_backend_path():
  root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
  backend = os.path.join(root, "reverie", "backend_server")
  if backend not in sys.path:
    sys.path.insert(0, backend)
  return backend


def normalize_model_for_provider(provider, model_id):
  _ensure_backend_path()
  from game.llm_model_ids import normalize_model_id
  return normalize_model_id(provider, model_id)


def probe_llm(provider, api_key, api_base, model):
  _ensure_backend_path()
  from game.llm_provider import verify_llm_credentials
  model = normalize_model_for_provider(provider, model)
  ok, message, latency_ms = verify_llm_credentials(
    provider, api_key, api_base, model)
  return {
    "ok": ok,
    "message": message,
    "latency_ms": latency_ms,
  }
