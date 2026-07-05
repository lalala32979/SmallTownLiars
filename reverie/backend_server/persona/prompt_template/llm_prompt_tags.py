"""
Auto-tag LLM calls from run_gpt_prompt_* with type + owning NPC.
"""
import runtime_status


def _persona_from_prompt_args(args, kwargs):
  for key in ("persona", "init_persona", "target_persona"):
    p = kwargs.get(key)
    if p is not None and hasattr(p, "scratch"):
      return p
  for arg in args:
    if hasattr(arg, "scratch") and hasattr(arg.scratch, "name"):
      return arg
  return None


def tag_run_gpt_prompt_module(mod):
  for name in list(vars(mod).keys()):
    if not (name.startswith("run_gpt_prompt_")
            or name.startswith("run_gpt_generate_")):
      continue
    fn = getattr(mod, name)
    if not callable(fn) or getattr(fn, "_llm_tagged", False):
      continue
    call_type = name[len("run_gpt_prompt_"):]
    setattr(mod, name, _make_wrapper(fn, call_type))


def _make_wrapper(original, call_type):
  def wrapper(*args, **kwargs):
    persona = _persona_from_prompt_args(args, kwargs)
    owner = persona.scratch.name if persona else "世界观"
    category = "npc" if persona else "world"
    runtime_status.push_llm_call_context(call_type, owner, category)
    try:
      return original(*args, **kwargs)
    finally:
      runtime_status.pop_llm_call_context()

  wrapper._llm_tagged = True
  wrapper.__name__ = getattr(original, "__name__", "wrapped_prompt")
  return wrapper
