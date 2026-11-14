# Dispatch a prompt

A user gives `dual-agent` one prompt, either as `-p` or at the interactive `What are you working on?` prompt. It starts two Oz cloud runs with that prompt in parallel: a fast run titled `[dual-agent] Fast` on the fast model with no skill, and a deep run titled `[dual-agent] Deep Research` on the deep model with the deep skill. Flags and a `--config` file pick the models and the environment. Without an API key it refuses before touching the network.

## Sub-features

- `dispatch-flag` sends the `-p` prompt to both agents.
- `dispatch-interactive` asks `What are you working on?` and sends the typed answer.
- `dispatch-empty` exits 0 with `No prompt given, exiting.` when the interactive answer is blank, and sends nothing.
- `dispatch-overrides` applies `--fast-model`, `--deep-model` and `-e/--environment` over the loaded config.
- `dispatch-config-file` loads models, environment and poll interval from `--config <file>`.
- `dispatch-no-key` prints `Error: No API key found. Set WARP_API_KEY or pass --api-key.` and exits 1 with no request sent.

## How to get to it (user POV)

- `dual-agent -p "<prompt>"`.
- `dual-agent` with no prompt, then type at `What are you working on?`.
- Any of the above plus `--fast-model <oz-id>`, `--deep-model <oz-id>`, `-e <env-id>`, `--config <file.yaml>`, `--api-key <key>` or `WARP_API_KEY` in the environment.

## Driving it with vctl

Preconditions:

- Baseline from `README.md`, with `$V fake-oz start` on default state scripts and `$S/runs/$VDA_RUN/fast.yaml` containing `poll_interval: 1`.
- For `dispatch-config-file`, also write `printf 'poll_interval: 1\nenvironment_id: env-verify\n' > $S/runs/$VDA_RUN/env.yaml`.

- **Flag prompt (`dispatch-flag`).** Run `$V run --name dispatch-p -- --config $S/runs/$VDA_RUN/fast.yaml -p "Fix the auth timeout bug"`. Exit `0`. The transcript shows `Prompt: Fix the auth timeout bug`, `Spawning agents...`, and a final table with `⚡ Fast` and `🔬 Deep Research` both `SUCCEEDED`. `result.json` `fake_oz_requests` has exactly two `POST /agent/runs`: one with `title` `[dual-agent] Fast`, `config.model_id` `auto-efficient` and no `skill`; one with `title` `[dual-agent] Deep Research`, `config.model_id` `claude-4-5-sonnet-thinking` and `skill` `Randallsm83/dual-agent:deep-research`. Both have `prompt` `Fix the auth timeout bug` and `auth_bearer_present: true`.
- **Interactive prompt (`dispatch-interactive`).** Run `$V run --name interactive --input "Summarize the repo" -- --config $S/runs/$VDA_RUN/fast.yaml`. `events` shows `typed` after the prompt appeared. Both POST bodies carry `prompt` `Summarize the repo`. Exit `0`.
- **Blank answer (`dispatch-empty`).** Run `$V run --name empty-prompt --input ""`. The transcript shows `What are you working on?` then `No prompt given, exiting.` Exit `0` and `fake_oz_requests` is empty.
- **Overrides (`dispatch-overrides`).** Run `$V run --name overrides -- --config $S/runs/$VDA_RUN/fast.yaml --deep-model claude-4-6-opus-max -e env-override -p "override check"`. The deep POST has `config.model_id` `claude-4-6-opus-max`. Both POSTs have `config.environment_id` `env-override`. The fast POST keeps `auto-efficient`.
- **Config file (`dispatch-config-file`).** Run `$V run --name config-file -- --config $S/runs/$VDA_RUN/env.yaml -p "config file check"`. Both POSTs have `config.environment_id` `env-verify`. Polls are about 1 s apart (compare `ts` in `$S/evidence/$VDA_RUN/fake-oz-requests.jsonl`).
- **Missing key (`dispatch-no-key`).** Run `$V run --name no-key --no-key -- -p "missing key"`. Exit `1`. The transcript ends with `Error: No API key found. Set WARP_API_KEY or pass --api-key.` and `fake_oz_requests` is empty.
- **Proof.** Keep the step directories above. Copy nothing out. `$S/evidence/$VDA_RUN/fake-oz-runs.json` lists every run created with role, model_id, environment_id, skill and prompt as a second, server-side view.

## Gotchas

- The two POSTs run concurrently, so their order in the log varies. Match them by `title`, not position.
- With no `--config`, the built-in `poll_interval` is 5 s and a default dispatch takes about 20 s. Use `fast.yaml` for speed. It is a user-facing flag, not a test hook.
- `--config` requires an existing file (Click `exists=True`). A missing path exits 2 with a usage error before the prompt.
- `--api-key` on the command line is refused by vctl unless this run's fake API is up, because it would otherwise reach the real Warp cloud.
- The deep skill ID is resolved server-side by Warp. The fake API only records it, so a wrong skill ID is not caught here.
