"""
Author: Joon Sung Park (joonspk@stanford.edu)

File: reverie.py
Description: This is the main program for running generative agent simulations
that defines the ReverieServer class. This class maintains and records all  
states related to the simulation. The primary mode of interaction for those  
running the simulation should be through the open_server function, which  
enables the simulator to input command-line prompts for running and saving  
the simulation, among other tasks.

Release note (June 14, 2023) -- Reverie implements the core simulation 
mechanism described in my paper entitled "Generative Agents: Interactive 
Simulacra of Human Behavior." If you are reading through these lines after 
having read the paper, you might notice that I use older terms to describe 
generative agents and their cognitive modules here. Most notably, I use the 
term "personas" to refer to generative agents, "associative memory" to refer 
to the memory stream, and "reverie" to refer to the overarching simulation 
framework.
"""
import json
import numpy
import datetime
import pickle
import time
import math
import os
import shutil
import traceback
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

from selenium import webdriver

from global_methods import *
from utils import *
from maze import *

def _register_llm_prompt_tags():
  try:
    from persona.prompt_template import run_gpt_prompt as rgp
    from persona.prompt_template.llm_prompt_tags import tag_run_gpt_prompt_module
    tag_run_gpt_prompt_module(rgp)
  except Exception:
    pass


_register_llm_prompt_tags()

from persona.persona import *
import runtime_status
import time_policy
import tick_schedule
import persona_trace

##############################################################################
#                                  REVERIE                                   #
##############################################################################

