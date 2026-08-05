import tomllib
from pathlib import Path

from pydantic import ValidationError

from ddns_agent.config.errors import ConfigError
from ddns_agent.config.models import Config


def load_config(filepath: Path) -> Config:
    try:
        with open(filepath, "rb") as config_file:
            data = tomllib.load(config_file)
    except OSError as e:
        raise ConfigError(f"cannot read config file {filepath}: {e}") from e
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"invalid TOML in {filepath}: {e}") from e

    try:
        return Config.model_validate(data)
    except ValidationError as e:
        raise ConfigError(f"invalid configuration in {filepath}: {e}") from e

