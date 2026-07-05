# INTERFACE_CONTRACT v2.1

## Channels

- `storage/{sim}/stl_inbox/{cmd_type}_{cmd_id}.json` — Django → Reverie
- `storage/{sim}/stl_outbox/{cmd_id}.json` — Reverie → Django (read then unlink)
- `storage/{sim}/stl_outbox/_state.json` — global state snapshot
- `storage/{sim}/stl_outbox/_events.jsonl` — append-only world events

## Outbox envelope

```json
{
  "ok": true,
  "cmd_type": "ask",
  "cmd_id": "cmd_...",
  "payload": {},
  "error": "",
  "_meter_delta": {},
  "_meter_snapshot": {}
}
```

Only `game/responses.write_response()` may write outbox command files.

## cmd_type

| cmd | outbox | handler |
|-----|--------|---------|
| boot | yes | `scenario.generate_and_inject` |
| greet, ask, press, confront, link_evidence, accuse | yes | `game/npc_ops.py` |
| search_location, advance_time | yes | orchestrator / evidence / detective |
| arrival, place_bug | no | fire-and-forget |

## Boot payload whitelist (client-visible)

`case_id`, `victim`, `murder_location`, `murder_time`, `title`, `one_liner`

Never expose: `murderer`, full `npc_secrets`.
