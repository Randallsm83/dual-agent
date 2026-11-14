---
name: verify-dual-agent
description: "Drive the dual-agent CLI (Python orchestrator that dispatches one prompt to a fast and a deep Warp Oz cloud agent and monitors both in a Rich live table) the way a user does, in a PTY, against a local stand-in for the Oz HTTP API. Use when you need proof that dispatch, monitoring, init, config or models behave correctly after a change, or when the CLI looks broken."
---

# Verify dual-agent

The user surface is a terminal CLI, `dual-agent` (`src/dual_agent/cli.py`), with a Rich live status table. It has no server of its own; every dispatch calls the Warp Oz cloud API through `oz-agent-sdk`. Real cloud runs create billed agent runs on the user's Warp account, so this skill never makes them. Dispatch is driven against a local fake Oz API that the SDK reaches through its own `OZ_API_BASE_URL` setting, which is the production HTTP boundary. Everything the CLI does on this side of that boundary is real code.

All driving goes through one helper, `scripts/vctl` (stdlib Python, executable). Paths below are relative to this skill directory. Feature recipes live in `features/`; read `features/README.md` before driving.

State layout, all outside the repo, under `${XDG_STATE_HOME:-$HOME/.local/state}/verify-dual-agent/`:

- `venv/` holds the Python 3.11 venv with an editable install of this checkout. It is shared by runs and survives cleanup.
- `runs/$VDA_RUN/` is scratch for one run: the isolated `XDG_CONFIG_HOME` (`xdg-config/`), the fake API pid and port files, and its log. Cleanup removes it.
- `evidence/$VDA_RUN/` is the proof. Cleanup never touches it.

## Launch

Prerequisites: `uv` on PATH (agent shells: `source ~/.config/zsh/agent-env.zsh` first). No `WARP_API_KEY` is needed or used.

```sh
source ~/.config/zsh/agent-env.zsh
V=$PWD/.omp/skills/verify-dual-agent/scripts/vctl      # from the repo root
export VDA_RUN=$(date +%Y%m%d-%H%M%S)-$$                 # one id per verification run
$V setup                                                # once: uv venv --python 3.11 + uv pip install -e <repo>
$V fake-oz start                                        # only for dispatch journeys
```

`setup` prints `venv ready: ...`. Rerun it after `pyproject.toml` changes. It writes nothing inside the repo.

`fake-oz start` binds the first free port in 127.0.0.1:41300-41399 and is ready when it prints `fake Oz API ready: http://127.0.0.1:<port> pid=<pid> run=<VDA_RUN>`. It answers `POST /agent/runs` (requires a Bearer header, records the body) and `GET /agent/runs/<id>`. Each retrieve of a run returns the next state from a script: by default the fast run goes `QUEUED,INPROGRESS,SUCCEEDED` and the deep run `QUEUED,CLAIMED,INPROGRESS,INPROGRESS,SUCCEEDED`. The last state repeats. Override with `--fast-states` and `--deep-states` (any Oz state: `QUEUED PENDING CLAIMED INPROGRESS SUCCEEDED FAILED BLOCKED ERROR CANCELLED`). To change the script, `fake-oz stop` and then `fake-oz start` again with the new lists.

Each `vctl run` is its own short-lived CLI process in a fresh PTY (160x50, `TERM=xterm-256color`). There is nothing else to keep alive. Two runs with different `VDA_RUN` values can proceed side by side; they share only the venv.

Teardown is the Cleanup section.

## Doctor

```sh
$V doctor
```

Read-only. Requires `OK` on: the venv python exists; `dual_agent` imports from this checkout's `src/` (prints oz-agent-sdk and Python versions); `dual-agent --help` answers. With `VDA_RUN` set it also checks that this run's fake Oz API answers its health endpoint with the same run id and the pid this run started. `INFO` lines report whether the user's own `~/.config/dual-agent/config.yaml` exists (vctl never reads or writes it) and whether `WARP_API_KEY` is set in your shell (vctl strips it). Exit 0 means the instance is worth driving.

## Drive

```sh
$V run --name <step> [--input TEXT] [--interrupt-after SECONDS] [--timeout SECONDS] [--no-key] -- <dual-agent args>
```

- `--name` is required and unique per run. It names the evidence directory for the step.
- `--input TEXT` types `TEXT` + Enter when the prompt `What are you working on?` appears. `--input ""` just presses Enter.
- `--interrupt-after N` sends a real Ctrl+C through the PTY after N seconds. The PTY is the child's controlling terminal.
- `--timeout N` (default 60) sends SIGTERM to the process group vctl started and exits 124.
- `--no-key` withholds the fake key so you can drive the missing-key path while the fake API runs.

