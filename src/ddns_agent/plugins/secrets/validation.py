import inspect
from typing import cast

from ddns_agent.plugins.secrets.base import SecretsProvider
from ddns_agent.plugins.validation import InvalidProviderError


def validate_secrets_provider(candidate: object) -> SecretsProvider:
    if not isinstance(candidate, SecretsProvider):
        raise InvalidProviderError(
            "Object does not satisfy the SecretsProvider protocol"
        )

    problems: list[str] = []

    for name in ("get_secret", "close"):
        method = getattr(candidate, name, None)

        if method is None:
            problems.append(f"missing {name}()")
        elif not callable(method):
            problems.append(f"{name!r} is not callable")
        elif not inspect.iscoroutinefunction(method):
            problems.append(f"{name}() must be async")

    if problems:
        raise InvalidProviderError("; ".join(problems))

    return cast(SecretsProvider, candidate)