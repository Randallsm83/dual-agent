"""Configuration loading from XDG-compliant paths."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import yaml

from .models import DualAgentConfig


def _xdg_config_home() -> Path:
    """Return XDG_CONFIG_HOME, defaulting to ~/.config."""
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))


def default_config_path() -> Path:
    return _xdg_config_home() / "dual-agent" / "config.yaml"


def load_config(path: Optional[Path] = None) -> DualAgentConfig:
    """Load config from YAML file, falling back to defaults.

    Precedence: explicit path > XDG default > built-in defaults.
    """
    config_path = path or default_config_path()

    if config_path.exists():
        with open(config_path) as f:
            raw = yaml.safe_load(f) or {}
        return DualAgentConfig.model_validate(raw)

    return DualAgentConfig()


def ensure_config_exists() -> Path:
    """Create default config file if it doesn't exist. Returns the path."""
    config_path = default_config_path()
    if not config_path.exists():
        config_path.parent.mkdir(parents=True, exist_ok=True)
        defaults = DualAgentConfig()
        with open(config_path, "w") as f:
            yaml.dump(
                defaults.model_dump(exclude_none=True),
                f,
                default_flow_style=False,
                sort_keys=False,
            )
    return config_path
