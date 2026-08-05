from pathlib import Path

from ddns_agent.plugins.exceptions import (
    ProviderConfigurationError,
    SecretNotFoundError,
)
from ddns_agent.plugins.secrets.dotenv.config import DotenvSecretsConfig


class DotenvSecretsProvider:
    """Resolve secrets from a .env file.

    Parsing is delegated to python-dotenv (the same engine pydantic-settings
    uses), so quoting, ``export`` prefixes, comments, and ``${VAR}``
    interpolation behave as expected. python-dotenv is an optional dependency;
    install it with the ``dotenv`` extra.
    """

    def __init__(self, config: DotenvSecretsConfig) -> None:
        self._config = config
        self._values: dict[str, str | None] | None = None

    async def get_secret(self, key: str) -> str:
        value = self._load().get(key)

        if value is None:
            raise SecretNotFoundError(
                f"Secret {key!r} is not present in {self._config.path!r}"
            )

        return value

    async def close(self) -> None:
        return None

    def _load(self) -> dict[str, str | None]:
        if self._values is None:
            self._values = self._read()

        return self._values

    def _read(self) -> dict[str, str | None]:
        try:
            from dotenv import dotenv_values
        except ImportError as exc:
            raise ProviderConfigurationError(
                "The 'dotenv' secrets backend requires python-dotenv; "
                "install it with the 'dotenv' extra: "
                "pip install 'ddns-agent[dotenv]'"
            ) from exc

        path = Path(self._config.path)

        if not path.is_file():
            raise ProviderConfigurationError(
                f"Dotenv file {self._config.path!r} does not exist"
            )

        return dotenv_values(path, encoding="utf-8")