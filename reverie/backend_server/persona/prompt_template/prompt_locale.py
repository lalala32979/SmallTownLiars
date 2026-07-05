"""
LLM prompt locale helpers — Chinese prompts and Chinese-only responses.
"""
import re

try:
  from utils import llm_locale_zh
except ImportError:
  llm_locale_zh = True

SYSTEM_PROMPT_ZH = (
  "你是「小小镇」居民行为仿真系统的推理模块。"
  "所有生成内容必须使用简体中文（对话、计划、描述、摘要、关键词、内心想法等）。"
  "NPC 之间的对白必须是自然口语化的中文；仅居民姓名与地图 sector/arena/object 可保留英文。"
  "按任务要求的格式输出，不要多余解释。"
)

USER_PROMPT_PREFIX_ZH = "【任务说明】请阅读以下内容并用简体中文完成。\n\n"
USER_PROMPT_SUFFIX_ZH = (
  "\n\n【输出要求】必须使用简体中文。"
  "NPC 台词禁止英文或中英混杂（人名、地名除外）。"
  "格式按上文要求；地图名与人名可保留英文。"
)

CONVERSATION_ZH_FOOTER = (
  "\n\n【对话输出强制要求】\n"
  "1. 角色对白必须使用自然、口语化的简体中文。\n"
  "2. 居民必须使用「名+姓」全名（如 Wolfgang Schulz、Klaus Mueller），"
  "禁止只写 Klaus 等易混淆简称；地图 sector/arena/object 可保留英文。\n"
  "3. 禁止英文对白或中英混杂台词（除人名地名外）。"
  "4. 只能提及真实在场的居民全名，禁止编造名单外人物。"
)

CONVERSATION_JSON_ZH_FOOTER = (
  CONVERSATION_ZH_FOOTER + "\n"
  "4. 仅输出合法 JSON；JSON 内所有台词字符串必须为简体中文。"
)

JSON_WRAP_ZH = "请仅输出有效 JSON，JSON 内所有字符串值必须为简体中文。"
JSON_EXAMPLE_ZH = "示例 JSON："


def is_zh():
  return bool(llm_locale_zh)


def system_message():
  if not is_zh():
    return None
  return SYSTEM_PROMPT_ZH


def wrap_user_prompt(prompt):
  if not is_zh():
    return prompt
  return USER_PROMPT_PREFIX_ZH + prompt + USER_PROMPT_SUFFIX_ZH


def json_special_instruction(special_instruction):
  if not is_zh():
    return special_instruction
  base = JSON_WRAP_ZH
  if special_instruction:
    base += " " + special_instruction
  return base


def resolve_prompt_path(prompt_lib_file):
  """Map v2/foo.txt -> v2_zh/foo.txt when Chinese locale is on."""
  if not is_zh():
    return prompt_lib_file
  path = prompt_lib_file.replace("\\", "/")
  for src, dst in (
    ("persona/prompt_template/v2/", "persona/prompt_template/v2_zh/"),
    ("persona/prompt_template/v1/", "persona/prompt_template/v1_zh/"),
    ("persona/prompt_template/v3_ChatGPT/", "persona/prompt_template/v3_ChatGPT_zh/"),
    ("persona/prompt_template/safety/", "persona/prompt_template/safety_zh/"),
  ):
    if src in path:
      return path.replace(src, dst)
  return prompt_lib_file


def parse_wake_hour(gpt_response):
  text = str(gpt_response or "").strip().lower()
  for sep in ("am", "点", "时", ":"):
    if sep in text:
      text = text.split(sep)[0]
  m = re.search(r"\d+", text)
  if m:
    return int(m.group())
  raise ValueError("no hour in response")


def extract_yes_no(gpt_response):
  text = str(gpt_response or "")
  for sep in (
    "用 yes 或 no 回答：",
    "Answer in \"yes\" or \"no\":",
    'Answer in "yes" or "no":',
    "Answer in yes or no:",
    "回答（yes/no）：",
  ):
    if sep in text:
      text = text.split(sep)[-1]
      break
  ans = text.strip().lower().split()[0] if text.strip() else ""
  if ans in ("yes", "y", "是", "对"):
    return "yes"
  if ans in ("no", "n", "否", "不"):
    return "no"
  return ans


def extract_option(gpt_response):
  text = str(gpt_response or "")
  for sep in ("Answer: Option", "答案：选项", "答案: Option"):
    if sep in text:
      text = text.split(sep)[-1]
      break
  digit = re.search(r"[12]", text.strip())
  if digit:
    return digit.group()
  return text.strip().lower()


def build_bootstrap_prompt(prompt_input, include_location, night_skip_enabled):
  name = prompt_input[3]
  target_hours = int(prompt_input[4])
  hour_labels = prompt_input[5]
  day_start = int(prompt_input[6])
  night_note = ""
  if day_start > 0 and night_skip_enabled:
    night_note = (
      f"本仿真跳过 {day_start:02d}:00 之前的夜间时段；"
      f"请勿规划睡觉或上床。活跃时段为 {day_start:02d}:00–24:00。\n"
    )
  prompt = (
    f"{prompt_input[0]}\n\n"
    f"生活方式：{prompt_input[1]}\n"
    f"当前日期：{prompt_input[2]}\n\n"
    f"{night_note}"
    f"请为 {name} 规划今日活跃时段。\n"
    f"为以下每个小时各写一条简短中文活动短语（无句号），共 {target_hours} 条。\n"
    f"小时列表：{hour_labels}。\n"
    f"每条应能接在「{name} 正在……」之后（如「经营咖啡馆」「做研究」）。\n"
    f"禁止出现睡觉、小睡、上床。\n\n"
    f"仅输出 JSON，键名如下：\n"
    f'- "wake_up_hour": 整数（使用 {day_start}）\n'
    f'- "daily_req": 4–6 条今日概要（中文字符串数组）\n'
    f'- "hourly": 恰好 {target_hours} 条 hourly 活动（中文）\n'
  )
  if include_location and prompt_input[7]:
    prompt += (
      f'- "sector": 从 [{prompt_input[7]}] 中选一项，作为第一条 hourly 活动所在区域\n'
      f'- "arena": 该 sector 内具体场所（地图中的英文名）\n'
      f'- "game_object": 该场所内使用的物体（英文名）\n'
    )
  return prompt


