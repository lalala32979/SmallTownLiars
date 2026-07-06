"""
Author: Joon Sung Park (joonspk@stanford.edu)
File: views.py
"""
import os
import string
import random
import json
from os import listdir

import datetime
from django.shortcuts import render, redirect, HttpResponseRedirect
from django.http import HttpResponse, JsonResponse
from django.utils.http import urlquote
from global_methods import *

from django.contrib.staticfiles.templatetags.staticfiles import static
from .models import *
import sim_manager


def _read_active_sim():
  if os.path.isfile(sim_manager.ACTIVE_SIM_FILE):
    with open(sim_manager.ACTIVE_SIM_FILE, encoding="utf-8") as infile:
      return json.load(infile)
  return None


def _session_token_from_active():
  active = _read_active_sim() or {}
  return str(active.get("session_token") or "")


def landing(request):
  return redirect("simulator_launcher")


def simulator_launcher(request):
  mode = request.GET.get("mode", "detective")
  if mode not in ("live", "detective"):
    mode = "detective"
  context = {
    "agent_min": sim_manager.MIN_AGENT_COUNT,
    "agent_max": sim_manager.MAX_AGENT_COUNT,
    "agent_default": sim_manager.DEFAULT_AGENT_COUNT,
    "game_mode": mode,
    "llm": sim_manager.read_llm_runtime_for_ui(),
    "provider_presets": sim_manager.provider_presets_for_ui(),
    "message": request.GET.get("message", ""),
    "error": request.GET.get("error", ""),
    "active_sim": _read_active_sim(),
    "real_seconds_per_step": sim_manager.LIVE_REAL_SECONDS_PER_STEP,
  }
  template = "simulator/launcher.html"
  return render(request, template, context)


def _apply_launcher_llm_config(request):
  provider = request.POST.get("llm_provider", "openrouter")
  api_key = request.POST.get("api_key", "")
  model_id = request.POST.get("model_id", "")
  return sim_manager.apply_llm_runtime_config(provider, api_key, model_id)


def _launcher_llm_fields(request):
  return (
    request.POST.get("llm_provider", "openrouter"),
    request.POST.get("api_key", ""),
    request.POST.get("model_id", ""),
  )


def simulator_verify_llm(request):
  if request.method != "POST":
    return JsonResponse({"ok": False, "message": "请使用 POST"}, status=405)
  provider, api_key, model_id = _launcher_llm_fields(request)
  result = sim_manager.verify_llm_config(provider, api_key, model_id)
  status = 200 if result.get("ok") else 400
  return JsonResponse(result, status=status)


def simulator_play(request):
  if request.method != "POST":
    return redirect("simulator_launcher")

  agent_count = request.POST.get(
    "agent_count", str(sim_manager.DEFAULT_AGENT_COUNT))
  game_mode = request.POST.get("game_mode", "detective")
  provider, api_key, model_id = _launcher_llm_fields(request)
  try:
    verify = sim_manager.verify_llm_config(provider, api_key, model_id)
    if not verify.get("ok"):
      return redirect("/simulator/?error=" + urlquote(verify.get("message", "API 验证失败")))
    _apply_launcher_llm_config(request)
    if game_mode == "detective":
      sim_manager.reset_detective_session(agent_count)
      return redirect("detective_play")
    sim_manager.reset_live_session(agent_count)
    return redirect("/simulator_home")
  except ValueError as exc:
    return redirect("/simulator/?error=" + urlquote(str(exc)))
  except OSError as exc:
    msg = "无法重置 live_session，请先运行 stop_all.bat 关闭旧进程后再试：" + str(exc)
    return redirect("/simulator/?error=" + urlquote(msg))
  except Exception as exc:
    return redirect("/simulator/?error=" + urlquote(str(exc)))


