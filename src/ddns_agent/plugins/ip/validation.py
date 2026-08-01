import inspect
from typing import cast

from ddns_agent.plugins.ip.base import IPProvider
from ddns_agent.plugins.validation import InvalidProviderError


def validate_ip_provider(candidate: object) -> IPProvider:
    if not isinstance(candidate, IPProvider):
        raise InvalidProviderError(
            "Object does not satisfy the IPProvider protocol"
        )

    problems: list[str] = []

    for name in ("get_ipv4", "get_ipv6", "close"):
        method = getattr(candidate, name, None)

        if method is None:
            problems.append(f"missing {name}()")
        elif not callable(method):
            problems.append(f"{name!r} is not callable")
        elif not inspect.iscoroutinefunction(method):
            problems.append(f"{name}() must be async")

    if problems:
        raise InvalidProviderError("; ".join(problems))

    return cast(IPProvider, candidate)