"""
LLM provider adapters — OpenAI-compatible client (openai>=1.0).
"""
import time
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Tuple

from openai import OpenAI

from game import llm_meter


def _format_api_error(exc: Exception) -> str:
  msg = str(exc).strip() or exc.__class__.__name__
  if len(msg) > 500:
    msg = msg[:500] + "…"
  return msg


def make_openai_client(
    api_key: str,
    api_base: str,
    provider_name: str = "deepseek",
) -> OpenAI:
  base = (api_base or "").rstrip("/")
  default_headers = None
  if (provider_name or "").lower() == "openrouter":
    default_headers = {
      "HTTP-Referer": "http://localhost:8000",
      "X-Title": "Small Town Liars",
    }
  return OpenAI(
    api_key=api_key,
    base_url=base,
    default_headers=default_headers,
  )


def verify_llm_credentials(
    provider: str,
    api_key: str,
    api_base: str,
    model: str,
    timeout: float = 45.0,
) -> Tuple[bool, str, int]:
  """
  Send a minimal chat completion to validate BYOK settings.
  Returns (ok, message, latency_ms).
  """
  api_key = (api_key or "").strip()
  model = (model or "").strip()
  if not api_key:
    return False, "请填写 API Key", 0
  if not model:
    return False, "请填写 Model ID", 0

  provider_name = (provider or "deepseek").lower()
  t0 = time.time()
  try:
    client = make_openai_client(api_key, api_base, provider_name)
    completion = client.chat.completions.create(
      model=model,
      messages=[{"role": "user", "content": "Reply with exactly: OK"}],
      max_tokens=8,
      timeout=timeout,
    )
    latency_ms = int((time.time() - t0) * 1000)
    choice = completion.choices[0] if completion.choices else None
    content = ""
    if choice and choice.message and choice.message.content:
      content = choice.message.content.strip()
    if not content:
      return False, "模型返回为空，请检查 Model ID", latency_ms
    return True, f"连接成功（{latency_ms} ms）", latency_ms
  except Exception as exc:
    latency_ms = int((time.time() - t0) * 1000)
    return False, _format_api_error(exc), latency_ms


class LLMProvider(ABC):
  name: str = "base"

  @abstractmethod
  def chat_completion(
    self,
    messages: List[Dict[str, str]],
    model: str,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
    top_p: Optional[float] = None,
    frequency_penalty: Optional[float] = None,
    presence_penalty: Optional[float] = None,
    stop=None,
    caller: str = "gpt_structure",
  ) -> str:
    ...

  def get_embedding(self, text: str, model: str) -> List[float]:
    raise NotImplementedError("embedding not supported by this provider")


class DeepSeekProvider(LLMProvider):
  name = "deepseek"

  def __init__(self, api_key: str, api_base: str, provider_name: str = "deepseek"):
    self.api_key = api_key
    self.api_base = (api_base or "").rstrip("/")
    self.provider_name = provider_name
    self._client = make_openai_client(api_key, self.api_base, provider_name)

  def chat_completion(
    self,
    messages,
    model,
    temperature=None,
    max_tokens=None,
    top_p=None,
    frequency_penalty=None,
    presence_penalty=None,
    stop=None,
    caller="gpt_structure",
  ):
    kwargs = {"model": model, "messages": messages}
    for key, val in (
      ("temperature", temperature),
      ("max_tokens", max_tokens),
      ("top_p", top_p),
      ("frequency_penalty", frequency_penalty),
      ("presence_penalty", presence_penalty),
      ("stop", stop),
    ):
      if val is not None:
        kwargs[key] = val

    t0 = time.time()
    try:
      completion = self._client.chat.completions.create(**kwargs)
    except Exception as exc:
      latency_ms = int((time.time() - t0) * 1000)
      llm_meter.record_call(
        model, 0, 0, latency_ms, ok=False,
        caller=caller, provider=self.name, error=_format_api_error(exc))
      raise

    usage = completion.usage
    prompt_tokens = getattr(usage, "prompt_tokens", 0) if usage else 0
    completion_tokens = getattr(usage, "completion_tokens", 0) if usage else 0
    content = completion.choices[0].message.content or ""
    latency_ms = int((time.time() - t0) * 1000)
    llm_meter.record_call(
      model,
      prompt_tokens,
      completion_tokens,
      latency_ms,
      ok=True,
      caller=caller,
      provider=self.name,
    )
    return content


class OpenRouterProvider(DeepSeekProvider):
  """OpenRouter uses the same OpenAI-compatible client; different base URL."""

  name = "openrouter"

  def __init__(self, api_key: str, api_base: str = "https://openrouter.ai/api/v1"):
    super().__init__(api_key, api_base, provider_name="openrouter")


_provider: Optional[LLMProvider] = None


def get_provider() -> LLMProvider:
  global _provider
  if _provider is not None:
    return _provider

  from utils import (
    llm_api_base,
    llm_api_key,
    llm_provider_name,
  )

  name = (llm_provider_name or "deepseek").lower()
  if name == "openrouter":
    _provider = OpenRouterProvider(llm_api_key, llm_api_base)
  else:
    _provider = DeepSeekProvider(llm_api_key, llm_api_base, provider_name=name)
  return _provider


def reset_provider():
  global _provider
  _provider = None