def _load_persona_init_pos(sim_code):
  init_file = f"storage/{sim_code}/init_positions.json"
  if os.path.isfile(init_file):
    with open(init_file, encoding="utf-8") as json_file:
      persona_init_pos_dict = json.load(json_file)
    return [[key, val["x"], val["y"]] for key, val in persona_init_pos_dict.items()]

  persona_names_set = set()
  for i in find_filenames(f"storage/{sim_code}/personas", ""):
    x = i.split("/")[-1].strip()
    if x[0] != ".":
      persona_names_set.add(x)

  file_count = []
  for i in find_filenames(f"storage/{sim_code}/environment", ".json"):
    x = i.split("/")[-1].strip()
    if x[0] != ".":
      file_count += [int(x.split(".")[0])]
  if not file_count:
    raise ValueError(f"仿真 {sim_code} 缺少初始位置数据")

  curr_json = f'storage/{sim_code}/environment/{str(max(file_count))}.json'
  with open(curr_json, encoding="utf-8") as json_file:
    persona_init_pos_dict = json.load(json_file)

  persona_init_pos = []
  for key, val in persona_init_pos_dict.items():
    if key in persona_names_set:
      persona_init_pos += [[key, val["x"], val["y"]]]
  return persona_init_pos


def _build_persona_ui_context(persona_names):
  persona_name_list = [p[0] for p in persona_names]
  persona_skins = sim_manager.assign_random_skins(persona_name_list)
  try:
    pl = _import_persona_locale()
    label_fn = pl.persona_label
    labels_map = pl.persona_labels_map(persona_name_list)
  except (ImportError, OSError, ValueError):
    label_fn = lambda n: n
    labels_map = {n: n for n in persona_name_list}
  persona_entries = []
  for p_name, p_os in persona_names:
    persona_entries.append({
      "name": p_name,
      "display_name": label_fn(p_name),
      "underscore": p_os,
      "skin": persona_skins.get(p_name, p_os),
    })
  return {
    "persona_entries": persona_entries,
    "persona_skins": persona_skins,
    "persona_labels_json": json.dumps(labels_map, ensure_ascii=False),
    "loaded_skins": sorted(set(persona_skins.values())),
  }


def _project_root():
  # translator/views.py -> .../environment/frontend_server/translator
  return os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))


def _import_persona_locale():
  import sys
  backend = os.path.join(_project_root(), "reverie", "backend_server")
  if backend not in sys.path:
    sys.path.insert(0, backend)
  from game import persona_locale
  return persona_locale


def _import_apply_accuse():
  import sys
  backend = os.path.join(_project_root(), "reverie", "backend_server")
  if backend not in sys.path:
    sys.path.insert(0, backend)
  from game.accuse_resolve import apply_accuse
  return apply_accuse


def _scenario_json_path(scenario_id):
  return os.path.join(
    _project_root(), "reverie", "backend_server", "game", "scenarios",
    f"{scenario_id}.json")


def _sim_case_path(sim_code):
  return os.path.join("storage", sim_code, "stl_case.json")


def _case_briefing_ready(sc, page1, page2, sim_code):
  if not page2:
    return False
  story = (sc.get("briefing_story") or "").strip()
  content_ok = len(story) >= 40 or len(page1) > 120
  if not content_ok:
    return False
  active = _read_active_sim()
  scenario_id = (active or {}).get("scenario_id", "random")
  if scenario_id in ("random", "dynamic"):
    return os.path.isfile(_sim_case_path(sim_code))
  return True


def _load_sim_case(sim_code):
  fallback_id = "night_at_the_bar"
  fallback = {
    "title": "昨夜的酒吧",
    "one_liner": "案件加载中…",
    "victim": "Marcus Vale",
    "murder_location": "The Rose and Crown Pub",
    "motive_options": [
      {"key": "blackmail", "text": "债务/勒索灭口"},
      {"key": "revenge", "text": "复仇"},
      {"key": "jealousy", "text": "情感嫉妒"},
    ],
    "method_options": [
      {"key": "poison", "text": "毒药"},
      {"key": "stab", "text": "刀刺"},
    ],
    "search_button_short": "搜酒吧",
  }
  path = _sim_case_path(sim_code)
  if os.path.isfile(path):
    try:
      with open(path, encoding="utf-8") as infile:
        return json.load(infile)
    except (OSError, ValueError, json.JSONDecodeError):
      pass
  active = _read_active_sim()
  scenario_id = (active or {}).get("scenario_id", "random")
  if scenario_id in ("random", "dynamic"):
    return fallback
  preset_path = _scenario_json_path(fallback_id if scenario_id == fallback_id else scenario_id)
  if os.path.isfile(preset_path):
    try:
      with open(preset_path, encoding="utf-8") as infile:
        return json.load(infile)
    except (OSError, ValueError, json.JSONDecodeError):
      pass
  return fallback


