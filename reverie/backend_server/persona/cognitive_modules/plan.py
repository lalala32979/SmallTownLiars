"""
Author: Joon Sung Park (joonspk@stanford.edu)

File: plan.py
Description: This defines the "Plan" module for generative agents. 
"""
import datetime
import math
import random 
import sys
import time
import types
sys.path.append('../../')

from global_methods import *
from persona.prompt_template.run_gpt_prompt import *
from persona.prompt_template import prompt_locale
from persona.cognitive_modules.retrieve import *
from persona.cognitive_modules.converse import *
import runtime_status
import time_policy
from persona.cognitive_modules import action_fastpath

# One label per hour of the day; shared by the hourly-schedule prompts.
HOUR_STR = ["00:00 AM", "01:00 AM", "02:00 AM", "03:00 AM", "04:00 AM", 
            "05:00 AM", "06:00 AM", "07:00 AM", "08:00 AM", "09:00 AM", 
            "10:00 AM", "11:00 AM", "12:00 PM", "01:00 PM", "02:00 PM", 
            "03:00 PM", "04:00 PM", "05:00 PM", "06:00 PM", "07:00 PM",
            "08:00 PM", "09:00 PM", "10:00 PM", "11:00 PM"]

##############################################################################
# Schedule block helpers (shorter blocks → more frequent replanning / movement)
##############################################################################

def _schedule_block_minutes():
  try:
    from utils import bootstrap_schedule_block_min
    return max(5, int(bootstrap_schedule_block_min))
  except ImportError:
    return 15


def _cap_action_duration(minutes):
  try:
    from utils import bootstrap_action_duration_max, fast_bootstrap_action
    if fast_bootstrap_action:
      cap = max(5, int(bootstrap_action_duration_max))
      return max(5, min(int(minutes), cap))
  except ImportError:
    pass
  return int(minutes)


def _expand_hourly_to_blocks(activity, total_minutes=60):
  """Split one hourly activity into several shorter f_daily_schedule entries."""
  block = _schedule_block_minutes()
  blocks = []
  remaining = int(total_minutes)
  part = 0
  while remaining > 0:
    chunk = min(block, remaining)
    if part == 0:
      label = activity
    else:
      label = f"{activity} (part {part + 1})"
    blocks.append([label, chunk])
    remaining -= chunk
    part += 1
  return blocks


def _append_hourly_activity(persona, activity, total_minutes=60):
  """Keep hourly_org at hour granularity; expand fine-grained schedule."""
  persona.scratch.f_daily_schedule_hourly_org += [[activity, total_minutes]]
  for label, dur in _expand_hourly_to_blocks(activity, total_minutes):
    persona.scratch.f_daily_schedule += [[label, dur]]


##############################################################################
# CHAPTER 2: Generate
##############################################################################

def generate_wake_up_hour(persona):
  """
  Generates the time when the persona wakes up. This becomes an integral part
  of our process for generating the persona's daily plan.
  
  Persona state: identity stable set, lifestyle, first_name

  INPUT: 
    persona: The Persona class instance 
  OUTPUT: 
    an integer signifying the persona's wake up hour
  EXAMPLE OUTPUT: 
    8
  """
  if debug: print ("GNS FUNCTION: <generate_wake_up_hour>")
  return int(run_gpt_prompt_wake_up_hour(persona)[0])


def generate_first_daily_plan(persona, wake_up_hour): 
  """
  Generates the daily plan for the persona. 
  Basically the long term planning that spans a day. Returns a list of actions
  that the persona will take today. Usually comes in the following form: 
  'wake up and complete the morning routine at 6:00 am', 
  'eat breakfast at 7:00 am',.. 
  Note that the actions come without a period. 

  Persona state: identity stable set, lifestyle, cur_data_str, first_name

  INPUT: 
    persona: The Persona class instance 
    wake_up_hour: an integer that indicates when the hour the persona wakes up 
                  (e.g., 8)
  OUTPUT: 
    a list of daily actions in broad strokes.
  EXAMPLE OUTPUT: 
    ['wake up and complete the morning routine at 6:00 am', 
     'have breakfast and brush teeth at 6:30 am',
     'work on painting project from 8:00 am to 12:00 pm', 
     'have lunch at 12:00 pm', 
     'take a break and watch TV from 2:00 pm to 4:00 pm', 
     'work on painting project from 4:00 pm to 6:00 pm', 
     'have dinner at 6:00 pm', 'watch TV from 7:00 pm to 8:00 pm']
  """
  if debug: print ("GNS FUNCTION: <generate_first_daily_plan>")
  return run_gpt_prompt_daily_plan(persona, wake_up_hour)[0]


def generate_hourly_schedule(persona, wake_up_hour): 
  """
  Based on the daily req, creates an hourly schedule -- one hour at a time. 
  The form of the action for each of the hour is something like below: 
  "sleeping in her bed"
  
  The output is basically meant to finish the phrase, "x is..."

  Persona state: identity stable set, daily_plan

  INPUT: 
    persona: The Persona class instance 
    persona: Integer form of the wake up hour for the persona.  
  OUTPUT: 
    a list of activities and their duration in minutes: 
  EXAMPLE OUTPUT: 
    [['sleeping', 360], ['waking up and starting her morning routine', 60], 
     ['eating breakfast', 60],..
  """
  if debug: print ("GNS FUNCTION: <generate_hourly_schedule>")

  hour_str = ["00:00 AM", "01:00 AM", "02:00 AM", "03:00 AM", "04:00 AM", 
              "05:00 AM", "06:00 AM", "07:00 AM", "08:00 AM", "09:00 AM", 
              "10:00 AM", "11:00 AM", "12:00 PM", "01:00 PM", "02:00 PM", 
              "03:00 PM", "04:00 PM", "05:00 PM", "06:00 PM", "07:00 PM",
              "08:00 PM", "09:00 PM", "10:00 PM", "11:00 PM"]
  n_m1_activity = []
  diversity_repeat_count = 3
  for i in range(diversity_repeat_count): 
    n_m1_activity_set = set(n_m1_activity)
    if len(n_m1_activity_set) < 5: 
      n_m1_activity = []
      for count, curr_hour_str in enumerate(hour_str): 
        if wake_up_hour > 0: 
          n_m1_activity += ["sleeping"]
          wake_up_hour -= 1
        else: 
          n_m1_activity += [run_gpt_prompt_generate_hourly_schedule(
                          persona, curr_hour_str, n_m1_activity, hour_str)[0]]
  
  # Step 1. Compressing the hourly schedule to the following format: 
  # The integer indicates the number of hours. They should add up to 24. 
  # [['sleeping', 6], ['waking up and starting her morning routine', 1], 
  # ['eating breakfast', 1], ['getting ready for the day', 1], 
  # ['working on her painting', 2], ['taking a break', 1], 
  # ['having lunch', 1], ['working on her painting', 3], 
  # ['taking a break', 2], ['working on her painting', 2], 
  # ['relaxing and watching TV', 1], ['going to bed', 1], ['sleeping', 2]]
  _n_m1_hourly_compressed = []
  prev = None 
  prev_count = 0
  for i in n_m1_activity: 
    if i != prev:
      prev_count = 1 
      _n_m1_hourly_compressed += [[i, prev_count]]
      prev = i
    else: 
      if _n_m1_hourly_compressed: 
        _n_m1_hourly_compressed[-1][1] += 1

  # Step 2. Expand to min scale (from hour scale)
  # [['sleeping', 360], ['waking up and starting her morning routine', 60], 
  # ['eating breakfast', 60],..
  n_m1_hourly_compressed = []
  for task, duration in _n_m1_hourly_compressed: 
    n_m1_hourly_compressed += [[task, duration*60]]

  return n_m1_hourly_compressed


