# Create config

`dual-agent init` writes the default configuration file to `$XDG_CONFIG_HOME/dual-agent/config.yaml` (falling back to `~/.config`) when none exists and prints its path. It never overwrites an existing file.

## Sub-features

- `init-create` writes the defaults when the file is absent.
- `init-existing` leaves an existing file byte-for-byte unchanged and still prints the path.

## How to get to it (user POV)

- `dual-agent init`.

## Driving it with vctl

Preconditions:

- Baseline from `README.md`. The fake API is not needed.
- `$S/runs/$VDA_RUN/xdg-config/dual-agent/config.yaml` does not exist yet (fresh `VDA_RUN`).

- **Create (`init-create`).** Run `$V run --name init -- init`. Exit `0`. The transcript shows `Config file: <S>/runs/<VDA_RUN>/xdg-config/dual-agent/config.yaml`. `result.json` `xdg_config_files` has `dual-agent/config.yaml` with exactly `fast:\n  model: auto-efficient\ndeep:\n  model: claude-4-5-sonnet-thinking\n  skill: Randallsm83/dual-agent:deep-research\npoll_interval: 5.0\nopen_on_spawn: true\n`.
- **Existing file (`init-existing`).** Edit the file as a user would: `printf 'poll_interval: 2.5\n' >> $S/runs/$VDA_RUN/xdg-config/dual-agent/config.yaml`. Run `$V run --name init-again -- init`. Exit `0`, same path printed. `xdg_config_files` still ends with `poll_interval: 2.5` (the edit survived).
- **Proof.** Run `$V run --name init-config-view -- config` as a second view. It reports `Poll interval:  2.5s`. See `config.md`.

## Gotchas

- `environment_id` and the fast `skill` are `None` by default and are omitted from the written file (`exclude_none`), so their absence is correct.
- Never run `dual-agent init` outside vctl on this machine. It would create or touch the user's real `~/.config/dual-agent/config.yaml`.