def _load_scenario_pools():
  pools_path = os.path.join(
    _project_root(), "reverie", "backend_server", "game", "scenario_pools.json")
  try:
    if os.path.isfile(pools_path):
      with open(pools_path, encoding="utf-8") as infile:
        return json.load(infile)
  except (OSError, ValueError, json.JSONDecodeError):
    pass
  return {}


def _import_location_locale():
  import sys
  backend = os.path.join(_project_root(), "reverie", "backend_server")
  if backend not in sys.path:
    sys.path.insert(0, backend)
  from game import location_locale
  return location_locale


def _location_label_from_pools(location_id):
  search_short = "搜现场"
  label = location_id
  try:
    loc = _import_location_locale()
    label = loc.location_label(location_id)
    search_short = loc.location_search_short(location_id)
  except (ImportError, OSError, ValueError):
    try:
      for entry in _load_scenario_pools().get("locations", []):
        if entry.get("id") == location_id:
          label = entry.get("label", location_id)
          search_short = entry.get("search_button_short", search_short)
          break
    except (OSError, ValueError, json.JSONDecodeError):
      pass
  return label, search_short


def _import_search_scene():
  import sys
  backend = os.path.join(_project_root(), "reverie", "backend_server")
  if backend not in sys.path:
    sys.path.insert(0, backend)
  from game import search_scene
  return search_scene


def _search_locations_from_pools(murder_location=""):
  try:
    return _import_search_scene().search_location_options(murder_location)
  except (ImportError, OSError, ValueError):
    return []


def _briefing_copy_path(name):
  return os.path.join(
    _project_root(), "reverie", "backend_server", "game", "copy", name)


_BRIEFING_PAGE2_FALLBACK = """【你的目标】

1. 指认真凶 —— 找出对死者下手的那个人。
2. 弄清动机 —— 他/她为何要这么做。
3. 还原手法 —— 作案方式是什么。

【基本操作】

移动：方向键走动，拖拽平移地图，小地图可点击定位。
询问：右侧居民卡片点「询问」，可选话题或自由追问。
搜证：侧栏搜证按钮，在案发相关地点搜查物证。
推进时间：点「结束时段」进入下一时段。
指认：点「指认凶手」，选择嫌疑人、动机与手法后提交。

【提示】

证词可能撒谎，物证更值得核对。游戏内只有三天期限。
准备好了就关闭本页，开始查案。
"""


def _load_briefing_page2():
  p2_path = _briefing_copy_path("briefing_page2.txt")
  if os.path.isfile(p2_path):
    try:
      with open(p2_path, encoding="utf-8") as infile:
        text = infile.read().strip()
        if text:
          return text
    except OSError:
      pass
  return _BRIEFING_PAGE2_FALLBACK