def ensure_hourly_schedule(persona, lookahead_min=180): 
  """
  Lazily extends today's hourly schedule so that it covers the current game
  time plus <lookahead_min> minutes. This replaces the original behavior of
  generating all 24 hours upfront (which required ~16-18 sequential LLM calls
  per persona at simulation start). Each in-game hour now costs a single LLM
  call, issued just-in-time while the simulation is running.

  <f_daily_schedule_hourly_org> stays hour-granular, so summing its durations
  tells us how many minutes of today have been planned so far.

  INPUT: 
    persona: The Persona class instance
    lookahead_min: how far beyond the current game time the schedule must
                   extend. Must be >= 180 so that task decomposition and
                   reaction re-planning (which peek 2 hours ahead) always
                   find their entries.
  """
  covered = 0
  for task, duration in persona.scratch.f_daily_schedule_hourly_org: 
    covered += duration
  if covered >= 1440: 
    return

  elapsed = (persona.scratch.curr_time.hour * 60 
             + persona.scratch.curr_time.minute)
  target = min(1440, elapsed + lookahead_min)

  while covered < target: 
    hour_index = covered // 60
    if time_policy.is_skipped_night_hour(hour_index):
      activity = time_policy.NIGHT_SKIP_ACTIVITY
    else:
      prior_hours = []
      for task, duration in persona.scratch.f_daily_schedule_hourly_org: 
        prior_hours += [task] * (duration // 60)

      activity = run_gpt_prompt_generate_hourly_schedule(
                   persona, HOUR_STR[hour_index], prior_hours, HOUR_STR)[0]
      activity = time_policy.sanitize_activity(activity)
      runtime_status.log_event(
        "INFO", 
        f"{persona.scratch.get_str_firstname()} 计划 "
        f"{hour_index:02d}:00-{(hour_index + 1) % 24:02d}:00: {activity}")

    _append_hourly_activity(persona, activity, 60)
    covered += 60


def generate_task_decomp(persona, task, duration): 
  """
  A few shot decomposition of a task given the task description 

  Persona state: identity stable set, curr_date_str, first_name

  INPUT: 
    persona: The Persona class instance 
    task: the description of the task at hand in str form
          (e.g., "waking up and starting her morning routine")
    duration: an integer that indicates the number of minutes this task is 
              meant to last (e.g., 60)
  OUTPUT: 
    a list of list where the inner list contains the decomposed task 
    description and the number of minutes the task is supposed to last. 
  EXAMPLE OUTPUT: 
    [['going to the bathroom', 5], ['getting dressed', 5], 
     ['eating breakfast', 15], ['checking her email', 5], 
     ['getting her supplies ready for the day', 15], 
     ['starting to work on her painting', 15]] 

  """
  if debug: print ("GNS FUNCTION: <generate_task_decomp>")
  return run_gpt_prompt_task_decomp(persona, task, duration)[0]


def generate_action_sector(act_desp, persona, maze): 
  """TODO 
  Given the persona and the task description, choose the action_sector. 

  Persona state: identity stable set, n-1 day schedule, daily plan

  INPUT: 
    act_desp: description of the new action (e.g., "sleeping")
    persona: The Persona class instance 
  OUTPUT: 
    action_arena (e.g., "bedroom 2")
  EXAMPLE OUTPUT: 
    "bedroom 2"
  """
  if debug: print ("GNS FUNCTION: <generate_action_sector>")
  return run_gpt_prompt_action_sector(act_desp, persona, maze)[0]


def generate_action_arena(act_desp, persona, maze, act_world, act_sector): 
  """TODO 
  Given the persona and the task description, choose the action_arena. 

  Persona state: identity stable set, n-1 day schedule, daily plan

  INPUT: 
    act_desp: description of the new action (e.g., "sleeping")
    persona: The Persona class instance 
  OUTPUT: 
    action_arena (e.g., "bedroom 2")
  EXAMPLE OUTPUT: 
    "bedroom 2"
  """
  if debug: print ("GNS FUNCTION: <generate_action_arena>")
  return run_gpt_prompt_action_arena(act_desp, persona, maze, act_world, act_sector)[0]


def generate_action_game_object(act_desp, act_address, persona, maze):
  """TODO
  Given the action description and the act address (the address where
  we expect the action to task place), choose one of the game objects. 

  Persona state: identity stable set, n-1 day schedule, daily plan

  INPUT: 
    act_desp: the description of the action (e.g., "sleeping")
    act_address: the arena where the action will take place: 
               (e.g., "dolores double studio:double studio:bedroom 2")
    persona: The Persona class instance 
  OUTPUT: 
    act_game_object: 
  EXAMPLE OUTPUT: 
    "bed"
  """
  if debug: print ("GNS FUNCTION: <generate_action_game_object>")
  if not persona.s_mem.get_str_accessible_arena_game_objects(act_address): 
    return "<random>"
  return run_gpt_prompt_action_game_object(act_desp, persona, maze, act_address)[0]


def generate_action_pronunciatio(act_desp, persona): 
  """TODO 
  Given an action description, creates an emoji string description via a few
  shot prompt. 

  Does not really need any information from persona. 

  INPUT: 
    act_desp: the description of the action (e.g., "sleeping")
    persona: The Persona class instance
  OUTPUT: 
    a string of emoji that translates action description.
  EXAMPLE OUTPUT: 
    "🧈🍞"
  """
  if debug: print ("GNS FUNCTION: <generate_action_pronunciatio>")
  try: 
    x = run_gpt_prompt_pronunciatio(act_desp, persona)[0]
  except: 
    x = "🙂"

  if not x: 
    return "🙂"
  return x


def generate_action_event_triple(act_desp, persona): 
  """TODO 

  INPUT: 
    act_desp: the description of the action (e.g., "sleeping")
    persona: The Persona class instance
  OUTPUT: 
    a string of emoji that translates action description.
  EXAMPLE OUTPUT: 
    "🧈🍞"
  """
  if debug: print ("GNS FUNCTION: <generate_action_event_triple>")
  return run_gpt_prompt_event_triple(act_desp, persona)[0]


def generate_act_obj_desc(act_game_object, act_desp, persona): 
  if debug: print ("GNS FUNCTION: <generate_act_obj_desc>")
  return run_gpt_prompt_act_obj_desc(act_game_object, act_desp, persona)[0]


def generate_act_obj_event_triple(act_game_object, act_obj_desc, persona): 
  if debug: print ("GNS FUNCTION: <generate_act_obj_event_triple>")
  return run_gpt_prompt_act_obj_event_triple(act_game_object, act_obj_desc, persona)[0]


def generate_convo(maze, init_persona, target_persona): 
  curr_loc = maze.access_tile(init_persona.scratch.curr_tile)

  # convo = run_gpt_prompt_create_conversation(init_persona, target_persona, curr_loc)[0]
  # convo = agent_chat_v1(maze, init_persona, target_persona)
  convo = agent_chat_v2(maze, init_persona, target_persona)
  all_utt = ""

  for row in convo: 
    speaker = row[0]
    utt = row[1]
    all_utt += f"{speaker}: {utt}\n"

  convo_length = math.ceil(int(len(all_utt)/8) / 30)

  if debug: print ("GNS FUNCTION: <generate_convo>")
  return convo, convo_length


def generate_convo_summary(persona, convo): 
  convo_summary = run_gpt_prompt_summarize_conversation(persona, convo)[0]
  return convo_summary


def generate_decide_to_talk(init_persona, target_persona, retrieved): 
  try:
    x = run_gpt_prompt_decide_to_talk(
      init_persona, target_persona, retrieved)[0]
  except Exception:
    return False
  if debug: print ("GNS FUNCTION: <generate_decide_to_talk>")

  if x == "yes": 
    return True
  return False


def generate_decide_to_react(init_persona, target_persona, retrieved): 
  if debug: print ("GNS FUNCTION: <generate_decide_to_react>")
  return run_gpt_prompt_decide_to_react(init_persona, target_persona, retrieved)[0]


def generate_new_decomp_schedule(persona, inserted_act, inserted_act_dur,  start_hour, end_hour): 
  # Step 1: Setting up the core variables for the function. 
  # <p> is the persona whose schedule we are editing right now. 
  p = persona
  # <today_min_pass> indicates the number of minutes that have passed today. 
  today_min_pass = (int(p.scratch.curr_time.hour) * 60 
                    + int(p.scratch.curr_time.minute) + 1)
  
  # Step 2: We need to create <main_act_dur> and <truncated_act_dur>. 
  # These are basically a sub-component of <f_daily_schedule> of the persona,
  # but focusing on the current decomposition. 
  # Here is an example for <main_act_dur>: 
  # ['wakes up and completes her morning routine (wakes up at 6am)', 5]
  # ['wakes up and completes her morning routine (wakes up at 6am)', 5]
  # ['wakes up and completes her morning routine (uses the restroom)', 5]
  # ['wakes up and completes her morning routine (washes her ...)', 10]
  # ['wakes up and completes her morning routine (makes her bed)', 5]
  # ['wakes up and completes her morning routine (eats breakfast)', 15]
  # ['wakes up and completes her morning routine (gets dressed)', 10]
  # ['wakes up and completes her morning routine (leaves her ...)', 5]
  # ['wakes up and completes her morning routine (starts her ...)', 5]
  # ['preparing for her day (waking up at 6am)', 5]
  # ['preparing for her day (making her bed)', 5]
  # ['preparing for her day (taking a shower)', 15]
  # ['preparing for her day (getting dressed)', 5]
  # ['preparing for her day (eating breakfast)', 10]
  # ['preparing for her day (brushing her teeth)', 5]
  # ['preparing for her day (making coffee)', 5]
  # ['preparing for her day (checking her email)', 5]
  # ['preparing for her day (starting to work on her painting)', 5]
  # 
  # And <truncated_act_dur> concerns only until where an event happens. 
  # ['wakes up and completes her morning routine (wakes up at 6am)', 5]
  # ['wakes up and completes her morning routine (wakes up at 6am)', 2]
  main_act_dur = []
  truncated_act_dur = []
  dur_sum = 0 # duration sum
  count = 0 # enumerate count
  truncated_fin = False 

  print ("DEBUG::: ", persona.scratch.name)
  for act, dur in p.scratch.f_daily_schedule: 
    if (dur_sum >= start_hour * 60) and (dur_sum < end_hour * 60): 
      main_act_dur += [[act, dur]]
      if dur_sum <= today_min_pass:
        truncated_act_dur += [[act, dur]]
      elif dur_sum > today_min_pass and not truncated_fin: 
        # We need to insert that last act, duration list like this one: 
        # e.g., ['wakes up and completes her morning routine (wakes up...)', 2]
        truncated_act_dur += [[p.scratch.f_daily_schedule[count][0], 
                               dur_sum - today_min_pass]] 
        truncated_act_dur[-1][-1] -= (dur_sum - today_min_pass) ######## DEC 7 DEBUG;.. is the +1 the right thing to do??? 
        # truncated_act_dur[-1][-1] -= (dur_sum - today_min_pass + 1) ######## DEC 7 DEBUG;.. is the +1 the right thing to do??? 
        print ("DEBUG::: ", truncated_act_dur)

        # truncated_act_dur[-1][-1] -= (dur_sum - today_min_pass) ######## DEC 7 DEBUG;.. is the +1 the right thing to do??? 
        truncated_fin = True
    dur_sum += dur
    count += 1

  persona_name = persona.name 
  main_act_dur = main_act_dur

  x = truncated_act_dur[-1][0].split("(")[0].strip() + " (on the way to " + truncated_act_dur[-1][0].split("(")[-1][:-1] + ")"
  truncated_act_dur[-1][0] = x 

  if "(" in truncated_act_dur[-1][0]: 
    inserted_act = truncated_act_dur[-1][0].split("(")[0].strip() + " (" + inserted_act + ")"

  # To do inserted_act_dur+1 below is an important decision but I'm not sure
  # if I understand the full extent of its implications. Might want to 
  # revisit. 
  truncated_act_dur += [[inserted_act, inserted_act_dur]]
  start_time_hour = (datetime.datetime(2022, 10, 31, 0, 0) 
                   + datetime.timedelta(hours=start_hour))
  end_time_hour = (datetime.datetime(2022, 10, 31, 0, 0) 
                   + datetime.timedelta(hours=end_hour))

  if debug: print ("GNS FUNCTION: <generate_new_decomp_schedule>")
  return run_gpt_prompt_new_decomp_schedule(persona, 
                                            main_act_dur, 
                                            truncated_act_dur, 
                                            start_time_hour,
                                            end_time_hour,
                                            inserted_act,
                                            inserted_act_dur)[0]


##############################################################################
# CHAPTER 3: Plan
##############################################################################

def revise_identity(persona): 
  p_name = persona.scratch.name

  focal_points = [f"{p_name}'s plan for {persona.scratch.get_str_curr_date_str()}.",
                  f"Important recent events for {p_name}'s life."]
  retrieved = new_retrieve(persona, focal_points)

  statements = "[Statements]\n"
  for key, val in retrieved.items():
    for i in val: 
      statements += f"{i.created.strftime('%A %B %d -- %H:%M %p')}: {i.embedding_key}\n"

  with runtime_status.llm_call_context("revise_identity", persona.scratch.name, "npc"):
    if prompt_locale.is_zh():
      curr_date = persona.scratch.curr_time.strftime("%Y年%m月%d日")
      prev_date = (persona.scratch.curr_time - datetime.timedelta(days=1)).strftime("%Y年%m月%d日")
      plan_prompt = statements + "\n"
      plan_prompt += (
        f"根据以上陈述，{p_name} 在规划 {curr_date} 时需要记住什么？"
        f"若有日程信息请尽量具体（日期、时间、地点）。\n\n"
        f"以 {p_name} 的第一人称用中文回答。"
      )
      thought_prompt = statements + "\n"
      thought_prompt += (
        f"根据以上陈述，如何概括 {p_name} 对近期生活的感受？\n\n"
        f"以 {p_name} 的第一人称用中文回答。"
      )
      plan_note = ChatGPT_single_request(plan_prompt)
      thought_note = ChatGPT_single_request(thought_prompt)
      currently_prompt = (
        f"{p_name} 在 {prev_date} 的状态：\n{persona.scratch.currently}\n\n"
        f"{p_name} 在 {prev_date} 结束时的想法：\n"
        f"{(plan_note + thought_note).replace(chr(10), '')}\n\n"
        f"现在是 {curr_date}。请用第三人称写 {p_name} 在 {curr_date} 的状态，"
        f"反映其在 {prev_date} 结束时的想法。"
        f"若有日程信息请尽量具体。\n\n"
        f"格式：\n状态：<新状态>"
      )
    else:
      plan_prompt = statements + "\n"
      plan_prompt += f"Given the statements above, is there anything that {p_name} should remember as they plan for"
      plan_prompt += f" *{persona.scratch.curr_time.strftime('%A %B %d')}*? "
      plan_prompt += f"If there is any scheduling information, be as specific as possible (include date, time, and location if stated in the statement)\n\n"
      plan_prompt += f"Write the response from {p_name}'s perspective."
      plan_note = ChatGPT_single_request(plan_prompt)

      thought_prompt = statements + "\n"
      thought_prompt += f"Given the statements above, how might we summarize {p_name}'s feelings about their days up to now?\n\n"
      thought_prompt += f"Write the response from {p_name}'s perspective."
      thought_note = ChatGPT_single_request(thought_prompt)

      currently_prompt = f"{p_name}'s status from {(persona.scratch.curr_time - datetime.timedelta(days=1)).strftime('%A %B %d')}:\n"
      currently_prompt += f"{persona.scratch.currently}\n\n"
      currently_prompt += f"{p_name}'s thoughts at the end of {(persona.scratch.curr_time - datetime.timedelta(days=1)).strftime('%A %B %d')}:\n" 
      currently_prompt += (plan_note + thought_note).replace('\n', '') + "\n\n"
      currently_prompt += f"It is now {persona.scratch.curr_time.strftime('%A %B %d')}. Given the above, write {p_name}'s status for {persona.scratch.curr_time.strftime('%A %B %d')} that reflects {p_name}'s thoughts at the end of {(persona.scratch.curr_time - datetime.timedelta(days=1)).strftime('%A %B %d')}. Write this in third-person talking about {p_name}."
      currently_prompt += f"If there is any scheduling information, be as specific as possible (include date, time, and location if stated in the statement).\n\n"
      currently_prompt += "Follow this format below:\nStatus: <new status>"
    new_currently = ChatGPT_single_request(currently_prompt)

  persona.scratch.currently = new_currently

  if prompt_locale.is_zh():
    daily_req_prompt = prompt_locale.daily_req_prompt_zh(
      persona.scratch.get_str_iss(),
      persona.scratch.curr_time.strftime("%Y年%m月%d日"),
      persona.scratch.name)
  else:
    daily_req_prompt = persona.scratch.get_str_iss() + "\n"
    daily_req_prompt += f"Today is {persona.scratch.curr_time.strftime('%A %B %d')}. Here is {persona.scratch.name}'s plan today in broad-strokes (with the time of the day. e.g., have a lunch at 12:00 pm, watch TV from 7 to 8 pm).\n\n"
    daily_req_prompt += f"Follow this format (the list should have 4~6 items but no more):\n"
    daily_req_prompt += f"1. wake up and complete the morning routine at <time>, 2. ..."

  with runtime_status.llm_call_context("daily_plan", persona.scratch.name, "npc"):
    new_daily_req = ChatGPT_single_request(daily_req_prompt)
  new_daily_req = new_daily_req.replace('\n', ' ')
  print ("WE ARE HERE!!!", new_daily_req)
  persona.scratch.daily_plan_req = new_daily_req


def _apply_bootstrap_schedule(persona, data, maze=None, lookahead_min=180):
  """
  Applies the one-shot bootstrap JSON to scratch schedule fields.
  Returns wake_up_hour for logging.
  """
  try:
    from utils import day_start_hour
  except ImportError:
    day_start_hour = 8
  wake_up_hour = day_start_hour if time_policy.night_skip_enabled else int(
    data.get("wake_up_hour", 8))
  wake_up_hour = max(day_start_hour, min(11, wake_up_hour))

  daily_req = data.get("daily_req", [])
  if not daily_req:
    daily_req = ([f"wake up and complete the morning routine at "
                  f"{wake_up_hour}:00 am"])
  daily_req = [time_policy.sanitize_activity(str(i)) for i in daily_req]
  persona.scratch.daily_req = daily_req

  elapsed = (persona.scratch.curr_time.hour * 60
             + persona.scratch.curr_time.minute)
  target_min = min(1440, elapsed + lookahead_min)
  target_hours = max(1, (target_min + 59) // 60)

  hourly = [time_policy.sanitize_activity(str(h))
            for h in data.get("hourly", []) if str(h).strip()]
  need_hours = max(1, target_hours - day_start_hour)
  while len(hourly) < need_hours:
    hourly.append("free time")
  hourly = hourly[:need_hours]
  if not hourly:
    hourly = ["completing morning routine"]

  persona.scratch.f_daily_schedule = []
  persona.scratch.f_daily_schedule_hourly_org = []
  time_policy.prepend_night_schedule_blocks(
    persona.scratch.f_daily_schedule_hourly_org,
    persona.scratch.f_daily_schedule)
  for act in hourly:
    _append_hourly_activity(persona, act, 60)

  _ensure_daytime_schedule_block(persona)
  _cache_bootstrap_action(persona, maze, data)

  return wake_up_hour


def _bootstrap_fail_safe_data(persona):
  try:
    from utils import day_start_hour
  except ImportError:
    day_start_hour = 8
  if prompt_locale.is_zh():
    return {
      "wake_up_hour": day_start_hour,
      "daily_req": [
        f"早上 {day_start_hour}:00 起床并完成晨间例行",
        "下午工作",
        "晚上放松",
      ],
      "hourly": [
        "完成晨间例行",
        "处理日常事务",
        "短暂休息",
      ],
      "sector": "",
      "arena": "",
      "game_object": "",
    }
  return {
    "wake_up_hour": day_start_hour,
    "daily_req": [
      f"wake up and complete the morning routine at {day_start_hour}:00 am",
      "work through the afternoon",
      "relax in the evening",
    ],
    "hourly": [
      "completing morning routine",
      "working on daily tasks",
      "taking a break",
    ],
    "sector": "",
    "arena": "",
    "game_object": "",
  }


def _schedule_entry_at(persona, index):
  sched = persona.scratch.f_daily_schedule
  block = _schedule_block_minutes()
  fallback = ("completing morning routine", block)
  if not sched:
    return fallback
  if index >= len(sched):
    index = len(sched) - 1
  if index < 0:
    index = 0
  entry = sched[index]
  if (not entry or not isinstance(entry, (list, tuple))
      or len(entry) < 2):
    return fallback
  return entry[0], entry[1]


def _ensure_daytime_schedule_block(persona):
  """Guarantee at least one real activity block exists after night placeholders."""
  try:
    from utils import day_start_hour
  except ImportError:
    day_start_hour = 8
  elapsed = (persona.scratch.curr_time.hour * 60
             + persona.scratch.curr_time.minute)
  covered = sum(d for _, d in persona.scratch.f_daily_schedule)
  if covered <= elapsed:
    act = "completing morning routine"
    block = _schedule_block_minutes()
    persona.scratch.f_daily_schedule_hourly_org.append([act, block])
    persona.scratch.f_daily_schedule.append([act, block])


def _cache_bootstrap_action(persona, maze, data):
  persona._bootstrap_first_action = None
  try:
    from utils import fast_bootstrap_action
    if not fast_bootstrap_action or maze is None:
      return
  except ImportError:
    if maze is None:
      return
  try:
    sector = str(data.get("sector", "") or "").strip()
    arena = str(data.get("arena", "") or "").strip()
    game_object = str(data.get("game_object", "") or "").strip()
    if sector and arena:
      sector, arena, game_object = action_fastpath.resolve_action_location(
        persona, maze, sector, arena, game_object)
    else:
      sector, arena, game_object = action_fastpath.default_home_location(
        persona, maze)
    persona._bootstrap_first_action = {
      "sector": sector,
      "arena": arena,
      "game_object": game_object,
    }
  except Exception as exc:
    runtime_status.log_event(
      "WARN",
      f"{persona.scratch.get_str_firstname()} 地点回退默认住所：{exc}")
    try:
      sector, arena, game_object = action_fastpath.default_home_location(
        persona, maze)
      persona._bootstrap_first_action = {
        "sector": sector,
        "arena": arena,
        "game_object": game_object,
      }
    except Exception:
      persona._bootstrap_first_action = None


def _use_bootstrap_action_cache(persona):
  try:
    from utils import fast_bootstrap_action
    if not fast_bootstrap_action:
      return None
  except ImportError:
    return None
  cached = getattr(persona, "_bootstrap_first_action", None)
  if not cached:
    return None
  return cached


def _clear_bootstrap_action_cache(persona):
  if hasattr(persona, "_bootstrap_first_action"):
    persona._bootstrap_first_action = None


def _should_skip_bootstrap_decomp():
  try:
    from utils import bootstrap_skip_task_decomp
    return bootstrap_skip_task_decomp
  except ImportError:
    return False


def _use_bootstrap_heuristics():
  try:
    from utils import bootstrap_use_action_heuristics
    return bootstrap_use_action_heuristics
  except ImportError:
    return False


def _record_daily_plan_thought(persona):
  from persona.prompt_template.gpt_structure import get_embedding

  thought = (
    f"This is {persona.scratch.name}'s plan for "
    f"{persona.scratch.curr_time.strftime('%A %B %d')}:")
  for i in persona.scratch.daily_req:
    thought += f" {i},"
  thought = thought[:-1] + "."
  created = persona.scratch.curr_time
  expiration = persona.scratch.curr_time + datetime.timedelta(days=30)
  s, p, o = (
    persona.scratch.name,
    "plan",
    persona.scratch.curr_time.strftime("%A %B %d"),
  )
  keywords = set(["plan"])
  thought_poignancy = 5
  thought_embedding_pair = (thought, get_embedding(thought))
  persona.a_mem.add_thought(
    created, expiration, s, p, o,
    thought, keywords, thought_poignancy,
    thought_embedding_pair, None)


def _fast_fallback_bootstrap_all(rs):
  """Instant local schedules — no bootstrap LLM at detective boot."""
  import runtime_status

  maze = getattr(rs, "maze", None)
  if maze is None:
    raise ValueError("prebootstrap requires rs.maze")

  gt = rs.curr_time
  runtime_status.log_event("INFO", "快速启动：使用本地日程模板（跳过 bootstrap LLM）")

  for name, persona in rs.personas.items():
    tile = getattr(rs, "personas_tile", {}).get(name)
    if tile:
      persona.scratch.curr_tile = tile
    if persona.scratch.curr_time is None:
      persona.scratch.curr_time = gt

    runtime_status.init_persona_started(name)
    if getattr(persona.scratch, "cognitive_tier", "core") == "simplified":
      persona.scratch.bootstrap_done = True
      runtime_status.init_persona_done(name)
      continue

    data = _bootstrap_fail_safe_data(persona)
    _apply_bootstrap_schedule(persona, data, maze=maze)
    persona.scratch.bootstrap_done = True
    runtime_status.init_persona_done(name)

  runtime_status.finish_init("剧本与居民日程已就绪，可以开始查案")


def prebootstrap_personas_at_case_boot(rs, fast=False):
  """
  Generate executable daily schedules during STL boot so NPC loops do not
  repeat bootstrap LLM calls on first move.
  """
  import runtime_status
  if fast:
    return _fast_fallback_bootstrap_all(rs)

  from persona.prompt_template.run_gpt_prompt import run_gpt_prompt_bootstrap_daily_plan

  maze = getattr(rs, "maze", None)
  if maze is None:
    raise ValueError("prebootstrap requires rs.maze")

  gt = rs.curr_time
  runtime_status.log_event("INFO", "案件注入完成，正在为居民生成可执行日程…")

  for name, persona in rs.personas.items():
    tile = getattr(rs, "personas_tile", {}).get(name)
    if tile:
      persona.scratch.curr_tile = tile
    if persona.scratch.curr_time is None:
      persona.scratch.curr_time = gt

    runtime_status.init_persona_started(name)
    tier = getattr(persona.scratch, "cognitive_tier", "core")

    if tier == "simplified":
      persona.scratch.bootstrap_done = True
      runtime_status.init_persona_done(name)
      continue

    try:
      data = run_gpt_prompt_bootstrap_daily_plan(persona, maze=maze)[0]
      wake = _apply_bootstrap_schedule(persona, data, maze=maze)
      persona.scratch.bootstrap_done = True
      _record_daily_plan_thought(persona)
      runtime_status.log_event(
        "INFO",
        f"{persona.scratch.get_str_firstname()} 日程就绪"
        f"（{wake} 点起床，开局预生成）")
    except Exception as exc:
      _apply_bootstrap_schedule(
        persona, _bootstrap_fail_safe_data(persona), maze=maze)
      persona.scratch.bootstrap_done = True
      _record_daily_plan_thought(persona)
      runtime_status.log_event(
        "WARN",
        f"{persona.scratch.get_str_firstname()} 日程 LLM 失败，使用本地回退：{exc}")
    runtime_status.init_persona_done(name)

  runtime_status.finish_init("剧本与居民日程已就绪，可以开始查案")


def _long_term_planning(persona, new_day, maze=None): 
  """
  Formulates the persona's daily long-term plan if it is the start of a new 
  day. This basically has two components: first, we create the wake-up hour, 
  and second, we create the hourly schedule based on it. 
  INPUT
    new_day: Indicates whether the current time signals a "First day",
             "New day", or False (for neither). This is important because we
             create the personas' long term planning on the new day. 
  """
  runtime_status.log_event(
    "INFO", f"开始生成 {persona.scratch.get_str_firstname()} 的今日计划 ...")

  if new_day == "First day" and getattr(persona.scratch, "bootstrap_done", False):
    runtime_status.log_event(
      "INFO",
      f"{persona.scratch.get_str_firstname()} 使用开局预生成日程")
    return

  use_bootstrap = False
  try:
    from utils import bootstrap_daily_plan
    use_bootstrap = bootstrap_daily_plan
  except ImportError:
    pass

  if new_day == "First day" and use_bootstrap:
    try:
      data = run_gpt_prompt_bootstrap_daily_plan(persona, maze=maze)[0]
      wake_up_hour = _apply_bootstrap_schedule(persona, data, maze=maze)
    except Exception as exc:
      runtime_status.log_event(
        "WARN",
        f"{persona.scratch.get_str_firstname()} LLM 计划失败，使用本地回退：{exc}")
      wake_up_hour = _apply_bootstrap_schedule(
        persona, _bootstrap_fail_safe_data(persona), maze=maze)
    runtime_status.log_event(
      "INFO",
      f"{persona.scratch.get_str_firstname()} 计划就绪"
      f"（一次性生成，{wake_up_hour} 点起床，"
      f"已规划 {len(persona.scratch.f_daily_schedule_hourly_org)} 小时）")
  else:
    if time_policy.night_skip_enabled:
      wake_up_hour = time_policy.day_start_hour
    else:
      wake_up_hour = generate_wake_up_hour(persona)

    if new_day == "First day": 
      persona.scratch.daily_req = generate_first_daily_plan(persona, 
                                                            wake_up_hour)
    elif new_day == "New day":
      revise_identity(persona)
      persona.scratch.daily_req = persona.scratch.daily_req

    persona.scratch.f_daily_schedule = []
    persona.scratch.f_daily_schedule_hourly_org = []
    if time_policy.night_skip_enabled:
      time_policy.prepend_night_schedule_blocks(
        persona.scratch.f_daily_schedule_hourly_org,
        persona.scratch.f_daily_schedule)
    elif wake_up_hour > 0: 
      persona.scratch.f_daily_schedule = [["sleeping", wake_up_hour * 60]]
      persona.scratch.f_daily_schedule_hourly_org = [["sleeping", 
                                                      wake_up_hour * 60]]
    ensure_hourly_schedule(persona)

    runtime_status.log_event(
      "INFO", 
      f"{persona.scratch.get_str_firstname()} 的今日计划就绪"
      f"（{wake_up_hour} 点起床，后续日程边玩边生成）")

  _record_daily_plan_thought(persona)


def _determine_action(persona, maze): 
  """
  Creates the next action sequence for the persona. 
  The main goal of this function is to run "add_new_action" on the persona's 
  scratch space, which sets up all the action related variables for the next 
  action. 
  As a part of this, the persona may need to decompose its hourly schedule as 
  needed.   
  INPUT
    persona: Current <Persona> instance whose action we are determining. 
    maze: Current <Maze> instance. 
  """
  def determine_decomp(act_desp, act_dura):
    """
    Given an action description and its duration, we determine whether we need
    to decompose it. If the action is about the agent sleeping, we generally
    do not want to decompose it, so that's what we catch here. 

    INPUT: 
      act_desp: the description of the action (e.g., "sleeping")
      act_dura: the duration of the action in minutes. 
    OUTPUT: 
      a boolean. True if we need to decompose, False otherwise. 
    """
    if "sleep" not in act_desp and "bed" not in act_desp: 
      return True
    if time_policy.night_skip_enabled:
      return True
    elif "sleeping" in act_desp or "asleep" in act_desp or "in bed" in act_desp:
      return False
    elif "sleep" in act_desp or "bed" in act_desp: 
      if act_dura > 60: 
        return False
    return True

  # The goal of this function is to get us the action associated with 
  # <curr_index>. As a part of this, we may need to decompose some large 
  # chunk actions. 
  # Importantly, we try to decompose at least two hours worth of schedule at
  # any given point. 
  curr_index = persona.scratch.get_f_daily_schedule_index()
  curr_index_60 = persona.scratch.get_f_daily_schedule_index(advance=60)
  bootstrap_loc = _use_bootstrap_action_cache(persona)
  skip_decomp = bootstrap_loc and _should_skip_bootstrap_decomp()
  use_heuristics = bootstrap_loc and _use_bootstrap_heuristics()

  # * Decompose * 
  # During the first hour of the day, we need to decompose two hours 
  # sequence. We do that here. 
  if not skip_decomp and curr_index == 0:
    # This portion is invoked if it is the first hour of the day. 
    act_desp, act_dura = _schedule_entry_at(persona, curr_index)
    if act_dura >= 60: 
      # We decompose if the next action is longer than an hour, and fits the
      # criteria described in determine_decomp.
      if determine_decomp(act_desp, act_dura): 
        persona.scratch.f_daily_schedule[curr_index:curr_index+1] = (
                            generate_task_decomp(persona, act_desp, act_dura))
    if curr_index_60 + 1 < len(persona.scratch.f_daily_schedule):
      act_desp, act_dura = _schedule_entry_at(persona, curr_index_60 + 1)
      if act_dura >= 60: 
        if determine_decomp(act_desp, act_dura): 
          persona.scratch.f_daily_schedule[curr_index_60+1:curr_index_60+2] = (
                            generate_task_decomp(persona, act_desp, act_dura))

  if not skip_decomp and curr_index_60 < len(persona.scratch.f_daily_schedule):
    # If it is not the first hour of the day, this is always invoked (it is
    # also invoked during the first hour of the day -- to double up so we can
    # decompose two hours in one go). Of course, we need to have something to
    # decompose as well, so we check for that too. 
    if persona.scratch.curr_time.hour < 23:
      # And we don't want to decompose after 11 pm. 
      act_desp, act_dura = _schedule_entry_at(persona, curr_index_60)
      if act_dura >= 60: 
        if determine_decomp(act_desp, act_dura): 
          persona.scratch.f_daily_schedule[curr_index_60:curr_index_60+1] = (
                              generate_task_decomp(persona, act_desp, act_dura))
  # * End of Decompose * 

  # Generate an <Action> instance from the action description and duration. By
  # this point, we assume that all the relevant actions are decomposed and 
  # ready in f_daily_schedule. 
  print ("DEBUG LJSDLFSKJF")
  for i in persona.scratch.f_daily_schedule: print (i)
  print (curr_index)
  print (len(persona.scratch.f_daily_schedule))
  print (persona.scratch.name)
  print ("------")

  # 1440
  # With the lazy hourly schedule, f_daily_schedule intentionally covers less
  # than 24 hours until the day has been fully generated. Only pad the tail
  # with sleeping once the hourly schedule itself is complete (otherwise the
  # pad would collide with hours that are generated later).
  hourly_covered = 0
  for i in persona.scratch.f_daily_schedule_hourly_org: 
    hourly_covered += i[1]

  if hourly_covered >= 1440: 
    x_emergency = 0
    for i in persona.scratch.f_daily_schedule: 
      x_emergency += i[1]
    # print ("x_emergency", x_emergency)

    if 1440 - x_emergency > 0: 
      print ("x_emergency__AAA", x_emergency)
      tail_act = ("wrapping up the day"
                  if time_policy.night_skip_enabled else "sleeping")
      persona.scratch.f_daily_schedule += [[tail_act, 1440 - x_emergency]]
  

  act_desp, act_dura = _schedule_entry_at(persona, curr_index)
  act_dura = _cap_action_duration(act_dura)
  act_desp = time_policy.sanitize_activity(act_desp)
  if (time_policy.night_skip_enabled
      and act_desp == time_policy.NIGHT_SKIP_ACTIVITY):
    act_desp = "completing morning routine"



  # Finding the target location of the action and creating action-related
  # variables.
  act_world = action_fastpath.safe_access_tile(persona, maze)["world"]
  if bootstrap_loc:
    act_sector = bootstrap_loc["sector"]
    act_arena = bootstrap_loc["arena"]
    act_address = f"{act_world}:{act_sector}:{act_arena}"
    act_game_object = bootstrap_loc["game_object"]
    new_address = f"{act_world}:{act_sector}:{act_arena}:{act_game_object}"
    _clear_bootstrap_action_cache(persona)
  else:
    act_sector = generate_action_sector(act_desp, persona, maze)
    act_arena = generate_action_arena(act_desp, persona, maze, act_world, act_sector)
    act_address = f"{act_world}:{act_sector}:{act_arena}"
    act_game_object = generate_action_game_object(act_desp, act_address,
                                                  persona, maze)
    new_address = f"{act_world}:{act_sector}:{act_arena}:{act_game_object}"

  if use_heuristics:
    act_pron = action_fastpath.heuristic_pronunciatio(act_desp)
    act_event = action_fastpath.heuristic_event_triple(act_desp, persona)
    act_obj_desp = action_fastpath.heuristic_act_obj_desc(
      act_game_object, act_desp, persona)
    act_obj_pron = action_fastpath.heuristic_pronunciatio(act_obj_desp)
    act_obj_event = action_fastpath.heuristic_act_obj_event_triple(
      act_game_object, act_obj_desp, persona)
  else:
    act_pron = generate_action_pronunciatio(act_desp, persona)
    act_event = generate_action_event_triple(act_desp, persona)
    act_obj_desp = generate_act_obj_desc(act_game_object, act_desp, persona)
    act_obj_pron = generate_action_pronunciatio(act_obj_desp, persona)
    act_obj_event = generate_act_obj_event_triple(act_game_object, 
                                                  act_obj_desp, persona)

  # Adding the action to persona's queue. 
  persona.scratch.add_new_action(new_address, 
                                 int(act_dura), 
                                 act_desp, 
                                 act_pron, 
                                 act_event,
                                 None,
                                 None,
                                 None,
                                 None,
                                 act_obj_desp, 
                                 act_obj_pron, 
                                 act_obj_event)


def _tile_manhattan(t1, t2):
  if not t1 or not t2:
    return 999
  return abs(int(t1[0]) - int(t2[0])) + abs(int(t1[1]) - int(t2[1]))


def _latest_event_for_subject(a_mem, subject):
  for node in a_mem.seq_event:
    if node.subject == subject:
      return node
  return None


def _synthetic_persona_event(target_name, target, maze_event):
  """Minimal event node for social react when a_mem has no prior sighting."""
  s = maze_event[0]
  p = maze_event[1] if len(maze_event) > 1 and maze_event[1] else "is"
  o = maze_event[2] if len(maze_event) > 2 and maze_event[2] else None
  if len(maze_event) > 3 and maze_event[3]:
    desc = maze_event[3]
  else:
    act = target.scratch.act_description or "日常活动"
    desc = f"{target_name} is {act}"
  return types.SimpleNamespace(
    subject=s, predicate=p, object=o, description=desc)


def _nearby_talk_chance(tile_dist):
  try:
    from utils import social_adjacent_talk_chance, social_talk_max_tiles
  except ImportError:
    social_adjacent_talk_chance = 0.45
    social_talk_max_tiles = 3
  if tile_dist <= 0:
    return min(0.75, social_adjacent_talk_chance + 0.15)
  if tile_dist == 1:
    return social_adjacent_talk_chance
  if tile_dist == 2:
    return max(0.2, social_adjacent_talk_chance - 0.1)
  if tile_dist <= social_talk_max_tiles:
    return max(0.12, social_adjacent_talk_chance - 0.25)
  return 0.0


def _supplement_nearby_social_retrieved(persona, maze, personas, retrieved):
  """
  Re-surface nearby residents for social reactions when perceive() skipped them
  because their action unchanged (retention dedup). Without this, chat never
  retriggers in live mode after the first sighting.
  """
  if retrieved is None:
    retrieved = {}
  try:
    from utils import social_talk_max_tiles
  except ImportError:
    social_talk_max_tiles = 3

  curr_tile = persona.scratch.curr_tile
  if not curr_tile:
    return retrieved

  try:
    curr_arena = maze.get_tile_path(curr_tile, "arena")
  except Exception:
    return retrieved

  seen = set()
  for rel in retrieved.values():
    ce = rel.get("curr_event")
    if ce and ce.subject:
      seen.add(ce.subject)

  for tile in maze.get_nearby_tiles(curr_tile, persona.scratch.vision_r):
    try:
      if maze.get_tile_path(tile, "arena") != curr_arena:
        continue
    except Exception:
      continue
    if _tile_manhattan(tile, curr_tile) > social_talk_max_tiles:
      continue

    tile_details = maze.access_tile(tile)
    for event in list(tile_details.get("events") or []):
      if len(event) < 3:
        continue
      s, p, o = event[0], event[1], event[2]
      if not s or ":" in str(s) or s == persona.name:
        continue
      if s not in personas or s in seen:
        continue

      target = personas[s]
      tile_dist = _tile_manhattan(tile, curr_tile)
      if tile_dist > social_talk_max_tiles:
        continue

      curr_event = _latest_event_for_subject(persona.a_mem, s)
      if not curr_event:
        curr_event = _synthetic_persona_event(s, target, event)
      desc_key = curr_event.description
      if desc_key in retrieved:
        seen.add(s)
        continue

      pred = p or getattr(curr_event, "predicate", None) or "is"
      obj = o or getattr(curr_event, "object", None) or target.scratch.act_description
      retrieved[desc_key] = {
        "curr_event": curr_event,
        "events": list(persona.a_mem.retrieve_relevant_events(s, pred, obj)),
        "thoughts": list(persona.a_mem.retrieve_relevant_thoughts(s, pred, obj)),
      }
      seen.add(s)

  return retrieved


def _choose_retrieved(persona, retrieved): 
  """
  Retrieved elements have multiple core "curr_events". We need to choose one
  event to which we are going to react to. We pick that event here. 
  INPUT
    persona: Current <Persona> instance whose action we are determining. 
    retrieved: A dictionary of <ConceptNode> that were retrieved from the 
               the persona's associative memory. This dictionary takes the
               following form: 
               dictionary[event.description] = 
                 {["curr_event"] = <ConceptNode>, 
                  ["events"] = [<ConceptNode>, ...], 
                  ["thoughts"] = [<ConceptNode>, ...] }
  """
  # Once we are done with the reflection, we might want to build a more  
  # complex structure here.
  
  # We do not want to take self events... for now 
  copy_retrieved = retrieved.copy()
  for event_desc, rel_ctx in copy_retrieved.items(): 
    curr_event = rel_ctx["curr_event"]
    if curr_event.subject == persona.name: 
      del retrieved[event_desc]

  # Always choose persona first.
  priority = []
  for event_desc, rel_ctx in retrieved.items(): 
    curr_event = rel_ctx["curr_event"]
    if (":" not in curr_event.subject 
        and curr_event.subject != persona.name): 
      priority += [rel_ctx]
  if priority: 
    return random.choice(priority)

  # Skip idle. 
  for event_desc, rel_ctx in retrieved.items(): 
    curr_event = rel_ctx["curr_event"]
    if "is idle" not in event_desc: 
      priority += [rel_ctx]
  if priority: 
    return random.choice(priority)
  return None


def _should_react(persona, retrieved, personas): 
  """
  Determines what form of reaction the persona should exihibit given the 
  retrieved values. 
  INPUT
    persona: Current <Persona> instance whose action we are determining. 
    retrieved: A dictionary of <ConceptNode> that were retrieved from the 
               the persona's associative memory. This dictionary takes the
               following form: 
               dictionary[event.description] = 
                 {["curr_event"] = <ConceptNode>, 
                  ["events"] = [<ConceptNode>, ...], 
                  ["thoughts"] = [<ConceptNode>, ...] }
    personas: A dictionary that contains all persona names as keys, and the 
              <Persona> instance as values. 
  """
  def lets_talk(init_persona, target_persona, retrieved):
    if (not target_persona.scratch.act_address 
        or not target_persona.scratch.act_description
        or not init_persona.scratch.act_address
        or not init_persona.scratch.act_description): 
      return False

    if ("sleeping" in target_persona.scratch.act_description 
        or "sleeping" in init_persona.scratch.act_description): 
      return False

    if init_persona.scratch.curr_time.hour == 23: 
      return False

    if "<waiting>" in target_persona.scratch.act_address: 
      return False

    if (target_persona.scratch.chatting_with 
      or init_persona.scratch.chatting_with): 
      return False

    if (target_persona.name in init_persona.scratch.chatting_with_buffer): 
      if init_persona.scratch.chatting_with_buffer[target_persona.name] > 0: 
        return False

    try:
      from utils import social_talk_max_tiles, llm_configured
    except ImportError:
      social_talk_max_tiles = 3
      llm_configured = lambda: True

    t_dist = _tile_manhattan(
      init_persona.scratch.curr_tile, target_persona.scratch.curr_tile)

    chance = _nearby_talk_chance(t_dist)
    if chance > 0 and random.random() < chance:
      return True

    if not llm_configured() and t_dist <= social_talk_max_tiles:
      return True

    if generate_decide_to_talk(init_persona, target_persona, retrieved): 

      return True

    return False

  def lets_react(init_persona, target_persona, retrieved): 
    if (not target_persona.scratch.act_address 
        or not target_persona.scratch.act_description
        or not init_persona.scratch.act_address
        or not init_persona.scratch.act_description): 
      return False

    if ("sleeping" in target_persona.scratch.act_description 
        or "sleeping" in init_persona.scratch.act_description): 
      return False

    # return False
    if init_persona.scratch.curr_time.hour == 23: 
      return False

    if "waiting" in target_persona.scratch.act_description: 
      return False
    if init_persona.scratch.planned_path == []:
      return False

    if (init_persona.scratch.act_address 
        != target_persona.scratch.act_address): 
      return False

    react_mode = generate_decide_to_react(init_persona, 
                                          target_persona, retrieved)

    if react_mode == "1": 
      wait_until = ((target_persona.scratch.act_start_time 
        + datetime.timedelta(minutes=target_persona.scratch.act_duration - 1))
        .strftime("%B %d, %Y, %H:%M:%S"))
      return f"wait: {wait_until}"
    elif react_mode == "2":
      return False
      return "do other things"
    else:
      return False #"keep" 

  # If the persona is chatting right now, default to no reaction 
  if persona.scratch.chatting_with: 
    return False
  if "<waiting>" in persona.scratch.act_address: 
    return False

  # Recall that retrieved takes the following form: 
  # dictionary {["curr_event"] = <ConceptNode>, 
  #             ["events"] = [<ConceptNode>, ...], 
  #             ["thoughts"] = [<ConceptNode>, ...]}
  curr_event = retrieved["curr_event"]

  if ":" not in curr_event.subject: 
    # this is a persona event. 
    if lets_talk(persona, personas[curr_event.subject], retrieved):
      return f"chat with {curr_event.subject}"
    react_mode = lets_react(persona, personas[curr_event.subject], 
                            retrieved)
    return react_mode
  return False


def _create_react(persona, inserted_act, inserted_act_dur,
                  act_address, act_event, chatting_with, chat, chatting_with_buffer,
                  chatting_end_time, 
                  act_pronunciatio, act_obj_description, act_obj_pronunciatio, 
                  act_obj_event, act_start_time=None): 
  p = persona 

  min_sum = 0
  for i in range (p.scratch.get_f_daily_schedule_hourly_org_index()): 
    min_sum += p.scratch.f_daily_schedule_hourly_org[i][1]
  start_hour = int (min_sum/60)

  if (p.scratch.f_daily_schedule_hourly_org[p.scratch.get_f_daily_schedule_hourly_org_index()][1] >= 120):
    end_hour = start_hour + p.scratch.f_daily_schedule_hourly_org[p.scratch.get_f_daily_schedule_hourly_org_index()][1]/60

  elif (p.scratch.f_daily_schedule_hourly_org[p.scratch.get_f_daily_schedule_hourly_org_index()][1] + 
      p.scratch.f_daily_schedule_hourly_org[p.scratch.get_f_daily_schedule_hourly_org_index()+1][1]): 
    end_hour = start_hour + ((p.scratch.f_daily_schedule_hourly_org[p.scratch.get_f_daily_schedule_hourly_org_index()][1] + 
              p.scratch.f_daily_schedule_hourly_org[p.scratch.get_f_daily_schedule_hourly_org_index()+1][1])/60)

  else: 
    end_hour = start_hour + 2
  end_hour = int(end_hour)

  dur_sum = 0
  count = 0 
  start_index = None
  end_index = None
  for act, dur in p.scratch.f_daily_schedule: 
    if dur_sum >= start_hour * 60 and start_index == None:
      start_index = count
    if dur_sum >= end_hour * 60 and end_index == None: 
      end_index = count
    dur_sum += dur
    count += 1

  ret = generate_new_decomp_schedule(p, inserted_act, inserted_act_dur, 
                                       start_hour, end_hour)
  p.scratch.f_daily_schedule[start_index:end_index] = ret
  p.scratch.add_new_action(act_address,
                           inserted_act_dur,
                           inserted_act,
                           act_pronunciatio,
                           act_event,
                           chatting_with,
                           chat,
                           chatting_with_buffer,
                           chatting_end_time,
                           act_obj_description,
                           act_obj_pronunciatio,
                           act_obj_event,
                           act_start_time)


def _chat_react(maze, persona, focused_event, reaction_mode, personas):
  # There are two personas -- the persona who is initiating the conversation
  # and the persona who is the target. We get the persona instances here. 
  init_persona = persona
  target_persona = personas[reaction_mode[9:].strip()]
  curr_personas = [init_persona, target_persona]

  runtime_status.log_event(
    "INFO", f"{init_persona.name} 与 {target_persona.name} 开始交谈")

  # Actually creating the conversation here. 
  convo, duration_min = generate_convo(maze, init_persona, target_persona)
  convo_summary = generate_convo_summary(init_persona, convo)
  inserted_act = convo_summary
  inserted_act_dur = duration_min

  act_start_time = target_persona.scratch.act_start_time

  curr_time = target_persona.scratch.curr_time
  if curr_time.second != 0: 
    temp_curr_time = curr_time + datetime.timedelta(seconds=60 - curr_time.second)
    chatting_end_time = temp_curr_time + datetime.timedelta(minutes=inserted_act_dur)
  else: 
    chatting_end_time = curr_time + datetime.timedelta(minutes=inserted_act_dur)

  for role, p in [("init", init_persona), ("target", target_persona)]: 
    try:
      from utils import social_chat_cooldown_ticks
      chat_cooldown = social_chat_cooldown_ticks
    except ImportError:
      chat_cooldown = 80
    if role == "init": 
      act_address = f"<persona> {target_persona.name}"
      act_event = (p.name, "chat with", target_persona.name)
      chatting_with = target_persona.name
      chatting_with_buffer = {}
      chatting_with_buffer[target_persona.name] = chat_cooldown
    elif role == "target": 
      act_address = f"<persona> {init_persona.name}"
      act_event = (p.name, "chat with", init_persona.name)
      chatting_with = init_persona.name
      chatting_with_buffer = {}
      chatting_with_buffer[init_persona.name] = chat_cooldown

    act_pronunciatio = "💬" 
    act_obj_description = None
    act_obj_pronunciatio = None
    act_obj_event = (None, None, None)

    _create_react(p, inserted_act, inserted_act_dur,
      act_address, act_event, chatting_with, convo, chatting_with_buffer, chatting_end_time,
      act_pronunciatio, act_obj_description, act_obj_pronunciatio, 
      act_obj_event, act_start_time)


def _wait_react(persona, reaction_mode): 
  p = persona

  inserted_act = f'waiting to start {p.scratch.act_description.split("(")[-1][:-1]}'
  end_time = datetime.datetime.strptime(reaction_mode[6:].strip(), "%B %d, %Y, %H:%M:%S")
  inserted_act_dur = (end_time.minute + end_time.hour * 60) - (p.scratch.curr_time.minute + p.scratch.curr_time.hour * 60) + 1

  act_address = f"<waiting> {p.scratch.curr_tile[0]} {p.scratch.curr_tile[1]}"
  act_event = (p.name, "waiting to start", p.scratch.act_description.split("(")[-1][:-1])
  chatting_with = None
  chat = None
  chatting_with_buffer = None
  chatting_end_time = None

  act_pronunciatio = "⌛" 
  act_obj_description = None
  act_obj_pronunciatio = None
  act_obj_event = (None, None, None)

  _create_react(p, inserted_act, inserted_act_dur,
    act_address, act_event, chatting_with, chat, chatting_with_buffer, chatting_end_time,
    act_pronunciatio, act_obj_description, act_obj_pronunciatio, act_obj_event)


def plan(persona, maze, personas, new_day, retrieved): 
  """
  Main cognitive function of the chain. It takes the retrieved memory and 
  perception, as well as the maze and the first day state to conduct both 
  the long term and short term planning for the persona. 

  INPUT: 
    maze: Current <Maze> instance of the world. 
    personas: A dictionary that contains all persona names as keys, and the 
              Persona instance as values. 
    new_day: This can take one of the three values. 
      1) <Boolean> False -- It is not a "new day" cycle (if it is, we would
         need to call the long term planning sequence for the persona). 
      2) <String> "First day" -- It is literally the start of a simulation,
         so not only is it a new day, but also it is the first day. 
      2) <String> "New day" -- It is a new day. 
    retrieved: dictionary of dictionary. The first layer specifies an event,
               while the latter layer specifies the "curr_event", "events", 
               and "thoughts" that are relevant.
  OUTPUT 
    The target action address of the persona (persona.scratch.act_address).
  """ 
  # PART 1: Generate the hourly schedule. 
  if new_day: 
    _long_term_planning(persona, new_day, maze=maze)

  # Lazily extend today's hourly schedule so it always covers the current
  # game time plus a lookahead window (cheap no-op when already covered).
  ensure_hourly_schedule(persona)

  # PART 2: If the current action has expired, we want to create a new plan.
  if persona.scratch.act_check_finished(): 
    _determine_action(persona, maze)

  # PART 3: If you perceived an event that needs to be responded to (saw 
  # another persona), and retrieved relevant information. 
  retrieved = _supplement_nearby_social_retrieved(
    persona, maze, personas, retrieved)

  # Step 1: Retrieved may have multiple events represented in it. The first 
  #         job here is to determine which of the events we want to focus 
  #         on for the persona. 
  #         <focused_event> takes the form of a dictionary like this: 
  #         dictionary {["curr_event"] = <ConceptNode>, 
  #                     ["events"] = [<ConceptNode>, ...], 
  #                     ["thoughts"] = [<ConceptNode>, ...]}
  focused_event = False
  if retrieved.keys(): 
    focused_event = _choose_retrieved(persona, retrieved)
  
  # Step 2: Once we choose an event, we need to determine whether the
  #         persona will take any actions for the perceived event. There are
  #         three possible modes of reaction returned by _should_react. 
  #         a) "chat with {target_persona.name}"
  #         b) "react"
  #         c) False
  # Skip social reactions on the first bootstrap tick — parallel planning plus
  # spouse chat LLM chains caused flaky init failures without an API key.
  if focused_event and new_day != "First day":
    reaction_mode = _should_react(persona, focused_event, personas)
    if reaction_mode: 
      if reaction_mode[:9] == "chat with":
        _chat_react(maze, persona, focused_event, reaction_mode, personas)
      elif reaction_mode[:4] == "wait": 
        _wait_react(persona, reaction_mode)
  elif focused_event and new_day == "First day":
    try:
      tgt = focused_event.get("curr_event")
      if tgt and ":" not in getattr(tgt, "subject", ":"):
        runtime_status.log_persona_event(
          persona.name, "DEBUG",
          f"首 tick 跳过社交（bootstrap），附近可见 {tgt.subject}")
    except Exception:
      pass

  # Step 3: Chat-related state clean up. 
  act_ev = persona.scratch.act_event
  if (not act_ev or len(act_ev) < 2
      or act_ev[1] != "chat with"):
    persona.scratch.chatting_with = None
    persona.scratch.chat = None
    persona.scratch.chatting_end_time = None
  # We want to make sure that the persona does not keep conversing with each
  # other in an infinite loop. So, chatting_with_buffer maintains a form of 
  # buffer that makes the persona wait from talking to the same target 
  # immediately after chatting once. We keep track of the buffer value here. 
  curr_persona_chat_buffer = persona.scratch.chatting_with_buffer
  for persona_name, buffer_count in curr_persona_chat_buffer.items():
    if persona_name != persona.scratch.chatting_with: 
      persona.scratch.chatting_with_buffer[persona_name] -= 1

  return persona.scratch.act_address













































 
