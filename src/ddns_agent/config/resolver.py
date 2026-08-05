import re
from collections.abc import Mapping
from typing import Any

import structlog

from ddns_agent.config.errors import SecretResolutionError
from ddns_agent.plugins.context import log_fields
from ddns_agent.plugins.exceptions import ProviderError
from ddns_agent.plugins.secrets.base import SecretsProvider

_REFERENCE = re.compile(r"\$\{([^}]+)\}")

logger = structlog.get_logger(__name__)


class SecretResolver:
    """Resolves ``${backend:key}`` references in config option values.

    A bare ``${KEY}`` (no ``backend:`` prefix) uses the default backend.
    Resolved values are cached per (backend, key) for the resolver's lifetime.
    """

    def __init__(
        self,
        backends: Mapping[str, SecretsProvider],
        *,
        default: str,
        types: Mapping[str, str] | None = None,
    ) -> None:
        self._backends = dict(backends)
        self._default = default
        self._types = dict(types or {})
        self._cache: dict[tuple[str, str], str] = {}

    async def resolve(self, options: Mapping[str, Any]) -> dict[str, Any]:
        """Return a copy of ``options`` with every reference resolved."""
        return await self._walk(options)

    async def _walk(self, value: Any) -> Any:
        if isinstance(value, str):
            return await self._interpolate(value)
        if isinstance(value, Mapping):
            return {key: await self._walk(item) for key, item in value.items()}
        if isinstance(value, list):
            return [await self._walk(item) for item in value]
        return value  # int / float / bool / None — nothing to resolve

    async def _interpolate(self, text: str) -> str:
        references = {match.group(1) for match in _REFERENCE.finditer(text)}
        if not references:
            return text
        resolved = {ref: await self._resolve_reference(ref) for ref in references}
        return _REFERENCE.sub(lambda match: resolved[match.group(1)], text)

    async def _resolve_reference(self, reference: str) -> str:
        if ":" in reference:
            backend_name, _, key = reference.partition(":")
        else:
            backend_name, key = self._default, reference
        backend_name, key = backend_name.strip(), key.strip()

        cache_key = (backend_name, key)
        if cache_key in self._cache:
            return self._cache[cache_key]

        backend = self._backends.get(backend_name)
        if backend is None:
            known = ", ".join(sorted(self._backends)) or "none"
            raise SecretResolutionError(
                f"unknown secrets backend {backend_name!r} in reference "
                f"${{{reference}}}; configured backends: {known}"
            )

        try:
            value = await backend.get_secret(key)
        except ProviderError as exc:
            raise SecretResolutionError(
                f"reference ${{{reference}}} could not be resolved: {exc}"
            ) from exc

        # Log the resolution (key only, never the value) with backend identity
        # and any context the backend surfaces (e.g. a vault address/principal).
        logger.debug(
            "secret.resolved",
            key=key,
            **log_fields(
                backend_name, self._types.get(backend_name, backend_name), backend
            ),
        )

        self._cache[cache_key] = value
        return value