# AGENTS.md

Guidance for AI coding agents working in this repository.

## Project purpose

A small Python CLI (`dual-agent`) that dispatches the same prompt to two cloud agents in parallel — a fast/efficient one and a deep-research one — then monitors both runs to completion in a live Rich terminal table. The motivation is to get a fast first answer while a more thorough investigation runs in the background.

The agents themselves run on **Warp's Oz platform**, not locally and not against the Anthropic API directly. This program is purely an orchestrator/dispatcher; it does no LLM work itself.

## Key technologies

- **Python 3.11+**, packaged with hatchling
- **`oz-agent-sdk`** — Warp's async agent SDK (`AsyncOzAPI`). This is **not** the Anthropic SDK. Model IDs (`auto-efficient`, `claude-4-5-sonnet-thinking`) are Warp/Oz identifiers and won't work against `api.anthropic.com`.
- **Click 8** — CLI framework
- **Pydantic 2** — config and run-state models
- **Rich** — live status table during run monitoring
- **PyYAML** — config file parsing

## Commands

```bash
# Install (editable)
pip install -e .

# Run — interactive prompt
dual-agent

# Run — direct prompt
dual-agent -p "Fix the auth timeout bug"

# Override models
dual-agent --fast-model auto-efficient --deep-model claude-4-5-sonnet-thinking -p "..."

# Meant as spawn-and-exit, but currently still monitors to completion, polling with no delay (see Gotchas)
dual-agent --no-monitor -p "..."

# Give the agents repository context (repeatable; defaults to the GitHub repo of the `origin` remote)
dual-agent --repo owner/repo -p "..."

# Other flags: --config PATH (alternate config YAML), -e/--environment ID, --api-key KEY (defaults to $WARP_API_KEY)

# Subcommands
dual-agent init      # write default config to ~/.config/dual-agent/config.yaml
dual-agent config    # print the default config file merged with built-in defaults (ignores --config and other flags)
dual-agent models    # list available Oz models (shells out to `oz model list`)
dual-agent status    # list recent runs (-n/--limit)
```

There are **no tests** in this project. Don't waste time looking for a `tests/` directory or a pytest config.

To verify CLI behaviour after a change, use the PTY harness in `.omp/skills/verify-dual-agent/` (read its `SKILL.md` first). With `VDA_RUN` exported, `scripts/vctl setup`, `fake-oz start`, `run --name <step> -- <dual-agent args>` and `cleanup` drive the real CLI against a local fake Oz API, so it needs no `WARP_API_KEY` and creates no billed runs. `features/monitor.md` there records the monitoring journeys that currently fail.

## Environment

- `WARP_API_KEY` — required, read by `run_dual_agents` (and separately by the `status` subcommand) via the `--api-key` flag (which has `envvar="WARP_API_KEY"`). The orchestrator exits with an error if it's missing.
- No `.env` file is read automatically. Set the env var in your shell or pass `--api-key`.

## Config system (XDG)

Config lives at `~/.config/dual-agent/config.yaml` (or `$XDG_CONFIG_HOME/dual-agent/config.yaml`). Schema is `DualAgentConfig` in `src/dual_agent/models.py`:

```yaml
fast:
  model: auto-efficient        # Oz model ID
  skill: null                   # optional skill name to attach
deep:
  model: claude-4-5-sonnet-thinking
  skill: Randallsm83/dual-agent:deep-research
environment_id: null            # optional Oz cloud environment
poll_interval: 5.0              # seconds between status polls
open_on_spawn: true             # currently unused in code
repositories: []                # owner/repo names sent to the agents as context
```

CLI flags (`--fast-model`, `--deep-model`, `--environment`) override the loaded config in-memory before `run_dual_agents` is called. The config file itself is never written to by the orchestrator; only `dual-agent init` creates it.

## Code structure

