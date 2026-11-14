# Show effective config

`dual-agent config` prints an `Effective Configuration` block with the config file path, fast model, deep model, deep skill, environment, poll interval and open-on-spawn flag. Values come from the XDG config file when it exists and from built-in defaults otherwise.

## Sub-features

- `config-defaults` shows built-in defaults when no file exists.
- `config-file` shows values read from `$XDG_CONFIG_HOME/dual-agent/config.yaml`.

## How to get to it (user POV)

- `dual-agent config`.

## Driving it with vctl

Preconditions:

- Baseline from `README.md` with a fresh `VDA_RUN` (no isolated config file yet). The fake API is not needed.

- **Defaults (`config-defaults`).** Run `$V run --name config-defaults -- config`. Exit `0`. The transcript shows `Config file:    <S>/runs/<VDA_RUN>/xdg-config/dual-agent/config.yaml`, `Fast model:     auto-efficient`, `Deep model:     claude-4-5-sonnet-thinking`, `Deep skill:     Randallsm83/dual-agent:deep-research`, `Environment:    (none)`, `Poll interval:  5.0s`, `Open on spawn:  True`. `xdg_config_files` is empty, so nothing was written.
- **From file (`config-file`).** Write the file a user would: `mkdir -p $S/runs/$VDA_RUN/xdg-config/dual-agent && printf 'fast:\n  model: fast-x\ndeep:\n  model: deep-y\n  skill: null\nenvironment_id: env-z\npoll_interval: 2\n' > $S/runs/$VDA_RUN/xdg-config/dual-agent/config.yaml`. Run `$V run --name config-file -- config`. The transcript shows `Fast model:     fast-x`, `Deep model:     deep-y`, `Deep skill:     (none)`, `Environment:    env-z`, `Poll interval:  2.0s`.

## Gotchas

- `dual-agent config` ignores the group-level `--config <file>` option: it always reads the XDG path. `dual-agent --config f.yaml config` shows XDG values, not `f.yaml`. Verify `--config` through dispatch (`dispatch.md`) instead.
- `Open on spawn` is displayed but no code acts on it.
- An invalid YAML type (for example `poll_interval: fast`) makes the command fail with a Pydantic traceback, not a friendly error.
