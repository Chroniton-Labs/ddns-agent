from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class SupportsLogContext(Protocol):
    def log_context(self) -> Mapping[str, object]:
        """Non-secret fields describing this provider instance, for logs."""


def provider_context(
    *, principal: str | None = None, **extra: object
) -> dict[str, object]:
    """Build a provider's log context.

    ``principal`` is the one suggested standard field — who the provider
    authenticated as — and is dropped when unknown. Any other fields are passed
    through as keyword arguments, so a plugin can surface whatever it likes.
    """
    context: dict[str, object] = {}
    if principal is not None:
        context["principal"] = principal
    context.update(extra)
    return context


def log_fields(name: str, backend: str, provider: object) -> dict[str, object]:
    """Identity (always) plus the provider's own context (if it offers any).

    ``name`` is the configured instance name, ``backend`` its provider type;
    both are threaded from config so every provider is identified in logs, even
    those that do not implement :class:`SupportsLogContext`.
    """
    fields: dict[str, object] = {"provider": name, "backend": backend}
    if isinstance(provider, SupportsLogContext):
        fields.update(provider.log_context())
    return fields