def _format_briefing_page1(sc):
  loc = sc.get("murder_location", "The Rose and Crown Pub")
  loc_label, _ = _location_label_from_pools(loc)
  story = (sc.get("briefing_story") or "").strip()
  if not story:
    story = "\n\n".join(
      p for p in [sc.get("one_liner", ""), sc.get("victim_backstory", "")]
      if p).strip() or sc.get("one_liner", "一起命案震动小镇。")
  fields = {
    "title": sc.get("title", "谜案"),
    "briefing_story": story,
    "one_liner": sc.get("one_liner", ""),
    "victim": sc.get("victim", "死者"),
    "location_label": loc_label,
    "murder_time": sc.get("murder_time", "近日夜间"),
  }
  try:
    pl = _import_persona_locale()
    fields["victim"] = pl.persona_label(fields["victim"])
  except (ImportError, OSError, ValueError):
    pass
  p1_path = _briefing_copy_path("briefing_page1.txt")
  if os.path.isfile(p1_path):
    try:
      with open(p1_path, encoding="utf-8") as infile:
        return infile.read().format(**fields)
    except (OSError, KeyError, ValueError):
      pass
  return (
    f"【{fields['title']}】\n\n{story}\n\n"
    f"死者：{fields['victim']}\n"
    f"案发地点：{fields['location_label']}\n"
    f"案发时间：{fields['murder_time']}"
  )


def _detective_briefing_pages(sim_code):
  sc = _load_sim_case(sim_code)
  page1 = _format_briefing_page1(sc)
  page2 = _load_briefing_page2()
  return {
    "briefing_page1": page1,
    "briefing_page2": page2,
  }


def _detective_case_context(sim_code):
  sc = _load_sim_case(sim_code)
  loc = sc.get("murder_location", "The Rose and Crown Pub")
  loc_label, search_short = _location_label_from_pools(loc)
  return {
    "case_title": sc.get("title", "谜案"),
    "case_one_liner": sc.get("one_liner", ""),
    "murder_location": loc,
    "murder_location_label": loc_label,
    "murder_time": sc.get("murder_time", ""),
    "search_location_id": loc,
    "search_button_label": search_short,
    "search_locations": _search_locations_from_pools(loc),
  }


def _detective_accusation_context(sim_code=None):
  if not sim_code:
    active = _read_active_sim()
    sim_code = active.get("sim_code") if active else None
  sc = _load_sim_case(sim_code) if sim_code else {}
  fallback = {
    "accusation_victim": "Marcus Vale",
    "motive_options": [
      {"key": "blackmail", "text": "债务/勒索灭口"},
      {"key": "revenge", "text": "复仇"},
      {"key": "jealousy", "text": "情感嫉妒"},
    ],
    "method_options": [
      {"key": "poison", "text": "毒药"},
      {"key": "stab", "text": "刀刺"},
    ],
  }
  if not sc:
    return fallback
  victim = sc.get("victim", fallback["accusation_victim"])
  victim_label = victim
  try:
    victim_label = _import_persona_locale().persona_label(victim)
  except (ImportError, OSError, ValueError):
    pass
  return {
    "accusation_victim": victim,
    "accusation_victim_label": victim_label,
    "motive_options": sc.get("motive_options", fallback["motive_options"]),
    "method_options": sc.get("method_options", fallback["method_options"]),
  }


def home(request):
  f_curr_sim_code = "temp_storage/curr_sim_code.json"
  f_curr_step = "temp_storage/curr_step.json"

  if not check_if_file_exists(f_curr_step): 
    context = {}
    template = "home/error_start_backend.html"
    return render(request, template, context)

  with open(f_curr_sim_code) as json_file:  
    sim_code = json.load(json_file)["sim_code"]
  
  with open(f_curr_step) as json_file:  
    step = json.load(json_file)["step"]

  os.remove(f_curr_step)

  persona_names = []
  persona_names_set = set()
  for i in find_filenames(f"storage/{sim_code}/personas", ""): 
    x = i.split("/")[-1].strip()
    if x[0] != ".": 
      persona_names += [[x, x.replace(" ", "_")]]
      persona_names_set.add(x)

  all_init_pos = _load_persona_init_pos(sim_code)
  persona_init_pos = [pos for pos in all_init_pos if pos[0] in persona_names_set]

  context = {"sim_code": sim_code,
             "step": step, 
             "persona_names": persona_names,
             **_build_persona_ui_context(persona_names),
             "persona_init_pos": persona_init_pos,
             "mode": "simulate",
             "session_token": _session_token_from_active()}
  template = "home/home.html"
  return render(request, template, context)


def path_tester(request):
  context = {}
  template = "path_tester/path_tester.html"
  return render(request, template, context)


