"""Open the live simulator map (uses active_sim from web launcher)."""
import json
import os
import sys
import webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
TS = os.path.join(ROOT, "environment", "frontend_server", "temp_storage")
ACTIVE_FILE = os.path.join(TS, "active_sim.json")


def main():
  if not os.path.isfile(ACTIVE_FILE):
    print("[ERROR] No live session. Open http://localhost:8000/simulator/")
    print("        Click 'Start New Game' first.")
    return 1

  with open(ACTIVE_FILE, encoding="utf-8") as infile:
    active = json.load(infile)

  sim_code = active.get("sim_code", "live_session")
  step = active.get("step", 0)

  with open(os.path.join(TS, "curr_sim_code.json"), "w", encoding="utf-8") as outfile:
    json.dump({"sim_code": sim_code}, outfile, indent=2)
  with open(os.path.join(TS, "curr_step.json"), "w", encoding="utf-8") as outfile:
    json.dump({"step": step}, outfile, indent=2)

  print(f"[OK] live session={sim_code} step={step}")
  webbrowser.open("http://localhost:8000/simulator_home")
  return 0


if __name__ == "__main__":
  sys.exit(main())
