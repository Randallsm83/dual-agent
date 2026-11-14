# dual-agent verification map

This directory is the maintained source for verifying the user-facing behavior of the `dual-agent` CLI. Read this index before driving the CLI, then use the matching feature file as the recipe. Commands assume `V=<repo>/.omp/skills/verify-dual-agent/scripts/vctl` and `S=${XDG_STATE_HOME:-$HOME/.local/state}/verify-dual-agent`.

## Baseline preconditions

- Run `source ~/.config/zsh/agent-env.zsh` (puts `uv` on PATH), then `export VDA_RUN=$(date +%Y%m%d-%H%M%S)-$$`, then `$V setup`.
- `$V doctor` prints only `OK` and `INFO` lines and exits 0.
- Dispatch and monitoring journeys need `$V fake-oz start` (default state scripts unless the recipe says otherwise) and the fast-poll config: `printf 'poll_interval: 1\n' > $S/runs/$VDA_RUN/fast.yaml`.
- The isolated config dir `$S/runs/$VDA_RUN/xdg-config` starts empty. The user's real `~/.config/dual-agent/config.yaml` is never read or written.
- Never drive the real Warp cloud from this map: real dispatches are billed runs on the user's account.

## Driving conventions

- Every action is `$V run --name <unique-step> [harness flags] -- <dual-agent args>`. Keep quoted prompts and model IDs literal.
- Oz model IDs (`auto-efficient`, `claude-4-5-sonnet-thinking`) are not Anthropic API IDs. Use them as written.
- Start each recipe from the baseline. A recipe that changes the fake API state script restarts it with `$V fake-oz stop` then `$V fake-oz start --fast-states ... --deep-states ...`, and restores the defaults afterwards the same way.
- Finish with `$V cleanup`. It keeps `$S/evidence/$VDA_RUN/`.

## Proof and skip reporting

- CLI proof is the step's `command.txt`, `transcript.txt` and `result.json` (exit code, events, timing).
- Dispatch proof also needs the step's `fake_oz_requests` in `result.json`: the two `POST /agent/runs` bodies and the retrieves that followed. Seeing the table is not enough.
- Config-file proof needs `xdg_config_files` in `result.json`.
- Name the feature file and sub-feature ID with every artifact you report.
- Report an unreachable or failing path with the step name, the expected end state, and what the transcript showed. Do not report a skipped entry point as verified through a different path.

## Feature entry contract

Each feature file starts with an H1 title and one paragraph describing the user-visible behavior. It then uses exactly four H2 sections in this order.

1. `Sub-features` lists short IDs with one line for each behavior.
2. `How to get to it (user POV)` lists every user entry point.
3. `Driving it with vctl` starts with `Preconditions:` and uses labeled bullets that pair each user action with an exact command and observable result.
4. `Gotchas` lists traps that can waste or invalidate a verification run, including known failing journeys.

## Features

- [Dispatch a prompt](./dispatch.md) covers `-p`, the interactive prompt, empty prompt, model, environment and config overrides, and the missing-key error.
- [Monitor runs](./monitor.md) covers the live status table, terminal states, the final summary, Ctrl+C detach and `--no-monitor`.
- [Create config](./init.md) covers `dual-agent init` on an empty and an existing config.
- [Show effective config](./config.md) covers `dual-agent config` with built-in defaults and with a written file.
- [List models](./models.md) covers `dual-agent models` with and without `oz` on PATH.