def process_environment(request):
  data = json.loads(request.body)
  step = data["step"]
  sim_code = data["sim_code"]
  environment = data["environment"]

  with open(f"storage/{sim_code}/environment/{step}.json", "w") as outfile:
    outfile.write(json.dumps(environment, indent=2))

  return HttpResponse("received")


def update_environment(request):
  data = json.loads(request.body)
  step = data["step"]
  sim_code = data["sim_code"]

  response_data = {"<step>": -1}
  if (check_if_file_exists(f"storage/{sim_code}/movement/{step}.json")):
    with open(f"storage/{sim_code}/movement/{step}.json") as json_file:
      response_data = json.load(json_file)
      response_data["<step>"] = step
    if step == 0:
      init_payload = _read_init_progress()
      if init_payload:
        response_data["init"] = init_payload
  elif step == 0:
    init_payload = _read_init_progress()
    if init_payload:
      response_data["init"] = init_payload

  return JsonResponse(response_data)


def _read_init_progress():
  path = "temp_storage/init_progress.json"
  if os.path.isfile(path):
    try:
      with open(path, encoding="utf-8") as infile:
        return json.load(infile)
    except (ValueError, OSError):
      pass
  return None


def process_environment_live(request):
  """前端上报各 sprite 位置，写入 environment_live.json。"""
  data = json.loads(request.body)
  sim_code = data["sim_code"]
  environment = data["environment"]

  path = f"storage/{sim_code}/environment_live.json"
  tmp = path + ".tmp"
  with open(tmp, "w", encoding="utf-8") as outfile:
    outfile.write(json.dumps(environment, indent=2))
  os.replace(tmp, path)

  return HttpResponse("received")


def update_environment_live(request):
  """聚合 movement_live/*.json 供前端按 NPC 独立渲染。"""
  data = json.loads(request.body)
  sim_code = data["sim_code"]

  mv_dir = f"storage/{sim_code}/movement_live"
  personas = {}
  meta = {}
  if os.path.isdir(mv_dir):
    for fname in os.listdir(mv_dir):
      if not fname.endswith(".json"):
        continue
      fpath = os.path.join(mv_dir, fname)
      try:
        with open(fpath, encoding="utf-8") as json_file:
          entry = json.load(json_file)
      except (ValueError, OSError):
        continue
      if fname == "_clock.json":
        meta = entry
        continue
      name = entry.get("name")
      if name:
        personas[name] = entry

  response_data = {"personas": personas, "meta": meta}
  init_payload = _read_init_progress()
  if init_payload:
    response_data["init"] = init_payload

  return JsonResponse(response_data)


def simulator_status(request):
  """返回 temp_storage 中的运行日志与 LLM 统计。"""
  def _read_json(path, fallback):
    if os.path.isfile(path):
      try:
        with open(path, encoding="utf-8") as infile:
          return json.load(infile)
      except (ValueError, OSError):
        pass
    return fallback

  return JsonResponse({
    "log": _read_json("temp_storage/server_log.json", {"events": []}),
    "llm": _read_json("temp_storage/llm_stats.json", {
      "requests": 0,
      "failures": 0,
      "prompt_tokens": 0,
      "completion_tokens": 0,
      "total_tokens": 0,
      "elapsed_seconds": 0.0,
      "estimated_cost": 0.0,
      "recent": [],
      "analytics": {
        "configured": False,
        "by_type": [],
        "by_owner": [],
        "by_category": {"npc": 0, "world": 0},
      },
    }),
    "init": _read_json("temp_storage/init_progress.json", {
      "ready": False,
      "phase": "idle",
      "total": 0,
      "completed": 0,
      "percent": 0,
      "message": "等待开始…",
      "current": [],
      "in_progress": [],
      "llm_done": 0,
      "llm_total": 0,
    }),
    "debug": _read_json("temp_storage/sim_debug.json", {}),
  })


