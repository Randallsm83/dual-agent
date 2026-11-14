# Monitor runs

After dispatch, the user watches a `Dual Agent Status` table update live until both agents reach a terminal state. Each row shows the agent, its state, its run ID and its session link. The command then prints a final table and one `⚡ Fast: <link>` / `🔬 Deep Research: <link>` line per agent. The prompt line says `Ctrl+C to detach`, and `--no-monitor` claims to spawn and exit without polling.

## Sub-features

- `monitor-live` updates the table on every poll while runs move through `QUEUED`, `CLAIMED` and `INPROGRESS`.
- `monitor-terminal` stops when both runs are `SUCCEEDED`, `FAILED` or `CANCELLED` and prints the final table and session links.
- `monitor-error-state` should stop when a run reports `ERROR` (an Oz terminal error state).
- `monitor-detach` should, on Ctrl+C, print `Detached from monitoring.` and one `oz run get <run_id>` line per agent.
- `monitor-no-monitor` should, with `--no-monitor`, spawn both agents and exit without polling.

## How to get to it (user POV)

- Any dispatch from `dispatch.md` without `--no-monitor`.
- Press Ctrl+C while the table is live.
- `dual-agent --no-monitor -p "<prompt>"`.

## Driving it with vctl

Preconditions:

- Baseline from `README.md`, with `$S/runs/$VDA_RUN/fast.yaml` containing `poll_interval: 1`.
- Each bullet names the fake API state script it needs. Restart it with `$V fake-oz stop; $V fake-oz start <flags>` before the bullet, and restore the defaults with `$V fake-oz stop; $V fake-oz start` after it.

- **Live to success (`monitor-live`, `monitor-terminal`).** Default scripts. Run `$V run --name monitor-success -- --config $S/runs/$VDA_RUN/fast.yaml -p "monitor check"`. Exit `0` in about 5 s. `transcript.txt` shows `Monitoring runs (Ctrl+C to detach)...`, then tables where Deep Research passes `CLAIMED` and `INPROGRESS`, then a final table with both `SUCCEEDED`, then two session-link lines `http://127.0.0.1:<port>/session/<run_id>`. `fake_oz_requests` has 10 entries: 2 POSTs plus retrieves until each run hit its last scripted state.
- **Failed run (`monitor-terminal`).** `--deep-states QUEUED,INPROGRESS,FAILED`. Run `$V run --name monitor-failed -- --config $S/runs/$VDA_RUN/fast.yaml -p "failure check"`. Exit `0`. The final table shows Deep Research `FAILED` and Fast `SUCCEEDED`.
- **Error state (`monitor-error-state`).** `--deep-states QUEUED,INPROGRESS,ERROR`. Run `$V run --name monitor-error --timeout 15 -- --config $S/runs/$VDA_RUN/fast.yaml -p "error state"`. Expected: the run exits with Deep Research `ERROR` in the final table. Observed at commit 2772562: the table reaches `ERROR`, polling never stops, and vctl kills it at the timeout (exit `124`, `timed_out: true`, retrieves keep arriving every second).
- **Ctrl+C detach (`monitor-detach`).** `--deep-states` set to `QUEUED` followed by nine `INPROGRESS` entries and then `SUCCEEDED`. Run `$V run --name monitor-detach --interrupt-after 3 -- --config $S/runs/$VDA_RUN/fast.yaml -p "detach check"`. Expected: `Detached from monitoring.` and two `oz run get <run_id>` lines. Observed at commit 2772562: the transcript ends with `Aborted!`, exit `1`, and no re-attach hint.
- **No monitor (`monitor-no-monitor`).** Default scripts. Run `$V run --name no-monitor -- --no-monitor -p "fire and forget"`. Expected: exit right after spawning, with only the 2 POSTs and 2 initial retrieves in `fake_oz_requests`. Observed at commit 2772562: it keeps polling back to back with no sleep until both runs are terminal (10 requests in about 0.2 s against the fake API).

## Gotchas

- Three journeys fail at commit 2772562: `monitor-error-state`, `monitor-detach` and `monitor-no-monitor`. Report them as failing; do not drop or reword the expectation.
- `monitor-error-state`: the CLI's terminal check covers only `SUCCEEDED`, `FAILED` and `CANCELLED`. Oz also returns `ERROR` and `BLOCKED`. A real `ERROR` run keeps the CLI polling forever, so always pass `--timeout`.
- `monitor-detach` [INFERENCE]: under Python 3.11 `asyncio.run`, Ctrl+C cancels the task instead of raising `KeyboardInterrupt` inside it. The `except KeyboardInterrupt` branch is skipped and Click prints `Aborted!`.
- `monitor-no-monitor`: `--no-monitor` sets `poll_interval` to 0, which turns polling into a busy loop. Against the real cloud it would hammer the API until both runs end.
- `--interrupt-after` only helps while the table is live. Make the deep script long enough, as above, or the run finishes first.
- `transcript.txt` holds every Live redraw, so tables repeat. Check the last table and the order of states, not the count of tables.
