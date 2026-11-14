# List models

`dual-agent models` lists the Oz model IDs available to the user by running Warp's `oz model list --output-format text` and printing its output. Without `oz` on PATH it prints `Could not find 'oz' on PATH.` and exits 1.

## Sub-features

- `models-list` prints the model list from `oz`.
- `models-no-oz` reports a missing `oz` and exits 1.

## How to get to it (user POV)

- `dual-agent models`.

## Driving it with vctl

Preconditions:

- Baseline from `README.md`. The fake API is not needed. This command is read-only and talks to Warp only through the user's own `oz` login.

- **List (`models-list`).** Run `$V run --name models -- models`. Expected: exit `0` and a list containing Oz IDs such as `auto-efficient`. Observed on hal9k (macOS) at commit 2772562: `Failed to list models: /Users/ranmil/.local/bin/oz: line 14: /Users/ranmil/AppData/Local/Programs/Warp/warp.exe: No such file or directory`, and still exit `0`.
- **No oz (`models-no-oz`).** Run vctl with a PATH that lacks `oz`: `PATH=/usr/bin:/bin /opt/homebrew/bin/python3 $V run --name models-no-oz -- models`. The transcript shows `Could not find 'oz' on PATH.` Exit `1`.

## Gotchas

- `models-list` fails on this Mac. The `oz` that PATH finds (`~/.local/bin/oz`) is a shim that runs a Windows-only `warp.exe` path. Report the journey as failing with that transcript; do not swap in another binary. The Mac Warp app's binary is `/Applications/Warp.app/Contents/MacOS/stable`.
- Even with a working `oz`, the CLI calls `subprocess.run([...], shell=True)`. On macOS and Linux only `oz` itself runs and `model list --output-format text` is dropped, so output is `oz`'s bare-invocation output, not the model list.
- A failed `oz` call prints `Failed to list models:` but exits `0`. Check the transcript, not the exit code.