class ReverieServer: 
  def __init__(self, 
               fork_sim_code,
               sim_code):
    # FORKING FROM A PRIOR SIMULATION:
    # <fork_sim_code> indicates the simulation we are forking from. 
    # Interestingly, all simulations must be forked from some initial 
    # simulation, where the first simulation is "hand-crafted".
    self.fork_sim_code = fork_sim_code
    fork_folder = f"{fs_storage}/{self.fork_sim_code}"

    # <sim_code> indicates our current simulation. The first step here is to 
    # copy everything that's in <fork_sim_code>, but edit its 
    # reverie/meta/json's fork variable. 
    self.sim_code = sim_code
    sim_folder = f"{fs_storage}/{self.sim_code}"
    if os.path.isdir(sim_folder): 
      print(f"Resuming existing simulation: {self.sim_code}")
    else: 
      copyanything(fork_folder, sim_folder)
      with open(f"{sim_folder}/reverie/meta.json") as json_file:  
        reverie_meta = json.load(json_file)
      with open(f"{sim_folder}/reverie/meta.json", "w") as outfile: 
        reverie_meta["fork_sim_code"] = fork_sim_code
        outfile.write(json.dumps(reverie_meta, indent=2))

    with open(f"{sim_folder}/reverie/meta.json") as json_file:  
      reverie_meta = json.load(json_file)

    # LOADING REVERIE'S GLOBAL VARIABLES
    # The start datetime of the Reverie: 
    # <start_datetime> is the datetime instance for the start datetime of 
    # the Reverie instance. Once it is set, this is not really meant to 
    # change. It takes a string date in the following example form: 
    # "June 25, 2022"
    # e.g., ...strptime(June 25, 2022, "%B %d, %Y")
    self.start_time = datetime.datetime.strptime(
                        f"{reverie_meta['start_date']}, 00:00:00",  
                        "%B %d, %Y, %H:%M:%S")
    # <curr_time> is the datetime instance that indicates the game's current
    # time. This gets incremented by <sec_per_step> amount everytime the world
    # progresses (that is, everytime curr_env_file is recieved). 
    self.curr_time = datetime.datetime.strptime(reverie_meta['curr_time'], 
                                                "%B %d, %Y, %H:%M:%S")
    # <sec_per_step> denotes the number of seconds in game time that each 
    # step moves foward. 
    self.sec_per_step = reverie_meta['sec_per_step']
    if realtime_mode:
      self.sec_per_step = game_sec_per_step
    
    # <maze> is the main Maze instance.
    # (e.g., "double_studio") to instantiate Maze. 
    # e.g., Maze("double_studio")
    self.maze = Maze(reverie_meta['maze_name'])
    
    # <step> denotes the number of steps that our game has taken. A step here
    # literally translates to the number of moves our personas made in terms
    # of the number of tiles. 
    self.step = reverie_meta['step']

    # SETTING UP PERSONAS IN REVERIE
    # <personas> is a dictionary that takes the persona's full name as its 
    # keys, and the actual persona instance as its values.
    # This dictionary is meant to keep track of all personas who are part of
    # the Reverie instance. 
    # e.g., ["Isabella Rodriguez"] = Persona("Isabella Rodriguezs")
    self.personas = dict()
    # <personas_tile> is a dictionary that contains the tile location of
    # the personas (!-> NOT px tile, but the actual tile coordinate).
    # The tile take the form of a set, (row, col). 
    # e.g., ["Isabella Rodriguez"] = (58, 39)
    self.personas_tile = dict()
    
    # # <persona_convo_match> is a dictionary that describes which of the two
    # # personas are talking to each other. It takes a key of a persona's full
    # # name, and value of another persona's full name who is talking to the 
    # # original persona. 
    # # e.g., dict["Isabella Rodriguez"] = ["Maria Lopez"]
    # self.persona_convo_match = dict()
    # # <persona_convo> contains the actual content of the conversations. It
    # # takes as keys, a pair of persona names, and val of a string convo. 
    # # Note that the key pairs are *ordered alphabetically*. 
    # # e.g., dict[("Adam Abraham", "Zane Xu")] = "Adam: baba \n Zane:..."
    # self.persona_convo = dict()

    # Loading in all personas. 
    init_env_file = f"{sim_folder}/init_positions.json"
    if not os.path.isfile(init_env_file):
      init_env_file = f"{sim_folder}/environment/{str(self.step)}.json"
    init_env = json.load(open(init_env_file))
    for persona_name in reverie_meta['persona_names']: 
      persona_folder = f"{sim_folder}/personas/{persona_name}"
      p_x = init_env[persona_name]["x"]
      p_y = init_env[persona_name]["y"]
      curr_persona = Persona(persona_name, persona_folder)

      self.personas[persona_name] = curr_persona
      self.personas_tile[persona_name] = (p_x, p_y)
      curr_persona.scratch.curr_tile = (p_x, p_y)
      self.maze.tiles[p_y][p_x]["events"].add(curr_persona.scratch
                                              .get_curr_event_and_desc())

    # REVERIE SETTINGS PARAMETERS:  
    # <server_sleep> denotes the amount of time that our while loop rests each
    # cycle; this is to not kill our machine. 
    self.server_sleep = 0.1
    self._next_real_wait = real_seconds_per_step

    # --- Per-NPC independent realtime runtime ---------------------------------
    # Each persona runs its own cognitive loop; there is no global step barrier.
    # <_world_lock> guards mutations of the shared maze / personas_tile so that
    # concurrent loops do not corrupt tile event sets. LLM-heavy cognition runs
    # OUTSIDE this lock (accepting eventual consistency, like the prior parallel
    # design), throttled only by <_llm_sem> to avoid hammering the API.
    self._world_lock = threading.RLock()
    try:
      self._llm_sem = threading.Semaphore(persona_plan_max_workers)
    except NameError:
      self._llm_sem = threading.Semaphore(8)
    self._stop_event = threading.Event()
    self._session_gen = 0
    self._persona_threads = {}
    self._orchestrator_thread = None
    # Per-persona object-action cleanup entries: name -> (event_tuple, tile).
    self._obj_cleanup = {}
    # Per-persona monotonic movement sequence numbers (frontend diffs on these).
    self._persona_seq = {}
    self._first_plan_done = 0
    # Per-NPC walk pace + staggered movement unlock (set per session).
    self._persona_walk_speed = {}
    self._persona_move_unlock = {}
    # Continuous game clock (wall-clock driven, decoupled from steps).
    self._clock_lock = threading.Lock()
    self._clock_boot_real = None
    self._clock_boot_game = None
    self._night_skip_offset = datetime.timedelta(0)

    # SIGNALING THE FRONTEND SERVER: 
    # curr_sim_code.json contains the current simulation code, and
    # curr_step.json contains the current step of the simulation. These are 
    # used to communicate the code and step information to the frontend. 
    # Note that step file is removed as soon as the frontend opens up the 
    # simulation. 
    curr_sim_code = dict()
    curr_sim_code["sim_code"] = self.sim_code
    with open(f"{fs_temp_storage}/curr_sim_code.json", "w") as outfile: 
      outfile.write(json.dumps(curr_sim_code, indent=2))
    
    if not realtime_mode:
      curr_step = dict()
      curr_step["step"] = self.step
      with open(f"{fs_temp_storage}/curr_step.json", "w") as outfile: 
        outfile.write(json.dumps(curr_step, indent=2))
    else:
      print("Live mode: backend waits for map page to send environment updates.")

    self._refresh_game_speed()

    runtime_status.reset_files()
    self._runtime_session_token = self._read_session_token()
    try:
      from utils import reload_llm_runtime_config
      reload_llm_runtime_config()
    except ImportError:
      pass
    runtime_status.sync_llm_configured()
    runtime_status.log_event(
      "INFO", 
      f"后端已启动：{len(self.personas)} 位居民，"
      f"游戏时间 {self.curr_time.strftime('%m-%d %H:%M')}")
    runtime_status.update_sim_debug(
      status="idle",
      step=self.step,
      game_time=self.curr_time.strftime("%B %d, %Y, %H:%M:%S"),
      game_time_hm=self.curr_time.strftime("%H:%M"),
      agent_count=len(self.personas),
      sec_per_step=self.sec_per_step,
      real_seconds_per_step=real_seconds_per_step,
      minutes_per_game_hour=round(
        (3600 / self.sec_per_step) * real_seconds_per_step / 60, 1))

    from game.orchestrator_hook import attach
    attach(self)


  def save(self): 
    """
    Save all Reverie progress -- this includes Reverie's global state as well
    as all the personas.  
    """
    if not persist_saves:
      print("Live mode: skip save (persist_saves=False).")
      return
    # <sim_folder> points to the current simulation folder.
    sim_folder = f"{fs_storage}/{self.sim_code}"

    # Save Reverie meta information.
    reverie_meta = dict() 
    reverie_meta["fork_sim_code"] = self.fork_sim_code
    reverie_meta["start_date"] = self.start_time.strftime("%B %d, %Y")
    reverie_meta["curr_time"] = self.curr_time.strftime("%B %d, %Y, %H:%M:%S")
    reverie_meta["sec_per_step"] = self.sec_per_step
    reverie_meta["maze_name"] = self.maze.maze_name
    reverie_meta["persona_names"] = list(self.personas.keys())
    reverie_meta["step"] = self.step
    reverie_meta_f = f"{sim_folder}/reverie/meta.json"
    with open(reverie_meta_f, "w") as outfile: 
      outfile.write(json.dumps(reverie_meta, indent=2))

    # Save the personas.
    for persona_name, persona in self.personas.items(): 
      save_folder = f"{sim_folder}/personas/{persona_name}/bootstrap_memory"
      persona.save(save_folder)


  def start_path_tester_server(self): 
    """
    Starts the path tester server. This is for generating the spatial memory
    that we need for bootstrapping a persona's state. 

    To use this, you need to open server and enter the path tester mode, and
    open the front-end side of the browser. 

    INPUT 
      None
    OUTPUT 
      None
      * Saves the spatial memory of the test agent to the path_tester_env.json
        of the temp storage. 
    """
    def print_tree(tree): 
      def _print_tree(tree, depth):
        dash = " >" * depth

        if type(tree) == type(list()): 
          if tree:
            print (dash, tree)
          return 

        for key, val in tree.items(): 
          if key: 
            print (dash, key)
          _print_tree(val, depth+1)
      
      _print_tree(tree, 0)

    # <curr_vision> is the vision radius of the test agent. Recommend 8 as 
    # our default. 
    curr_vision = 8
    # <s_mem> is our test spatial memory. 
    s_mem = dict()

    # The main while loop for the test agent. 
    while (True): 
      try: 
        curr_dict = {}
        tester_file = fs_temp_storage + "/path_tester_env.json"
        if check_if_file_exists(tester_file): 
          with open(tester_file) as json_file: 
            curr_dict = json.load(json_file)
            os.remove(tester_file)
          
          # Current camera location
          curr_sts = self.maze.sq_tile_size
          curr_camera = (int(math.ceil(curr_dict["x"]/curr_sts)), 
                         int(math.ceil(curr_dict["y"]/curr_sts))+1)
          curr_tile_det = self.maze.access_tile(curr_camera)

          # Initiating the s_mem
          world = curr_tile_det["world"]
          if curr_tile_det["world"] not in s_mem: 
            s_mem[world] = dict()

          # Iterating throughn the nearby tiles.
          nearby_tiles = self.maze.get_nearby_tiles(curr_camera, curr_vision)
          for i in nearby_tiles: 
            i_det = self.maze.access_tile(i)
            if (curr_tile_det["sector"] == i_det["sector"] 
                and curr_tile_det["arena"] == i_det["arena"]): 
              if i_det["sector"] != "": 
                if i_det["sector"] not in s_mem[world]: 
                  s_mem[world][i_det["sector"]] = dict()
              if i_det["arena"] != "": 
                if i_det["arena"] not in s_mem[world][i_det["sector"]]: 
                  s_mem[world][i_det["sector"]][i_det["arena"]] = list()
              if i_det["game_object"] != "": 
                if (i_det["game_object"] 
                    not in s_mem[world][i_det["sector"]][i_det["arena"]]):
                  s_mem[world][i_det["sector"]][i_det["arena"]] += [
                                                         i_det["game_object"]]

        # Incrementally outputting the s_mem and saving the json file. 
        print ("= " * 15)
        out_file = fs_temp_storage + "/path_tester_out.json"
        with open(out_file, "w") as outfile: 
          outfile.write(json.dumps(s_mem, indent=2))
        print_tree(s_mem)

      except:
        pass

      time.sleep(self.server_sleep * 10)


  def start_server(self, int_counter): 
    """
    The main backend server of Reverie. 
    This function retrieves the environment file from the frontend to 
    understand the state of the world, calls on each personas to make 
    decisions based on the world state, and saves their moves at certain step
    intervals. 
    INPUT
      int_counter: Integer value for the number of steps left for us to take
                   in this iteration. 
    OUTPUT 
      None
    """
    # <sim_folder> points to the current simulation folder.
    sim_folder = f"{fs_storage}/{self.sim_code}"

    # When a persona arrives at a game object, we give a unique event
    # to that object. 
    # e.g., ('double studio[...]:bed', 'is', 'unmade', 'unmade')
    # Later on, before this cycle ends, we need to return that to its 
    # initial state, like this: 
    # e.g., ('double studio[...]:bed', None, None, None)
    # So we need to keep track of which event we added. 
    # <game_obj_cleanup> is used for that. 
    game_obj_cleanup = dict()

    # The main while loop of Reverie. 
    while (True): 
      from game.orchestrator import on_tick_start, on_tick_end
      self._maybe_reset_for_new_session()
      on_tick_start(self)

      # Done with this iteration if <int_counter> reaches 0.
      if int_counter == 0: 
        break

      # <curr_env_file> file is the file that our frontend outputs. When the
      # frontend has done its job and moved the personas, then it will put a 
      # new environment file that matches our step count. That's when we run 
      # the content of this for loop. Otherwise, we just wait. 
      curr_env_file = f"{sim_folder}/environment/{self.step}.json"
      env_retrieved = False
      if check_if_file_exists(curr_env_file):
        # If we have an environment file, it means we have a new perception
        # input to our personas. So we first retrieve it.
        try: 
          # Try and save block for robustness of the while loop.
          with open(curr_env_file) as json_file:
            new_env = json.load(json_file)
            env_retrieved = True
        except: 
          pass
      
      if env_retrieved:
        step_t0 = time.time()

        if self.step == 0:
          runtime_status.begin_init(
            len(self.personas), "正在为居民生成初始计划…")
          runtime_status.log_event(
            "INFO", "收到首个环境帧，开始为居民生成初始计划 ...")

        if realtime_mode:
          print(f"[Live] Processing step {self.step} ...")

        # This is where we go through <game_obj_cleanup> to clean up all 
          # object actions that were used in this cylce. 
          for key, val in game_obj_cleanup.items(): 
            # We turn all object actions to their blank form (with None). 
            self.maze.turn_event_from_tile_idle(key, val)
          # Then we initialize game_obj_cleanup for this cycle. 
          game_obj_cleanup = dict()

          # We first move our personas in the backend environment to match 
          # the frontend environment. 
          for persona_name, persona in self.personas.items(): 
            if persona_name not in new_env:
              runtime_status.log_event(
                "WARN",
                f"环境帧缺少 {persona_name}，跳过（请重启对局以同步居民数）")
              continue
            # <curr_tile> is the tile that the persona was at previously. 
            curr_tile = self.personas_tile[persona_name]
            # <new_tile> is the tile that the persona will move to right now,
            # during this cycle. 
            new_tile = (new_env[persona_name]["x"], 
                        new_env[persona_name]["y"])

            # We actually move the persona on the backend tile map here. 
            self.personas_tile[persona_name] = new_tile
            self.maze.remove_subject_events_from_tile(persona.name, curr_tile)
            self.maze.add_event_from_tile(persona.scratch
                                         .get_curr_event_and_desc(), new_tile)

            # Now, the persona will travel to get to their destination. *Once*
            # the persona gets there, we activate the object action.
            if not persona.scratch.planned_path: 
              # We add that new object action event to the backend tile map. 
              # At its creation, it is stored in the persona's backend. 
              game_obj_cleanup[persona.scratch
                               .get_curr_obj_event_and_desc()] = new_tile
              self.maze.add_event_from_tile(persona.scratch
                                     .get_curr_obj_event_and_desc(), new_tile)
              # We also need to remove the temporary blank action for the 
              # object that is currently taking the action. 
              blank = (persona.scratch.get_curr_obj_event_and_desc()[0], 
                       None, None, None)
              self.maze.remove_event_from_tile(blank, new_tile)

          # Then we need to actually have each of the personas perceive and
          # move. The movement for each of the personas comes in the form of
          # x y coordinates where the persona will move towards. e.g., (50, 34)
          # This is where the core brains of the personas are invoked. 
          movements = {"persona": dict(), 
                       "meta": dict()}
          movements["persona"], tick_meta = self._run_persona_moves_parallel(
            self.curr_time)

          # Include the meta information about the current stage in the
          # movements dictionary. 
          movements["meta"]["curr_time"] = (self.curr_time 
                                             .strftime("%B %d, %Y, %H:%M:%S"))
          movements["meta"]["step"] = self.step
          movements["meta"]["sec_per_step"] = self.sec_per_step
          movements["meta"]["game_time_hm"] = self.curr_time.strftime("%H:%M")
          movements["meta"].update(tick_meta)
          movements["meta"]["real_seconds_per_step"] = tick_meta[
            "real_wait_seconds"]
          self._next_real_wait = tick_meta["real_wait_seconds"]
          if tick_meta["tick_mode"] != "default":
            runtime_status.log_event(
              "INFO",
              f"动态步进：{tick_meta['tick_mode']} "
              f"(播放 {tick_meta['execute_duration']}s · "
              f"下次 {tick_meta['real_wait_seconds']}s)")

          if self.step == 0:
            runtime_status.finish_init("第 0 步处理完成，仿真开始运行")

          # We then write the personas' movements to a file that will be sent 
          # to the frontend server. 
          # Example json output: 
          # {"persona": {"Maria Lopez": {"movement": [58, 9]}},
          #  "persona": {"Klaus Mueller": {"movement": [38, 12]}}, 
          #  "meta": {curr_time: <datetime>}}
          curr_move_file = f"{sim_folder}/movement/{self.step}.json"
          with open(curr_move_file, "w") as outfile: 
            outfile.write(json.dumps(movements, indent=2))

          if realtime_mode:
            self._prune_step_files(sim_folder, self.step, keep=3)

          # After this cycle, the world takes one step forward, and the 
          # current time moves by <sec_per_step> amount. 
          prev_hour = self.curr_time.hour
          self.step += 1
          self.curr_time += datetime.timedelta(seconds=self.sec_per_step)
          skipped_night = self._maybe_skip_night_hours()
          if not skipped_night and self.curr_time.hour != prev_hour:
            runtime_status.log_event(
              "INFO", 
              f"游戏时间来到 {self.curr_time.strftime('%H:%M')}"
              f"（step {self.step}）")

          runtime_status.update_sim_debug(
            step=self.step,
            game_time=self.curr_time.strftime("%B %d, %Y, %H:%M:%S"),
            game_time_hm=self.curr_time.strftime("%H:%M"),
            agent_count=len(self.personas),
            sec_per_step=self.sec_per_step,
            real_seconds_per_step=tick_meta["real_wait_seconds"],
            tick_mode=tick_meta["tick_mode"],
            execute_duration=tick_meta["execute_duration"],
            last_step_seconds=round(time.time() - step_t0, 2),
            status="running")

          on_tick_end(self)

          int_counter -= 1
          
      # Sleep so we don't burn our machines. 
      time.sleep(self.server_sleep)


  def _maybe_skip_night_hours(self):
    """Skip 00:00–(day_start-1); log once when a jump happens."""
    new_time, jumped = time_policy.skip_night_time(self.curr_time)
    if not jumped:
      return False
    before = self.curr_time.strftime("%m-%d %H:%M")
    self.curr_time = new_time
    runtime_status.log_event(
      "INFO",
      f"夜间快进 {before} → {self.curr_time.strftime('%m-%d %H:%M')} "
      f"（{time_policy.day_start_hour}:00 前不模拟）")
    return True


  def _read_session_token(self):
    path = f"{fs_temp_storage}/active_sim.json"
    if not check_if_file_exists(path):
      return None
    try:
      with open(path, encoding="utf-8") as infile:
        return json.load(infile).get("session_token")
    except (ValueError, OSError):
      return None

  def _read_live_meta(self):
    sim_folder = f"{fs_storage}/{self.sim_code}"
    meta_path = f"{sim_folder}/reverie/meta.json"
    if not check_if_file_exists(meta_path):
      return None
    try:
      with open(meta_path, encoding="utf-8") as infile:
        return json.load(infile)
    except (ValueError, OSError):
      return None

  def _personas_match_meta(self, meta):
    if not meta:
      return True
    expected = set(meta.get("persona_names") or [])
    loaded = set(self.personas.keys())
    return expected == loaded

  def _reload_personas_from_disk(self, meta=None):
    """
    Reload persona instances from live_session after the web launcher
    recreates or trims the roster (e.g. 3 -> 25 agents).
    """
    meta = meta or self._read_live_meta()
    if not meta:
      return False

    sim_folder = f"{fs_storage}/{self.sim_code}"
    init_env_file = f"{sim_folder}/init_positions.json"
    if not check_if_file_exists(init_env_file):
      init_env_file = f"{sim_folder}/environment/{str(meta.get('step', 0))}.json"
    if not check_if_file_exists(init_env_file):
      init_env_file = f"{sim_folder}/environment/0.json"
    if not check_if_file_exists(init_env_file):
      runtime_status.log_event("ERROR", "重载居民失败：找不到初始位置文件")
      return False

    try:
      with open(init_env_file, encoding="utf-8") as infile:
        init_env = json.load(infile)
    except (ValueError, OSError) as exc:
      runtime_status.log_event("ERROR", f"重载居民失败：无法读取初始位置 ({exc})")
      return False

    for persona_name, persona in list(self.personas.items()):
      tile = self.personas_tile.get(persona_name)
      if tile:
        try:
          self.maze.remove_subject_events_from_tile(persona.name, tile)
        except Exception:
          pass

    self.personas.clear()
    self.personas_tile.clear()

    missing = []
    for persona_name in meta.get("persona_names", []):
      if persona_name not in init_env:
        missing.append(persona_name)
        continue
      persona_folder = f"{sim_folder}/personas/{persona_name}"
      if not os.path.isdir(persona_folder):
        missing.append(persona_name)
        continue
      p_x = init_env[persona_name]["x"]
      p_y = init_env[persona_name]["y"]
      curr_persona = Persona(persona_name, persona_folder)
      self.personas[persona_name] = curr_persona
      self.personas_tile[persona_name] = (p_x, p_y)
      curr_persona.scratch.curr_tile = (p_x, p_y)
      self.maze.add_event_from_tile(
        curr_persona.scratch.get_curr_event_and_desc(), (p_x, p_y))

    if missing:
      runtime_status.log_event(
        "WARN",
        f"重载时跳过 {len(missing)} 名居民（缺少位置或存档）："
        + "、".join(m.split()[0] for m in missing[:5]))

    try:
      self.step = int(meta.get("step", 0))
      self.curr_time = datetime.datetime.strptime(
        meta["curr_time"], "%B %d, %Y, %H:%M:%S")
      if realtime_mode:
        self.sec_per_step = game_sec_per_step
    except (ValueError, OSError, KeyError):
      pass

    runtime_status.update_sim_debug(
      agent_count=len(self.personas),
      step=self.step,
      game_time=self.curr_time.strftime("%B %d, %Y, %H:%M:%S"),
      game_time_hm=self.curr_time.strftime("%H:%M"),
      sec_per_step=self.sec_per_step)
    runtime_status.log_event(
      "INFO",
      f"已重载 {len(self.personas)} 位居民（step {self.step}）")
    return True

  def _maybe_reset_for_new_session(self):
    """
    When the web launcher starts a new live game, active_sim.json gets a fresh
    session_token and live_session is recreated. Reset runtime files and reload
    the in-memory persona roster so agent count matches the map page.
    """
    token = self._read_session_token()
    meta = self._read_live_meta()
    roster_mismatch = not self._personas_match_meta(meta)
    token_changed = bool(token) and token != self._runtime_session_token

    if not token_changed and not roster_mismatch:
      return False

    if token:
      self._runtime_session_token = token
    runtime_status.reset_files()
    runtime_status.sync_llm_configured()

    if meta:
      try:
        self.step = int(meta.get("step", 0))
        self.curr_time = datetime.datetime.strptime(
          meta["curr_time"], "%B %d, %Y, %H:%M:%S")
        if realtime_mode:
          self.sec_per_step = game_sec_per_step
      except (ValueError, OSError, KeyError):
        pass

    if roster_mismatch or token_changed:
      self._reload_personas_from_disk(meta)

    active = {}
    try:
      with open(f"{fs_temp_storage}/active_sim.json", encoding="utf-8") as infile:
        active = json.load(infile)
    except (ValueError, OSError):
      pass
    if token_changed and active.get("mode") == "detective":
      try:
        from game.orchestrator import reset_detective_runtime
        reset_detective_runtime(self)
        self.scenario_ready = False
      except Exception as exc:
        runtime_status.log_event("WARN", f"侦探状态重置失败：{exc}")

    count = active.get("agent_count", len(self.personas))
    runtime_status.log_event(
      "INFO", f"新游戏会话开始（{count} 位居民，step {self.step}）")
    try:
      from utils import bootstrap_action_duration_max, llm_configured
      if not llm_configured():
        runtime_status.log_event(
          "WARN",
          "未配置 LLM_API_KEY：NPC 走本地回退（不调用大模型，动作约 "
          f"{bootstrap_action_duration_max} 分钟游戏时间切换一次）。"
          "请复制 .env.example → .env 并填写密钥。")
    except ImportError:
      pass
    return True


  def _compute_persona_move(self, persona_name, persona, curr_time):
    """Runs one persona cognitive tick; safe to call from worker threads."""
    if getattr(self, "game_phase", "") == "END":
      tile = self.personas_tile.get(persona_name, persona.scratch.curr_tile)
      tick_state = tick_schedule.persona_tick_state(persona, False, None)
      return (persona_name, tile, "⏸", "frozen", None, tick_state)
    if getattr(persona.scratch, "is_dead", False):
      tile = self.personas_tile.get(persona_name, persona.scratch.curr_tile)
      tick_state = tick_schedule.persona_tick_state(persona, False, None)
      return (persona_name, tile, "💀", "deceased", None, tick_state)
    if getattr(persona.scratch, "cognitive_tier", "core") == "simplified":
      from game.npc_scripts import simplified_move
      tile = self.personas_tile.get(persona_name, persona.scratch.curr_tile)
      next_tile, pronunciatio, description, chat = simplified_move(
        persona, tile, curr_time)
      tick_state = tick_schedule.persona_tick_state(persona, False, chat)
      return (persona_name, next_tile, pronunciatio, description, chat,
              tick_state)
    track_init = self.step == 0
    if track_init:
      runtime_status.init_persona_started(persona_name)
    had_planned_path = bool(persona.scratch.planned_path)
    next_tile, pronunciatio, description = persona.move(
      self.maze, self.personas, self.personas_tile[persona_name], curr_time)
    chat = persona.scratch.chat
    tick_state = tick_schedule.persona_tick_state(
      persona, had_planned_path, chat)
    if track_init:
      runtime_status.init_persona_done(persona_name)
    return (persona_name, next_tile, pronunciatio, description, chat,
            tick_state)

  def _run_persona_moves_parallel(self, curr_time):
    """Step-0 bootstrap: plan all personas concurrently."""
    try:
      max_workers = persona_plan_max_workers
    except NameError:
      max_workers = 8

    total = len(self.personas)
    workers = max(1, min(total, max_workers))
    movements_persona = {}
    persona_states = []

    def _task(item):
      name, persona = item
      try:
        return self._compute_persona_move(name, persona, curr_time)
      except Exception as exc:
        if self.step == 0:
          runtime_status.init_persona_failed(name, str(exc))
          runtime_status.init_persona_done(name)
        else:
          runtime_status.log_event("ERROR", f"{name} 认知 tick 失败：{exc}")
        tile = self.personas_tile.get(name, persona.scratch.curr_tile)
        tick_state = tick_schedule.persona_tick_state(persona, False, None)
        return (name, tile, "🙂", "原地待命（初始化兜底）", None, tick_state)

    with ThreadPoolExecutor(max_workers=workers) as pool:
      futures = [pool.submit(_task, item) for item in self.personas.items()]
      for fut in as_completed(futures):
        try:
          result = fut.result()
        except Exception as exc:
          runtime_status.log_event("ERROR", f"初始规划线程异常：{exc}")
          continue
        name, next_tile, pronunciatio, description, chat, tick_state = result
        persona_states.append(tick_state)
        movements_persona[name] = {
          "movement": next_tile,
          "pronunciatio": pronunciatio,
          "description": description,
          "chat": chat,
        }

    tick_meta = tick_schedule.compute_tick_meta(persona_states)
    return movements_persona, tick_meta


  def _prune_step_files(self, sim_folder, current_step, keep=3):
    cutoff = max(0, current_step - keep)
    for subdir in ("movement", "environment"):
      folder = f"{sim_folder}/{subdir}"
      if not os.path.isdir(folder):
        continue
      for name in os.listdir(folder):
        if not name.endswith(".json"):
          continue
        try:
          step_num = int(name.split(".")[0])
        except ValueError:
          continue
        if step_num < cutoff:
          try:
            os.remove(os.path.join(folder, name))
          except OSError:
            pass


  def _cleanup_live_session(self):
    if self.sim_code != live_sim_code:
      return
    sim_folder = f"{fs_storage}/{self.sim_code}"
    if os.path.isdir(sim_folder):
      shutil.rmtree(sim_folder)
      print(f"Removed ephemeral session folder: {self.sim_code}")


  # ==========================================================================
  #  PER-NPC INDEPENDENT REALTIME LOOPS
  # ==========================================================================

  def _refresh_game_speed(self):
    """Re-read utils timing constants (survives Reverie process + launcher restarts)."""
    from utils import game_sec_per_step, real_seconds_per_step
    self.sec_per_step = game_sec_per_step
    self._game_speed = (float(game_sec_per_step) / real_seconds_per_step
                        if real_seconds_per_step else 1.0)

  def _reset_realtime_clock(self):
    self._refresh_game_speed()
    with self._clock_lock:
      self._clock_boot_real = time.time()
      self._clock_boot_game = self.curr_time
      self._night_skip_offset = datetime.timedelta(0)

  def now_game_time(self):
    """
    Continuous, wall-clock-driven game time. There is no global step; every
    persona loop reads the current game time when it starts a cognitive tick.
    Night hours are skipped by accumulating an offset so time stays monotonic.
    """
    with self._clock_lock:
      if self._clock_boot_real is None:
        self._clock_boot_real = time.time()
        self._clock_boot_game = self.curr_time
      elapsed_real = time.time() - self._clock_boot_real
      raw = (self._clock_boot_game
             + datetime.timedelta(seconds=elapsed_real * self._game_speed)
             + self._night_skip_offset)
      if time_policy.is_skipped_night_time(raw):
        target = raw.replace(hour=time_policy.day_start_hour,
                             minute=0, second=0, microsecond=0)
        self._night_skip_offset += (target - raw)
        raw = target
      self.curr_time = raw
      return raw

  def _read_environment_live(self):
    """Latest frontend-reported tile positions snapshot (all personas)."""
    sim_folder = f"{fs_storage}/{self.sim_code}"
    path = f"{sim_folder}/environment_live.json"
    if not check_if_file_exists(path):
      return {}
    try:
      with open(path, encoding="utf-8") as infile:
        return json.load(infile)
    except (ValueError, OSError):
      return {}

  def _reported_tile(self, persona_name, env):
    entry = env.get(persona_name) if env else None
    if not entry:
      return None
    try:
      return (int(entry["x"]), int(entry["y"]))
    except (KeyError, TypeError, ValueError):
      return None

  def _persona_world_sync(self, persona_name, persona, reported_tile):
    """
    Mirror the frontend position onto the backend maze and (re)apply object
    action events, all under <_world_lock>. Returns the resolved tile.
    Replicates the pre-move sync block of the old single-step start_server.
    """
    with self._world_lock:
      prev = self._obj_cleanup.pop(persona_name, None)
      if prev is not None:
        prev_event, prev_tile = prev
        self.maze.turn_event_from_tile_idle(prev_event, prev_tile)

      curr_tile = self.personas_tile.get(
        persona_name, persona.scratch.curr_tile)
      new_tile = reported_tile if reported_tile is not None else curr_tile
      self.personas_tile[persona_name] = new_tile
      self.maze.remove_subject_events_from_tile(persona.name, curr_tile)
      self.maze.add_event_from_tile(
        persona.scratch.get_curr_event_and_desc(), new_tile)

      # If the persona has already arrived (no path left), the object it is
      # using takes on its action event until the next tick clears it.
      if not persona.scratch.planned_path:
        obj_event = persona.scratch.get_curr_obj_event_and_desc()
        self.maze.add_event_from_tile(obj_event, new_tile)
        self._obj_cleanup[persona_name] = (obj_event, new_tile)
        blank = (obj_event[0], None, None, None)
        self.maze.remove_event_from_tile(blank, new_tile)
      return new_tile

  def _write_persona_movement(self, persona_name, payload):
    sim_folder = f"{fs_storage}/{self.sim_code}"
    mv_dir = f"{sim_folder}/movement_live"
    try:
      os.makedirs(mv_dir, exist_ok=True)
      safe = persona_name.replace(" ", "_")
      path = f"{mv_dir}/{safe}.json"
      tmp = path + ".tmp"
      with open(tmp, "w", encoding="utf-8") as outfile:
        json.dump(payload, outfile, ensure_ascii=False)
      os.replace(tmp, path)
    except OSError:
      pass

  def _write_live_clock(self):
    """Publish the continuous game clock for the frontend HUD / Django."""
    sim_folder = f"{fs_storage}/{self.sim_code}"
    mv_dir = f"{sim_folder}/movement_live"
    gt = self.now_game_time()
    payload = {
      "curr_time": gt.strftime("%B %d, %Y, %H:%M:%S"),
      "game_time_hm": gt.strftime("%H:%M"),
      "step": self.step,
    }
    try:
      os.makedirs(mv_dir, exist_ok=True)
      tmp = f"{mv_dir}/_clock.json.tmp"
      with open(tmp, "w", encoding="utf-8") as outfile:
        json.dump(payload, outfile, ensure_ascii=False)
      os.replace(tmp, f"{mv_dir}/_clock.json")
    except OSError:
      pass

  def _persona_loop(self, persona_name, generation):
    """One NPC's fully independent cognitive+movement loop."""
    first_plan = True
    unlock_at = self._persona_move_unlock.get(persona_name, 0.0)
    while not self._stop_event.is_set() and generation == self._session_gen:
      now = time.time()
      if now < unlock_at:
        self._stop_event.wait(timeout=min(0.25, unlock_at - now))
        continue

      if getattr(self, "game_phase", "") == "END":
        self._stop_event.wait(timeout=2.0)
        continue

      if not getattr(self, "scenario_ready", False):
        self._stop_event.wait(timeout=0.25)
        continue

      wait = real_seconds_per_step
      try:
        persona = self.personas.get(persona_name)
        if persona is None:
          return

        env = self._read_environment_live()
        reported = self._reported_tile(persona_name, env)
        curr_tile = self._persona_world_sync(persona_name, persona, reported)
        curr_time = self.now_game_time()

        if first_plan:
          if not getattr(persona.scratch, "bootstrap_done", False):
            runtime_status.init_persona_started(persona_name)

        if getattr(persona.scratch, "cognitive_tier", "core") == "simplified":
          from game.npc_scripts import simplified_move
          next_tile, pronunciatio, description, chat = simplified_move(
            persona, curr_tile, curr_time)
          had_planned_path = False
        else:
          had_planned_path = bool(persona.scratch.planned_path)
          with self._llm_sem:
            if self._stop_event.is_set() or generation != self._session_gen:
              return
            next_tile, pronunciatio, description = persona.move(
              self.maze, self.personas, curr_tile, curr_time)
          chat = persona.scratch.chat

        seq = self._persona_seq.get(persona_name, 0) + 1
        self._persona_seq[persona_name] = seq
        tick_state = tick_schedule.persona_tick_state(
          persona, had_planned_path, chat)
        walk_sec = self._persona_walk_speed.get(persona_name)
        meta = tick_schedule.compute_tick_meta([tick_state], walk_sec)
        payload = {
          "name": persona_name,
          "seq": seq,
          "movement": list(next_tile),
          "pronunciatio": pronunciatio,
          "description": description,
          "chat": chat,
          "execute_duration": meta["execute_duration"],
          "walk_tile_seconds": walk_sec,
          "tick_mode": meta["tick_mode"],
          "game_time_hm": curr_time.strftime("%H:%M"),
          "curr_time": curr_time.strftime("%B %d, %Y, %H:%M:%S"),
        }
        self._write_persona_movement(persona_name, payload)
        wait = meta["real_wait_seconds"]

        try:
          snap = persona_trace.build_snapshot(persona, payload, curr_time)
          runtime_status.publish_persona_trace(persona_name, snap)
          act = snap.get("decision", {}).get("current_action") or ""
          runtime_status.log_persona_event(
            persona_name, "INFO",
            f"[{meta['tick_mode']}] {act[:100]}")
        except Exception:
          pass

        if first_plan:
          if not getattr(persona.scratch, "bootstrap_done", False):
            runtime_status.init_persona_done(persona_name)
            self._note_first_plan_done()
          first_plan = False
      except Exception as exc:
        runtime_status.log_event(
          "ERROR", f"{persona_name} 独立循环异常：{exc}")
        runtime_status.log_persona_event(
          persona_name, "ERROR", f"循环异常：{exc}")
        if first_plan:
          try:
            runtime_status.init_persona_failed(persona_name, str(exc))
            p = self.personas.get(persona_name)
            if p and not getattr(p.scratch, "bootstrap_done", False):
              runtime_status.init_persona_done(persona_name)
              self._note_first_plan_done()
          except Exception:
            pass
          first_plan = False
        wait = real_seconds_per_step
      # Interruptible per-NPC pace: chat fast, walking medium, idle slow.
      self._stop_event.wait(timeout=max(0.05, wait))

  def _note_first_plan_done(self):
    with self._world_lock:
      self._first_plan_done += 1
      done = self._first_plan_done
      total = len(self.personas)
    if total and done >= total:
      runtime_status.finish_init("所有居民已生成初始计划，仿真运行中")

  def _orchestrator_loop(self, generation):
    """
    STL detective layer, decoupled from NPC pacing. Processes the inbox and
    refreshes the HUD frequently; runs conspire + full state publish at the
    baseline cadence so LLM-driven conspiracy stays as rare as before.
    """
    from game.orchestrator import on_tick_start, on_tick_end, publish_state
    last_slow = 0.0
    while not self._stop_event.is_set() and generation == self._session_gen:
      # Each concern is isolated so a failure in one (e.g. STL publish) never
      # blocks the game clock or the baseline detective tick.
      try:
        on_tick_start(self)
      except Exception as exc:
        runtime_status.log_event("ERROR", f"inbox 处理异常：{exc}")
      self._write_live_clock()
      runtime_status.flush_llm_stats_file()
      try:
        publish_state(self)
      except Exception:
        pass
      now = time.time()
      if now - last_slow >= real_seconds_per_step:
        last_slow = now
        self.step += 1
        try:
          runtime_status.update_sim_debug(
            step=self.step,
            game_time=self.curr_time.strftime("%B %d, %Y, %H:%M:%S"),
            game_time_hm=self.curr_time.strftime("%H:%M"),
            agent_count=len(self.personas),
            sec_per_step=self.sec_per_step,
            status="running")
          on_tick_end(self)
        except Exception as exc:
          runtime_status.log_event("ERROR", f"orchestrator tick 异常：{exc}")
      self._stop_event.wait(timeout=0.5)

  def _start_session_threads(self):
    import random
    try:
      from utils import (
        game_start_wait_seconds,
        persona_start_delay_max_seconds,
        walk_tile_seconds_min,
        walk_tile_seconds_max,
      )
    except ImportError:
      game_start_wait_seconds = 3.0
      persona_start_delay_max_seconds = 10.0
      walk_tile_seconds_min = 0.28
      walk_tile_seconds_max = 0.52

    self._session_gen += 1
    gen = self._session_gen
    self._stop_event.clear()
    self._obj_cleanup = {}
    self._persona_seq = {}
    self._first_plan_done = 0
    self._persona_walk_speed = {}
    self._persona_move_unlock = {}
    session_base = time.time() + max(0.0, game_start_wait_seconds)
    lo = min(walk_tile_seconds_min, walk_tile_seconds_max)
    hi = max(walk_tile_seconds_min, walk_tile_seconds_max)
    for name in self.personas:
      self._persona_walk_speed[name] = random.uniform(lo, hi)
      self._persona_move_unlock[name] = (
        session_base + random.uniform(0.0, persona_start_delay_max_seconds))
    self._reset_realtime_clock()
    # Ensure STL dirs exist at the cwd-relative path so the orchestrator's
    # publish_state / inbox handling never fails on a missing folder.
    sim_folder = f"{fs_storage}/{self.sim_code}"
    for sub in ("stl_inbox", "stl_outbox"):
      try:
        os.makedirs(f"{sim_folder}/{sub}", exist_ok=True)
      except OSError:
        pass
    # Clear any stale per-NPC movement files from a previous roster.
    mv_dir = f"{sim_folder}/movement_live"
    try:
      if os.path.isdir(mv_dir):
        for name in os.listdir(mv_dir):
          if name.endswith(".json") or name.endswith(".tmp"):
            try:
              os.remove(os.path.join(mv_dir, name))
            except OSError:
              pass
      else:
        os.makedirs(mv_dir, exist_ok=True)
    except OSError:
      pass

    runtime_status.begin_init(
      len(self.personas), "正在准备案件与居民日程…")
    runtime_status.sync_llm_configured()
    self._persona_threads = {}
    for name in list(self.personas.keys()):
      thread = threading.Thread(
        target=self._persona_loop, args=(name, gen),
        name=f"npc-{name}", daemon=True)
      self._persona_threads[name] = thread
      thread.start()
    self._orchestrator_thread = threading.Thread(
      target=self._orchestrator_loop, args=(gen,),
      name="stl-orchestrator", daemon=True)
    self._orchestrator_thread.start()
    runtime_status.log_event(
      "INFO", f"已启动 {len(self._persona_threads)} 个独立居民循环 "
              f"+ 1 个调度线程（会话 #{gen}）")

  def _stop_session_threads(self):
    self._stop_event.set()
    threads = list(self._persona_threads.values())
    if self._orchestrator_thread:
      threads.append(self._orchestrator_thread)
    for thread in threads:
      try:
        thread.join(timeout=5.0)
      except RuntimeError:
        pass
    self._persona_threads = {}
    self._orchestrator_thread = None

  def run_realtime_loop(self):
    print("Live realtime mode (per-NPC independent loops) is ON.")
    print("Open the map: http://localhost:8000/simulator/ -> Enter World")
    print(f"Each NPC runs its own cognitive loop; continuous game clock: "
          f"{real_seconds_per_step}s real = 1 game minute "
          f"({self._game_speed:.0f}×). Slow NPCs no longer block others.")
    print("Press Ctrl+C to stop. Progress is NOT saved.\n---")
    self._start_session_threads()
    try:
      while True:
        time.sleep(0.5)
        # A new web-launcher game always writes a fresh session_token; restart
        # the per-NPC loops only on that change. <_maybe_reset_for_new_session>
        # updates _runtime_session_token and reloads the roster, so the guard
        # will not busy-loop even if some personas fail to reload.
        token = self._read_session_token()
        if token and token != self._runtime_session_token:
          runtime_status.log_event(
            "INFO", "检测到新游戏会话，重启居民独立循环 …")
          self._stop_session_threads()
          self._maybe_reset_for_new_session()
          self._start_session_threads()
    except KeyboardInterrupt:
      print("\nRealtime loop stopping ...")
      self._stop_session_threads()
      if not persist_saves:
        self._cleanup_live_session()


  def open_server(self): 
    """
    Open up an interactive terminal prompt that lets you run the simulation 
    step by step and probe agent state. 

    INPUT 
      None
    OUTPUT
      None
    """
    print ("Note: The agents in this simulation package are computational")
    print ("constructs powered by generative agents architecture and LLM. We")
    print ("clarify that these agents lack human-like agency, consciousness,")
    print ("and independent decision-making.\n---")

    if realtime_mode:
      self.run_realtime_loop()
      return

    # <sim_folder> points to the current simulation folder.
    sim_folder = f"{fs_storage}/{self.sim_code}"

    while True: 
      sim_command = input("Enter option: ")
      sim_command = sim_command.strip()
      ret_str = ""

      try: 
        if sim_command.lower() in ["f", "fin", "finish", "save and finish"]: 
          # Finishes the simulation environment and saves the progress. 
          # Example: fin
          self.save()
          break

        elif sim_command.lower() == "start path tester mode": 
          # Starts the path tester and removes the currently forked sim files.
          # Note that once you start this mode, you need to exit out of the
          # session and restart in case you want to run something else. 
          shutil.rmtree(sim_folder) 
          self.start_path_tester_server()

        elif sim_command.lower() == "exit": 
          # Finishes the simulation environment but does not save the progress
          # and erases all saved data from current simulation. 
          # Example: exit 
          shutil.rmtree(sim_folder) 
          break 

        elif sim_command.lower() == "save": 
          # Saves the current simulation progress. 
          # Example: save
          self.save()

        elif sim_command[:3].lower() == "run": 
          # Runs the number of steps specified in the prompt.
          # Example: run 1000
          int_count = int(sim_command.split()[-1])
          rs.start_server(int_count)

        elif ("print persona schedule" 
              in sim_command[:22].lower()): 
          # Print the decomposed schedule of the persona specified in the 
          # prompt.
          # Example: print persona schedule Isabella Rodriguez
          ret_str += (self.personas[" ".join(sim_command.split()[-2:])]
                      .scratch.get_str_daily_schedule_summary())

        elif ("print all persona schedule" 
              in sim_command[:26].lower()): 
          # Print the decomposed schedule of all personas in the world. 
          # Example: print all persona schedule
          for persona_name, persona in self.personas.items(): 
            ret_str += f"{persona_name}\n"
            ret_str += f"{persona.scratch.get_str_daily_schedule_summary()}\n"
            ret_str += f"---\n"

        elif ("print hourly org persona schedule" 
              in sim_command.lower()): 
          # Print the hourly schedule of the persona specified in the prompt.
          # This one shows the original, non-decomposed version of the 
          # schedule.
          # Ex: print persona schedule Isabella Rodriguez
          ret_str += (self.personas[" ".join(sim_command.split()[-2:])]
                      .scratch.get_str_daily_schedule_hourly_org_summary())

        elif ("print persona current tile" 
              in sim_command[:26].lower()): 
          # Print the x y tile coordinate of the persona specified in the 
          # prompt. 
          # Ex: print persona current tile Isabella Rodriguez
          ret_str += str(self.personas[" ".join(sim_command.split()[-2:])]
                      .scratch.curr_tile)

        elif ("print persona chatting with buffer" 
              in sim_command.lower()): 
          # Print the chatting with buffer of the persona specified in the 
          # prompt.
          # Ex: print persona chatting with buffer Isabella Rodriguez
          curr_persona = self.personas[" ".join(sim_command.split()[-2:])]
          for p_n, count in curr_persona.scratch.chatting_with_buffer.items(): 
            ret_str += f"{p_n}: {count}"

        elif ("print persona associative memory (event)" 
              in sim_command.lower()):
          # Print the associative memory (event) of the persona specified in
          # the prompt
          # Ex: print persona associative memory (event) Isabella Rodriguez
          ret_str += f'{self.personas[" ".join(sim_command.split()[-2:])]}\n'
          ret_str += (self.personas[" ".join(sim_command.split()[-2:])]
                                       .a_mem.get_str_seq_events())

        elif ("print persona associative memory (thought)" 
              in sim_command.lower()): 
          # Print the associative memory (thought) of the persona specified in
          # the prompt
          # Ex: print persona associative memory (thought) Isabella Rodriguez
          ret_str += f'{self.personas[" ".join(sim_command.split()[-2:])]}\n'
          ret_str += (self.personas[" ".join(sim_command.split()[-2:])]
                                       .a_mem.get_str_seq_thoughts())

        elif ("print persona associative memory (chat)" 
              in sim_command.lower()): 
          # Print the associative memory (chat) of the persona specified in
          # the prompt
          # Ex: print persona associative memory (chat) Isabella Rodriguez
          ret_str += f'{self.personas[" ".join(sim_command.split()[-2:])]}\n'
          ret_str += (self.personas[" ".join(sim_command.split()[-2:])]
                                       .a_mem.get_str_seq_chats())

        elif ("print persona spatial memory" 
              in sim_command.lower()): 
          # Print the spatial memory of the persona specified in the prompt
          # Ex: print persona spatial memory Isabella Rodriguez
          self.personas[" ".join(sim_command.split()[-2:])].s_mem.print_tree()

        elif ("print current time" 
              in sim_command[:18].lower()): 
          # Print the current time of the world. 
          # Ex: print current time
          ret_str += f'{self.curr_time.strftime("%B %d, %Y, %H:%M:%S")}\n'
          ret_str += f'steps: {self.step}'

        elif ("print tile event" 
              in sim_command[:16].lower()): 
          # Print the tile events in the tile specified in the prompt 
          # Ex: print tile event 50, 30
          cooordinate = [int(i.strip()) for i in sim_command[16:].split(",")]
          for i in self.maze.access_tile(cooordinate)["events"]: 
            ret_str += f"{i}\n"

        elif ("print tile details" 
              in sim_command.lower()): 
          # Print the tile details of the tile specified in the prompt 
          # Ex: print tile event 50, 30
          cooordinate = [int(i.strip()) for i in sim_command[18:].split(",")]
          for key, val in self.maze.access_tile(cooordinate).items(): 
            ret_str += f"{key}: {val}\n"

        elif ("call -- analysis" 
              in sim_command.lower()): 
          # Starts a stateless chat session with the agent. It does not save 
          # anything to the agent's memory. 
          # Ex: call -- analysis Isabella Rodriguez
          persona_name = sim_command[len("call -- analysis"):].strip() 
          self.personas[persona_name].open_convo_session("analysis")

        elif ("call -- load history" 
              in sim_command.lower()): 
          curr_file = maze_assets_loc + "/" + sim_command[len("call -- load history"):].strip() 
          # call -- load history the_ville/agent_history_init_n3.csv

          rows = read_file_to_list(curr_file, header=True, strip_trail=True)[1]
          clean_whispers = []
          for row in rows: 
            agent_name = row[0].strip() 
            whispers = row[1].split(";")
            whispers = [whisper.strip() for whisper in whispers]
            for whisper in whispers: 
              clean_whispers += [[agent_name, whisper]]

          load_history_via_whisper(self.personas, clean_whispers)

        print (ret_str)

      except:
        traceback.print_exc()
        print ("Error.")
        pass


if __name__ == '__main__':
  active_sim_file = f"{fs_temp_storage}/active_sim.json"
  origin = default_fork_sim
  target = live_sim_code if realtime_mode else default_new_sim

  if os.path.isfile(active_sim_file):
    with open(active_sim_file, encoding="utf-8") as json_file:
      active = json.load(json_file)
    origin = active.get("fork_sim_code", origin)
    target = active.get("sim_code", target)
    print("Using simulation selected in web launcher:")
    print(f"  fork simulation: {origin}")
    print(f"  new simulation:  {target}")
  elif realtime_mode:
    print("Live realtime mode:")
    print(f"  fork simulation: {origin}")
    print(f"  session:         {target}")
    print("  Tip: open http://localhost:8000/simulator/ and click Start New Game")
  else:
    origin_input = input(
      f"Enter the name of the forked simulation [{default_fork_sim}]: ").strip()
    origin = origin_input or default_fork_sim

    target_input = input(
      f"Enter the name of the new simulation [{default_new_sim}]: ").strip()
    target = target_input or default_new_sim

    print(f"Using fork simulation: {origin}")
    print(f"Using new simulation: {target}")

  rs = ReverieServer(origin, target)
  rs.open_server()




















































