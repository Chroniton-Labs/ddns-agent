import os

from ddns_agent.plugins.exceptions import SecretNotFoundError
from ddns_agent.plugins.secrets.environ.config import EnvSecretsConfig


class EnvSecretsProvider:
    """Resolve secrets from process environment variables."""

    def __init__(self, config: EnvSecretsConfig) -> None:
        self._config = config

    async def get_secret(self, key: str) -> str:
        name = f"{self._config.prefix}{key}"
        value = os.environ.get(name)

        if value is None:
            raise SecretNotFoundError(
                f"Environment variable {name!r} is not set"
            )

        return value

    async def close(self) -> None:
        return None