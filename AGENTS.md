# dual-agent AGENTS.md

Spawns two agents in parallel — a fast responder and a deep researcher — and surfaces both streams. Sister project of [multi-model-consensus/](file:///D:/multi-model-consensus/AGENTS.md), which queries multiple models and synthesizes; this one runs distinct *agent roles* against the same prompt.

## Stack

Python 3.11+. `hatchling` build backend. Runtime deps:

- `oz-agent-sdk` — agent runtime (the integration point)
- `click` — CLI
- `pydantic` — request/response schemas
- `pyyaml` — config loader
- `rich` — console rendering

## Commands

```bash
pip install -e .                # editable install
dual-agent                      # entry point (script)
python -m dual_agent            # equivalent
dual-agent --prompt "..."       # one-shot
dual-agent init                 # writes a starter config
```

No test suite, linter, or formatter is wired up. There is no CI.

## Layout

```
src/dual_agent/      package source
config.example.yaml  starter config — copy to ~/.config/dual-agent/config.yaml
.warp/               Warp-specific skills (deep-research)
```

The wheel ships only `src/dual_agent` (see `[tool.hatch.build.targets.wheel]`).

## Conventions

- **Two agents, one prompt** — the architectural invariant. If you find yourself running a third role, it belongs in `multi-model-consensus`, not here.
- **Config is YAML, validated by pydantic** — adding a setting means updating both the schema and `config.example.yaml`.
- **`oz-agent-sdk` is the only orchestration layer** — don't reach around it to call models directly.

## Notes

- This package and `multi-model-consensus` share a `.warp/skills/deep-research` skill — keep them in sync if you change one.
- Workspace conventions: [D:\AGENTS.md](file:///D:/AGENTS.md).
