# Small Town Liars — Progress v2

| Sprint | Status | Notes |
|--------|--------|-------|
| S0 LLM Adapter | Done | `game/llm_meter.py`, `game/llm_provider.py`, `.env.example` |
| S1 Scenario | Done | `game/models.py`, `game/scenario.py`, `orchestrator_hook.attach` |
| S2 NPC | Done | `converse.py`, `persona.py`, `npc_ops.py`, prompts |
| S3 Orchestrator | Done | `orchestrator.py`, reverie hooks, Django API |
| S4 UI | Done | `/detective_start/`, HUD in `home.html`, accusation page |
| S5 Script | Done | `scenarios/night_at_the_bar.json`, `npc_scripts.py` |
| S6 Deliver | Done | README, INTERFACE_CONTRACT, demo script |

Verify:

```bash
cd reverie/backend_server
pytest game/tests/ -v
python -m game.scenario --seed 42
```
