import os
from pathlib import Path

import platformdirs

_APP, _ENV, _FILE = "ddns-agent", "DDNS_AGENT_CONFIG", "config.toml"


def resolve_config_path(explicit: str | None) -> Path:
    if explicit:
        p = Path(explicit)
        if not p.is_file():
            raise FileNotFoundError(f"--config file not found: {explicit}")
        return p
    if env := os.environ.get(_ENV):
        p = Path(env)
        if not p.is_file():
            raise FileNotFoundError(f"{_ENV} points to a missing file: {env}")
        return p
    for p in (
            Path.cwd() / _FILE,
            Path(platformdirs.user_config_dir(_APP)) / _FILE,
            Path("/etc") / _APP / _FILE,
    ):
        if p.is_file():
            return p
    raise FileNotFoundError(f"no config found; pass --config, set {_ENV}, or create ./{_FILE}")