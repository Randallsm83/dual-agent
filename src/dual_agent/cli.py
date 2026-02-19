"""CLI entry point for dual-agent orchestrator."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Optional

import click
from rich.console import Console

from .config import default_config_path, ensure_config_exists, load_config
from .models import DualAgentConfig
from .orchestrator import run_dual_agents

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
def main(
    ctx: click.Context,
    prompt: Optional[str],
    fast_model: Optional[str],
    deep_model: Optional[str],
    environment: Optional[str],
    api_key: Optional[str],
    config_path: Optional[Path],
    no_monitor: bool,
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

    if no_monitor:
        cfg.poll_interval = 0

    # Run the orchestrator.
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
