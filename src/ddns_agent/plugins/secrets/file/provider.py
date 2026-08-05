from pathlib import Path

from ddns_agent.plugins.exceptions import (
    ProviderConfigurationError,
    SecretNotFoundError,
)
from ddns_agent.plugins.secrets.file.config import FileSecretsConfig


class FileSecretsProvider:
    """Resolve secrets from a directory of files, one file per secret.

    Follows the Docker/Kubernetes/systemd convention (e.g. Docker secrets under
    ``/run/secrets``): each secret is a file named by its key, and the file's
    contents are the value. When ``strip`` is set (the default) trailing
    newlines are removed, which avoids the common trailing-``\\n`` footgun.
    """

    def __init__(self, config: FileSecretsConfig) -> None:
        self._config = config

    async def get_secret(self, key: str) -> str:
        directory = Path(self._config.directory)

        if not directory.is_dir():
            raise ProviderConfigurationError(
                f"Secrets directory {self._config.directory!r} does not exist"
            )

        directory = directory.resolve()
        candidate = (directory / key).resolve()

        if directory != candidate and directory not in candidate.parents:
            raise SecretNotFoundError(
                f"Secret {key!r} resolves outside {self._config.directory!r}"
            )

        try:
            value = candidate.read_text(encoding="utf-8")
        except OSError as exc:
            raise SecretNotFoundError(
                f"Secret {key!r} is not present in {self._config.directory!r}"
            ) from exc

        if self._config.strip:
            value = value.rstrip("\r\n")

        return value

    async def close(self) -> None:
        return None