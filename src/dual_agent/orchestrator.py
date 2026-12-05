"""Async orchestrator for spawning and monitoring dual agents."""

from __future__ import annotations

import asyncio
import os
from typing import Optional

from oz_agent_sdk import AsyncOzAPI
from rich.console import Console
from rich.live import Live
from rich.table import Table

from .models import AgentRole, DualAgentConfig, RunStatus

console = Console()

# Resolve the skill path relative to this package's .warp/skills directory.
_PACKAGE_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_SKILL_DIR = os.path.join(_PACKAGE_ROOT, ".warp", "skills", "deep-research")


def _build_status_table(runs: list[RunStatus]) -> Table:
    """Build a rich table showing current run statuses."""
    table = Table(title="Dual Agent Status", show_lines=True)
    table.add_column("Agent", style="bold", width=18)
    table.add_column("State", width=14)
    table.add_column("Run ID", width=38)
    table.add_column("Session Link", overflow="fold")

    state_styles = {
        "QUEUED": "dim",
        "PENDING": "dim",
        "CLAIMED": "yellow",
        "INPROGRESS": "cyan bold",
        "SUCCEEDED": "green bold",
        "FAILED": "red bold",
        "CANCELLED": "red",
    }

    for run in runs:
        style = state_styles.get(run.state, "white")
        table.add_row(
            f"{run.emoji} {run.label}",
            f"[{style}]{run.state}[/{style}]",
            run.run_id,
            run.session_link or "—",
        )
    return table


def _build_prompt(prompt: str, repositories: list[str]) -> str:
    """Prepend repository context to the user prompt when available."""
    if not repositories:
        return prompt
    lines = ["[Repository context: You are working on the following GitHub repositories:"]
    for repo in repositories:
        lines.append(f"  - {repo} (https://github.com/{repo})")
    lines.append(
        "Clone any that are not already checked out with "
        "`gh repo clone <owner/repo>`.]\n"
    )
    return "\n".join(lines) + "\n" + prompt


async def _spawn_agent(
    client: AsyncOzAPI,
    prompt: str,
    *,
    role: AgentRole,
    config: DualAgentConfig,
) -> RunStatus:
    """Spawn a single agent and return its initial RunStatus."""
    agent_cfg = config.fast if role == AgentRole.FAST else config.deep
    label = "Fast" if role == AgentRole.FAST else "Deep Research"

    enriched_prompt = _build_prompt(prompt, config.repositories)

    run_kwargs: dict = {
        "prompt": enriched_prompt,
        "title": f"[dual-agent] {label}",
        "config": {
            "model_id": agent_cfg.model,
        },
    }

    if config.environment_id:
        run_kwargs["config"]["environment_id"] = config.environment_id

    # Attach the skill for the deep agent.
    if agent_cfg.skill:
        run_kwargs["skill"] = agent_cfg.skill

    response = await client.agent.run(**run_kwargs)

    # AgentRunResponse only has run_id, state, task_id.
    # Fetch full details immediately to get session_link etc.
    item = await client.agent.runs.retrieve(response.run_id)

    return RunStatus(
        role=role,
        run_id=response.run_id,
        state=item.state or response.state or "QUEUED",
        title=item.title or label,
        session_link=item.session_link,
        created_at=item.created_at,
    )


async def _poll_until_done(
    client: AsyncOzAPI,
    run: RunStatus,
    poll_interval: float,
) -> RunStatus:
    """Poll a run until it reaches a terminal state."""
    while not run.is_terminal:
        await asyncio.sleep(poll_interval)
        item = await client.agent.runs.retrieve(run.run_id)
        run.state = item.state or run.state
        run.session_link = item.session_link or run.session_link
        run.started_at = item.started_at or run.started_at
        run.updated_at = item.updated_at or run.updated_at
    return run


async def run_dual_agents(
    prompt: str,
    config: DualAgentConfig,
    *,
    api_key: Optional[str] = None,
) -> list[RunStatus]:
    """Spawn fast + deep agents in parallel, monitor both to completion.

    Returns the final RunStatus for each agent.
    """
    key = api_key or os.environ.get("WARP_API_KEY")
    if not key:
        console.print(
            "[red bold]Error:[/] No API key found. "
            "Set WARP_API_KEY or pass --api-key.",
        )
        raise SystemExit(1)

    async with AsyncOzAPI(api_key=key) as client:
        # --- Spawn both concurrently ---
        console.print(f"\n[bold]Prompt:[/] {prompt}\n")
        console.print("[dim]Spawning agents...[/]")

        fast_run, deep_run = await asyncio.gather(
            _spawn_agent(client, prompt, role=AgentRole.FAST, config=config),
            _spawn_agent(client, prompt, role=AgentRole.DEEP, config=config),
        )

        runs = [fast_run, deep_run]

        # --- Poll until both are done ---
        console.print("\n[dim]Monitoring runs (Ctrl+C to detach)...[/]\n")

        try:
            with Live(_build_status_table(runs), console=console, refresh_per_second=2) as live:
                tasks = [
                    asyncio.create_task(
                        _poll_until_done(client, run, config.poll_interval)
                    )
                    for run in runs
                ]

                # Update the display as tasks complete.
                pending = set(tasks)
                while pending:
                    done, pending = await asyncio.wait(
                        pending, timeout=config.poll_interval, return_when=asyncio.FIRST_COMPLETED
                    )
                    live.update(_build_status_table(runs))

        except KeyboardInterrupt:
            console.print("\n[yellow]Detached from monitoring.[/]")
            console.print("Agents are still running. Check status with:")
            for run in runs:
                console.print(f"  oz run get {run.run_id}")

        # --- Final summary ---
        console.print()
        for run in runs:
            if run.session_link:
                console.print(f"{run.emoji} {run.label}: [link={run.session_link}]{run.session_link}[/link]")

        return runs
