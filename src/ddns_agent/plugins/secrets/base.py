from typing import Protocol, runtime_checkable

SECRETS_PROVIDER_API_VERSION = 1


@runtime_checkable
class SecretsProvider(Protocol):
    async def get_secret(self, key: str) -> str:
        """Return the secret value for ``key``.

        Raises SecretNotFoundError if the key is absent.
        """

    async def close(self) -> None:
        """Release resources held by the provider."""
