"""
Normalize model IDs per provider (OpenRouter requires vendor/model slugs).
"""

# Bare IDs that OpenRouter rejects as ambiguous.
OPENROUTER_SHORT_ALIASES = {
  "deepseek-chat": "deepseek/deepseek-chat",
  "deepseek-reasoner": "deepseek/deepseek-r1",
  "deepseek-r1": "deepseek/deepseek-r1",
  "deepseek-v3": "deepseek/deepseek-chat",
  "deepseek-v4-flash": "deepseek/deepseek-v4-flash",
}


def normalize_model_id(provider, model_id):
  model_id = (model_id or "").strip()
  if not model_id:
    return model_id

  provider = (provider or "").lower()

  if provider == "openrouter":
    lower = model_id.lower()
    if lower in OPENROUTER_SHORT_ALIASES:
      return OPENROUTER_SHORT_ALIASES[lower]
    if "/" not in model_id:
      # OpenRouter requires vendor/model; bare IDs are ambiguous.
      if lower.startswith("deepseek-"):
        return f"deepseek/{model_id}"
    return model_id

  if provider == "deepseek":
    if model_id.startswith("deepseek/"):
      return model_id.split("/", 1)[1]
    return model_id

  return model_id
