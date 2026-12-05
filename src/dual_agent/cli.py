"""CLI entry point for dual-agent orchestrator."""

from __future__ import annotations

import asyncio
import re
import subprocess
from pathlib import Path
from typing import Optional

import click
from rich.console import Console

from .config import default_config_path, ensure_config_exists, load_config
from .models import DualAgentConfig


def _detect_github_repo() -> Optional[str]:
    """Detect GitHub owner/repo from the current directory's git remote."""
    try:
        result = subprocess.run(
            ["git", "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            return None
        url = result.stdout.strip()
        # git@github.com:owner/repo.git or https://github.com/owner/repo.git
        match = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?$", url)
        return match.group(1) if match else None
    except FileNotFoundError:
        return None

console = Console()


@click.group(invoke_without_command=True)
@click.pass_context
@click.option("-p", "--prompt", type=str, help="The prompt/task to send to both agents.")
@click.option("--fast-model", type=str, help="Override model for the fast agent.")
@click.option("--deep-model", type=str, help="Override model for the deep research agent.")
@click.option("--environment", "-e", type=str, help="Cloud environment ID.")
@click.option("--api-key", type=str, envvar="WARP_API_KEY", help="Warp API key.")
@click.option(
    "--config",
    "config_path",
    type=click.Path(exists=True, path_type=Path),
    help="Path to config YAML.",
)
@click.option("--no-monitor", is_flag=True, help="Spawn agents and exit without polling.")
@click.option(
    "--repo", "-r",
    multiple=True,
    type=str,
    help="GitHub repo (owner/repo). Repeatable. Auto-detected from CWD if omitted.",
)
def main(
    ctx: click.Context,
    prompt: Optional[str],
    fast_model: Optional[str],
    deep_model: Optional[str],
    environment: Optional[str],
    api_key: Optional[str],
    config_path: Optional[Path],
    no_monitor: bool,
    repo: tuple[str, ...],
) -> None:
    """Dispatch a prompt to fast + deep research agents in parallel.

    \b
    Examples:
      dual-agent -p "Fix the auth timeout bug"
      dual-agent --deep-model claude-4-6-opus-max -p "Redesign the caching layer"
      dual-agent   (interactive prompt)
    """
    # If a subcommand was invoked, skip the default behavior.
    if ctx.invoked_subcommand is not None:
        return

    # Interactive mode if no prompt given.
    if not prompt:
        prompt = console.input("[bold]What are you working on?[/] ")
        if not prompt.strip():
            console.print("[dim]No prompt given, exiting.[/]")
            raise SystemExit(0)

    # Load and apply overrides.
    cfg = load_config(config_path)

    if fast_model:
        cfg.fast.model = fast_model
    if deep_model:
        cfg.deep.model = deep_model
    if environment:
        cfg.environment_id = environment

    # Resolve repositories: explicit flags > config file > auto-detect from CWD.
    if repo:
        cfg.repositories = list(repo)
    elif not cfg.repositories:
        detected = _detect_github_repo()
        if detected:
            cfg.repositories = [detected]
            console.print(f"[dim]Auto-detected repo:[/] {detected}")

    if no_monitor:
        cfg.poll_interval = 0

    # Run the orchestrator.
    from .orchestrator import run_dual_agents

    asyncio.run(run_dual_agents(prompt, cfg, api_key=api_key))


@main.command()
def init() -> None:
    """Create the default config file at ~/.config/dual-agent/config.yaml."""
    path = ensure_config_exists()
    console.print(f"[green]Config file:[/] {path}")


@main.command()
def config() -> None:
    """Show the current effective configuration."""
    cfg = load_config()
    console.print()
    console.print("[bold]Effective Configuration[/]")
    console.print(f"  Config file:    {default_config_path()}")
    console.print(f"  Fast model:     {cfg.fast.model}")
    console.print(f"  Deep model:     {cfg.deep.model}")
    console.print(f"  Deep skill:     {cfg.deep.skill or '(none)'}")
    console.print(f"  Environment:    {cfg.environment_id or '(none)'}")
    console.print(f"  Poll interval:  {cfg.poll_interval}s")
    console.print(f"  Open on spawn:  {cfg.open_on_spawn}")
    console.print()


@main.command()
@click.option("-n", "--limit", type=int, default=10, help="Number of recent runs to show.")
@click.option("--api-key", type=str, envvar="WARP_API_KEY", help="Warp API key.")
def status(limit: int, api_key: Optional[str]) -> None:
    """Show recent dual-agent runs and their status."""
    import os

    from rich.table import Table

    from oz_agent_sdk import AsyncOzAPI

    key = api_key or os.environ.get("WARP_API_KEY")
    if not key:
        console.print("[red bold]Error:[/] No API key. Set WARP_API_KEY or pass --api-key.")
        raise SystemExit(1)

    async def _fetch() -> None:
        async with AsyncOzAPI(api_key=key) as client:
            resp = await client.agent.runs.list(limit=limit)

            if not resp.runs:
                console.print("[dim]No dual-agent runs found.[/]")
                return

            state_styles = {
                "QUEUED": "dim",
                "PENDING": "dim",
                "CLAIMED": "yellow",
                "INPROGRESS": "cyan bold",
                "SUCCEEDED": "green bold",
                "FAILED": "red bold",
                "CANCELLED": "red",
            }

            table = Table(title="Recent Dual-Agent Runs", show_lines=True)
            table.add_column("Title", style="bold", width=24)
            table.add_column("State", width=14)
            table.add_column("Created", width=20)
            table.add_column("Run ID", width=38)
            table.add_column("Session Link", overflow="fold")

            for run in resp.runs:
                style = state_styles.get(run.state, "white")
                table.add_row(
                    run.title,
                    f"[{style}]{run.state}[/{style}]",
                    run.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                    run.run_id,
                    run.session_link or "—",
                )

            console.print()
            console.print(table)
            console.print()

    asyncio.run(_fetch())


@main.command()
def models() -> None:
    """List available Oz models."""
    import shutil
    import subprocess

    oz_path = shutil.which("oz")
    if not oz_path:
        console.print("[red]Could not find 'oz' on PATH.[/]")
        raise SystemExit(1)

    result = subprocess.run(
        [oz_path, "model", "list", "--output-format", "text"],
        capture_output=True,
        text=True,
        shell=True,
    )
    if result.returncode == 0:
        console.print(result.stdout)
    else:
        console.print(f"[red]Failed to list models:[/] {result.stderr}")
