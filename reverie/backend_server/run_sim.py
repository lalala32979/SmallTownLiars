"""
Headless simulation runner for local development.
Starts ReverieServer and emulates the frontend process/update loop.
"""
import json
import os
import sys
import threading
import time

import requests

from reverie import ReverieServer
from utils import fs_storage

ORIGIN = "base_the_ville_isabella_maria_klaus"
TARGET = "live-run-20260703"
STEPS = 1
BASE_URL = "http://127.0.0.1:8000"


def emulate_frontend(sim_code, sim_folder, stop_event):
  with open(f"{sim_folder}/environment/0.json") as infile:
    env = json.load(infile)

  step = 0
  synced = 0

  while not stop_event.is_set() and synced < STEPS:
    update_resp = requests.post(
      f"{BASE_URL}/update_environment/",
      json={"step": step, "sim_code": sim_code},
      timeout=10,
    )
    movement = update_resp.json()

    if movement.get("<step>") == step:
      for name, info in movement.get("persona", {}).items():
        if "movement" in info:
          env[name]["x"] = info["movement"][0]
          env[name]["y"] = info["movement"][1]
      step += 1
      synced += 1
      print(f"[frontend] synced movement for step {step - 1}")
    else:
      requests.post(
        f"{BASE_URL}/process_environment/",
        json={"step": step, "sim_code": sim_code, "environment": env},
        timeout=10,
      )

    time.sleep(0.5)


def main():
  if len(sys.argv) > 1:
    global STEPS
    STEPS = int(sys.argv[1])

  sim_folder = f"{fs_storage}/{TARGET}"
  if os.path.exists(sim_folder):
    print(f"Reusing simulation folder: {TARGET}")
  else:
    print(f"Creating simulation: {TARGET} from {ORIGIN}")

  rs = ReverieServer(ORIGIN, TARGET)
  stop_event = threading.Event()
  frontend_thread = threading.Thread(
    target=emulate_frontend,
    args=(TARGET, sim_folder, stop_event),
    daemon=True,
  )
  frontend_thread.start()

  print(f"Running {STEPS} simulation step(s)...")
  rs.start_server(STEPS)
  stop_event.set()
  frontend_thread.join(timeout=5)
  print("Simulation finished.")


if __name__ == "__main__":
  main()