```
src/dual_agent/
├── __init__.py
├── __main__.py        # `python -m dual_agent` entry → cli.main
├── cli.py             # Click command group; `main`, `init`, `config`, `status`, `models` subcommands
├── config.py          # XDG-aware YAML loader; default_config_path(), load_config(), ensure_config_exists()
├── models.py          # Pydantic models: AgentRole, AgentConfig, DualAgentConfig, RunStatus
└── orchestrator.py    # Async core: _spawn_agent, _poll_until_done, run_dual_agents
```

Entry point declared in `pyproject.toml`: `dual-agent = "dual_agent.cli:main"`.

## Architecture

### Concurrency model
`run_dual_agents` (`orchestrator.py`) opens a single `AsyncOzAPI` client, then:
1. **Spawns both agents in parallel** via `asyncio.gather(_spawn_agent(...FAST), _spawn_agent(...DEEP))`. Each spawn calls `client.agent.run(...)` and immediately re-fetches via `client.agent.runs.retrieve(run_id)` to get the `session_link` (the initial `agent.run` response only has `run_id`, `state`, `task_id`).
2. **Polls both concurrently** — one `_poll_until_done` task per run, wrapped in `asyncio.create_task`. The outer loop drives `Live(_build_status_table(...))` updates by waking on `asyncio.wait(..., timeout=config.poll_interval, return_when=FIRST_COMPLETED)`.
3. **Returns the final `RunStatus` list** once both reach a terminal state (`SUCCEEDED` / `FAILED` / `CANCELLED`).

`Ctrl+C` during monitoring is caught — the agents keep running cloud-side; the user is told how to re-attach with `oz run get <run_id>`.

### Skill resolution
`orchestrator.py:19-20` computes a local path `_PACKAGE_ROOT/.warp/skills/deep-research`, but it is **not currently passed to the SDK** — the spawn call uses `agent_cfg.skill` (a string ID like `Randallsm83/dual-agent:deep-research`, resolved server-side from the Warp skill registry). The local `.warp/skills/` directory exists but is dev-time only. If you need the orchestrator to upload a local skill instead of referencing a published one, that wiring does not exist yet.

### `dual-agent models` quirk
The `models` command in `cli.py` shells out to `oz model list` using `subprocess.run([...], shell=True)`. On POSIX, `shell=True` with a list `argv` runs only `argv[0]` through the shell and discards the rest — this works on Windows (where Warp's CLI primarily lives) but is fragile on macOS/Linux. If you touch this, drop `shell=True` or pass a single string.

## Conventions

- **`from __future__ import annotations`** at the top of every module — keep it.
- **Pydantic for all config and state**, never plain dicts at module boundaries.
- **Async everywhere** in `orchestrator.py`; never block the event loop with sync HTTP calls.
- **Rich for all user-facing output** (`console.print(...)` with markup), never bare `print()`.
- **No logging framework** is configured; user-visible status goes through Rich, errors via `console.print("[red bold]...")` then `raise SystemExit(1)`.

## Gotchas

- **Oz model IDs ≠ Anthropic model IDs.** Don't substitute `claude-sonnet-4-6` (Anthropic) for `claude-4-5-sonnet-thinking` (Oz) or vice versa.
- **No `.env` loading.** The CLI reads env vars directly via Click's `envvar=` parameter; if you add new env-driven config, follow that pattern.
- **`open_on_spawn` in `DualAgentConfig` is unused.** It's read in `dual-agent config` output but no code branches on it. Either wire it up or remove it if it stays dead.
- **API key error path uses `SystemExit(1)`, not Click's exception machinery** — keep this consistent if you add similar checks.
- **`--no-monitor` is not fire-and-forget.** `cli.py` only sets `cfg.poll_interval = 0`, and `run_dual_agents` has no branch that skips monitoring, so `_poll_until_done` runs with `asyncio.sleep(0)`: a back-to-back loop of `runs.retrieve` calls until both runs are terminal. The flag's `--help` text ("Spawn agents and exit without polling") states the intent, not the behaviour.