def simulator_persona_detail(request):
  """单 NPC 决策/LLM 调用 trace。"""
  name = (request.GET.get("name") or "").strip()
  if not name:
    return JsonResponse({"ok": False, "message": "缺少 name 参数"}, status=400)

  def _read_json(path, fallback):
    if os.path.isfile(path):
      try:
        with open(path, encoding="utf-8") as infile:
          return json.load(infile)
      except (ValueError, OSError):
        pass
    return fallback

  raw = _read_json("temp_storage/persona_traces.json", {"personas": {}})
  personas = raw.get("personas") or {}
  trace = personas.get(name)
  if trace is None:
    first = name.split()[0] if name else ""
    for key, val in personas.items():
      if key == name or key.startswith(first + " ") or first in key:
        trace = val
        name = key
        break
  if trace is None:
    trace = {}

  return JsonResponse({
    "ok": True,
    "name": name,
    "trace": trace,
    "updated_at": raw.get("updated_at", ""),
  })


def path_tester_update(request):
  data = json.loads(request.body)
  camera = data["camera"]

  with open(f"temp_storage/path_tester_env.json", "w") as outfile:
    outfile.write(json.dumps(camera, indent=2))

  return HttpResponse("received")


def _active_sim_code():
  active = _read_active_sim()
  return active.get("sim_code", "live_session") if active else "live_session"


def detective_start(request):
  return redirect("/simulator/?mode=detective")


def detective_replay(request):
  return redirect("/simulator/?mode=detective")


def detective_play(request):
  sim_code = _active_sim_code()
  f_curr_step = "temp_storage/curr_step.json"
  try:
    if not check_if_file_exists(f_curr_step):
      with open(f_curr_step, "w", encoding="utf-8") as outfile:
        json.dump({"step": 0}, outfile)
    with open(f_curr_step, encoding="utf-8") as json_file:
      step = json.load(json_file)["step"]
    if os.path.isfile(f_curr_step):
      os.remove(f_curr_step)

    persona_names = []
    personas_dir = f"storage/{sim_code}/personas"
    if os.path.isdir(personas_dir):
      for i in find_filenames(personas_dir, ""):
        x = i.split("/")[-1].strip()
        if x and x[0] != ".":
          persona_names.append([x, x.replace(" ", "_")])

    try:
      all_init = _load_persona_init_pos(sim_code)
      names_set = {p[0] for p in persona_names}
      persona_init_pos = [p for p in all_init if p[0] in names_set]
    except ValueError:
      persona_init_pos = []

    context = {
      "sim_code": sim_code,
      "step": step,
      "persona_names": persona_names,
      **_build_persona_ui_context(persona_names),
      **_detective_accusation_context(sim_code),
      **_detective_case_context(sim_code),
      **_detective_briefing_pages(sim_code),
      "persona_init_pos": persona_init_pos,
      "mode": "detective",
      "session_token": _session_token_from_active(),
    }
    return render(request, "home/home.html", context)
  except Exception as exc:
    return redirect("/simulator/?error=" + urlquote(
      "加载侦探地图失败，请 stop_all.bat 后重新 start.bat：" + str(exc)))


def detective_accusation(request, sim_code):
  return redirect("detective_home", sim_code=sim_code)


def detective_ending(request, sim_code):
  return render(request, "detective/ending.html", {"sim_code": sim_code})


def api_detective_new(request):
  if request.method != "POST":
    return JsonResponse({"ok": False, "error": "POST required"}, status=405)
  try:
    body = json.loads(request.body or "{}")
  except ValueError:
    body = {}
  agent_count = int(body.get("agent_count", sim_manager.DEFAULT_AGENT_COUNT))
  scenario_id = body.get("scenario_id", "random")
  payload = sim_manager.reset_detective_session(agent_count, scenario_id)
  return JsonResponse({"ok": True, "sim_code": payload["sim_code"]})


def api_detective_state(request):
  sim_code = request.GET.get("sim_code") or _active_sim_code()
  import stl_client
  state = stl_client.read_state(sim_code)
  return JsonResponse({"ok": True, "state": state, "sim_code": sim_code})