The environment of every run is built from scratch:

- `XDG_CONFIG_HOME` is `runs/$VDA_RUN/xdg-config`.
- `WARP_API_KEY`, `OZ_API_BASE_URL` and `OZ_API_CUSTOM_HEADERS` from your shell are stripped.
- `HTTP(S)_PROXY` and `ALL_PROXY` point at closed port 127.0.0.1:9, with `NO_PROXY=127.0.0.1,localhost`. Any accidental non-loopback HTTP call fails fast instead of reaching Warp.
- If this run's fake API is up, `OZ_API_BASE_URL` points at it and `WARP_API_KEY` is a fake local value.
- vctl refuses `--api-key` when the fake API is down.

vctl exits with the app's exit code and echoes the last transcript lines.

Typical journeys (full recipes in `features/`):

```sh
printf 'poll_interval: 1\n' > ~/.local/state/verify-dual-agent/runs/$VDA_RUN/fast.yaml   # faster polls via the user-facing --config
$V run --name dispatch-p -- --config ~/.local/state/verify-dual-agent/runs/$VDA_RUN/fast.yaml -p "Fix the auth timeout bug"
$V run --name interactive --input "Summarize the repo" -- --config ~/.local/state/verify-dual-agent/runs/$VDA_RUN/fast.yaml
$V run --name init -- init
$V run --name config -- config
$V run --name models -- models
```

Readiness inside a dispatch transcript comes in this order:

1. `Prompt: <text>`.
2. `Spawning agents...`.
3. A `Dual Agent Status` table with rows `⚡ Fast` and `🔬 Deep Research`.
4. `Monitoring runs (Ctrl+C to detach)...`.
5. Live updates, a final table, and one `<emoji> <label>: <session link>` line per agent.

## Evidence

Every `vctl run --name <step>` writes `evidence/$VDA_RUN/<step>/`:

- `command.txt` holds the exact `dual-agent` argv plus the overridden env (key shown as `<fake local key>` or `<unset>`, never a value).
- `transcript.raw` is the PTY byte stream with ANSI codes.
- `transcript.txt` is the same stream with ANSI stripped and carriage returns turned into newlines.
- `result.json` holds `exit_code`, `timed_out`, `duration_s`, `events` (typed input, Ctrl+C, timeout kill, with times), `fake_oz_requests` (every request this step caused, including POST bodies), and `xdg_config_files` (path and content of every file in the isolated config dir after the step).

The fake API also keeps a cumulative log for the whole run. `evidence/$VDA_RUN/fake-oz-requests.jsonl` holds one line per request: method, path, status, whether a Bearer header was present, body, and the state returned. `evidence/$VDA_RUN/fake-oz-runs.json` holds the per-run summary: role, title, prompt, model_id, environment_id, skill, retrieve count, last state.

Proof standards:

- Drive the real `dual-agent` entry points (flags, interactive prompt, subcommands). Never call `run_dual_agents` or Pydantic models directly.
- Capture the action and the result. The transcript shows what the user saw. `fake_oz_requests` proves the side effects: exactly two `POST /agent/runs` with the expected `title`, `config.model_id`, `config.environment_id`, `skill` and `prompt`, followed by retrieves until terminal. For `init`, `xdg_config_files` proves the file was written.
- The fake API is the only mock, and it sits at the SDK's HTTP boundary. Real-cloud behavior is not covered: server-side skill resolution, real state timing, session links and billing. Verifying those needs the user's explicit go-ahead for billed runs, outside this skill.
- Report a failed journey as failed with its transcript. Never loosen the expected end state to make it pass.

## Cleanup

```sh
$V cleanup            # stop this run's fake API (pid-checked), delete runs/$VDA_RUN/, keep evidence/$VDA_RUN/
$V cleanup --venv     # additionally delete the shared venv
```

`fake-oz stop` and `cleanup` kill only the pid recorded in `runs/$VDA_RUN/fake-oz.pid`, and only after `ps` shows that pid is this script's `_serve` for this run's directory. `vctl run` reaps its own CLI child before returning. Never kill by name. Cleanup ends by printing `evidence kept: <dir> (<n> files)`; check that this directory still exists.

## Helpers

- `scripts/vctl setup | doctor | fake-oz start|stop|status | run ... | cleanup [--venv]`: everything above. `scripts/vctl --help` and `scripts/vctl run --help` list every flag.
- `scripts/vctl _serve` is internal (the fake API process started by `fake-oz start`). Do not call it directly.

To keep the feature map honest as the CLI changes, use `/maintain-verification-skill`.