def bootstrap_example_output(include_location, target_hours, day_start):
  ex = (
    '{"wake_up_hour": 8, "daily_req": ["8点起床并完成晨间例行", "在咖啡馆工作"], '
    '"hourly": ["完成晨间例行", "开门营业"]'
  )
  if include_location:
    ex += (
      ', "sector": "Hobbs Cafe", "arena": "cafe", "game_object": "cooking area"'
    )
  ex += "}"
  return ex


def bootstrap_special_instruction(include_location, target_hours):
  msg = f"仅返回合法 JSON。hourly 必须恰好 {target_hours} 条，内容为中文。"
  if include_location:
    msg += " sector 必须从给定列表中逐字选取。"
  return msg


def localize_plan_prompts(statements, p_name, curr_date, prev_date, currently,
                          plan_note, thought_note):
  plan_prompt = statements + "\n"
  plan_prompt += (
    f"根据以上陈述，{p_name} 在规划 *{curr_date}* 时需要记住什么？"
    f"若有日程信息请尽量具体（日期、时间、地点）。\n\n"
    f"以 {p_name} 的第一人称用中文回答。"
  )
  thought_prompt = statements + "\n"
  thought_prompt += (
    f"根据以上陈述，如何概括 {p_name} 对近期生活的感受？\n\n"
    f"以 {p_name} 的第一人称用中文回答。"
  )
  currently_prompt = (
    f"{p_name} 在 {prev_date} 的状态：\n{currently}\n\n"
    f"{p_name} 在 {prev_date} 结束时的想法：\n"
    f"{(plan_note + thought_note).replace(chr(10), '')}\n\n"
    f"现在是 {curr_date}。请用第三人称写 {p_name} 在 {curr_date} 的状态，"
    f"反映其在 {prev_date} 结束时的想法。"
    f"若有日程信息请尽量具体。\n\n"
    f"格式：\n状态：<新状态>"
  )
  daily_req_prompt = statements.split("[Statements]")[0] if "[Statements]" in statements else ""
  return plan_prompt, thought_prompt, currently_prompt


def daily_req_prompt_zh(iss, curr_date, name):
  return (
    f"{iss}\n"
    f"今天是 {curr_date}。请用中文列出 {name} 今日概要计划"
    f"（含大致时间，如 12:00 吃午饭、19:00–20:00 看电视）。\n\n"
    f"格式（4–6 条，不要超过）：\n"
    f"1. <时间> 起床并完成晨间例行, 2. …"
  )


def append_case_bootstrap_note(scratch) -> str:
  brief = getattr(scratch, "case_public_brief", "") or ""
  if not brief:
    return ""
  plan = scratch.get_str_daily_plan_req() or ""
  note = (
    f"\n【命案背景】\n{brief}\n"
    f"今日活动须贴合案情氛围：居民会在镇上议论命案；"
    f"优先安排去案发相关地点、常聚集的咖啡馆/酒吧/店铺，"
    f"或在日常活动中体现不安与八卦。"
  )
  if plan:
    note += f"\n角色日程要求：{plan}"
  return note + "\n"


def conversation_special_instruction(extra=""):
  """Extra LLM instruction for chat / dialogue generation."""
  if not is_zh():
    return extra or ""
  base = "所有对白与描述必须使用简体中文（人名、地图名可保留英文）。"
  if extra:
    return f"{base} {extra}"
  return base


def append_conversation_footer(prompt, json_output=False):
  if not is_zh():
    return prompt
  footer = CONVERSATION_JSON_ZH_FOOTER if json_output else CONVERSATION_ZH_FOOTER
  return prompt + footer


def npc_chat_context(init_persona, target_persona, initiating=True):
  """Scene context string fed into iterative chat prompts."""
  init_n = init_persona.scratch.name
  tgt_n = target_persona.scratch.name
  init_act = init_persona.scratch.act_description or "日常活动"
  tgt_act = target_persona.scratch.act_description or "日常活动"
  if is_zh():
    ctx = (
      f"{init_n} 当时正在{init_act}，"
      f"看到 {tgt_n} 正在{tgt_act}。\n"
    )
    ctx += (
      f"{init_n} 想和 {tgt_n} 搭话。"
      if initiating else
      f"{init_n} 正在和 {tgt_n} 对话。"
    )
    brief = getattr(init_persona.scratch, "case_public_brief", "") or ""
    hint = getattr(init_persona.scratch, "case_chat_hint", "") or ""
    if brief:
      ctx += f"\n【案件背景】\n{brief}\n"
      if hint:
        ctx += f"{hint}\n"
      ctx += (
        "若自然，请用中文谈论命案、镇上的猜测、昨晚各自在哪；"
        "保持口语化，符合角色身份，勿剧透未公开内幕。\n"
      )
    return ctx
  ctx = (
    f"{init_n} was {init_act} when {init_n} "
    f"saw {tgt_n} in the middle of {tgt_act}.\n"
  )
  ctx += (
    f"{init_n} is thinking of initiating a conversation with {tgt_n}."
    if initiating else
    f"{init_n} is chatting with {tgt_n}."
  )
  return ctx


def conversation_fail_safe_utterance():
  return "你好。" if is_zh() else "..."