def api_detective_briefing(request):
  sim_code = request.GET.get("sim_code") or _active_sim_code()
  pages = _detective_briefing_pages(sim_code)
  sc = _load_sim_case(sim_code)
  page1 = pages.get("briefing_page1", "")
  page2 = pages.get("briefing_page2", "")
  ready = _case_briefing_ready(sc, page1, page2, sim_code)
  return JsonResponse({
    "ok": True,
    "sim_code": sim_code,
    "ready": ready,
    "briefing_story": sc.get("briefing_story", ""),
    "page1": page1,
    "page2": page2,
  })


def api_detective_briefing_ack(request):
  if request.method != "POST":
    return JsonResponse({"ok": False, "error": "POST required"}, status=405)
  try:
    body = json.loads(request.body or "{}")
  except ValueError:
    return JsonResponse({"ok": False, "error": "invalid json"}, status=400)
  sim_code = body.get("sim_code") or _active_sim_code()
  import stl_client
  stl_client.write_inbox(
    sim_code,
    "arrival",
    {"briefing_ack": True, "location": "briefing_complete"},
  )
  return JsonResponse({"ok": True, "sim_code": sim_code})


def api_detective_action(request):
  if request.method != "POST":
    return JsonResponse({"ok": False, "error": "POST required"}, status=405)
  try:
    body = json.loads(request.body or "{}")
  except ValueError:
    return JsonResponse({"ok": False, "error": "invalid json"}, status=400)
  sim_code = body.get("sim_code") or _active_sim_code()
  cmd_type = body.get("cmd_type") or body.get("action")
  if not cmd_type:
    return JsonResponse({"ok": False, "error": "cmd_type required"}, status=400)
  import stl_client
  payload = {k: v for k, v in body.items()
             if k not in ("sim_code", "cmd_type", "action")}
  timeout = 120.0 if cmd_type == "search_location" else 90.0
  resp = stl_client.call_reverie(sim_code, cmd_type, payload, timeout=timeout)
  return JsonResponse(resp)


def api_detective_accuse(request):
  if request.method != "POST":
    return JsonResponse({"ok": False, "error": "POST required"}, status=405)
  try:
    body = json.loads(request.body or "{}")
  except ValueError:
    return JsonResponse({"ok": False, "error": "invalid json"}, status=400)
  sim_code = body.get("sim_code") or _active_sim_code()
  import stl_client

  case = _load_sim_case(sim_code)
  state = stl_client.read_state(sim_code)
  if state.get("game_over"):
    return JsonResponse({"ok": False, "error": "游戏已结束"})

  try:
    apply_accuse = _import_apply_accuse()
    result, new_state = apply_accuse(case, state, body)
  except ValueError as exc:
    return JsonResponse({"ok": False, "error": str(exc)})
  except Exception as exc:
    return JsonResponse({"ok": False, "error": str(exc)})

  state_path = stl_client._sim_path(sim_code, "stl_outbox", "_state.json")
  merged = dict(state)
  merged.update(new_state)
  stl_client._atomic_write_json(state_path, merged)

  sync_body = {
    "state_patch": {
      "accuse_attempts": merged.get("accuse_attempts"),
      "accuse_history": merged.get("accuse_history"),
      "game_over": merged.get("game_over"),
      "accused_finalized": merged.get("accused_finalized"),
      "accuse_attempts_max": merged.get("accuse_attempts_max"),
      "accuse_attempts_left": merged.get("accuse_attempts_left"),
    },
  }
  if merged.get("game_over"):
    sync_body["game_phase"] = "END"
  stl_client.write_inbox(sim_code, "accuse_state_sync", sync_body)

  return JsonResponse({
    "ok": True,
    "cmd_type": "accuse",
    "payload": result,
  })


def api_detective_events(request):
  sim_code = request.GET.get("sim_code") or _active_sim_code()
  since = int(request.GET.get("since", 0))
  import stl_client
  events = stl_client.read_events(sim_code, since_line=since)
  return JsonResponse({"ok": True, "events": events, "sim_code": sim_code})


