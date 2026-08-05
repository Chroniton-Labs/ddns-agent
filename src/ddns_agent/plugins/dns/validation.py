import inspect
from typing import cast

from ddns_agent.plugins.dns.base import DNSProvider
from ddns_agent.plugins.validation import InvalidProviderError

_REQUIRED_ASYNC_METHODS = (
    "get_record",
    "set_record",
    "close",
)


def validate_dns_provider(candidate: object) -> DNSProvider:
    if not isinstance(candidate, DNSProvider):
        raise InvalidProviderError(
            "Object does not satisfy the DNSProvider protocol"
        )

    problems: list[str] = []

    for name in _REQUIRED_ASYNC_METHODS:
        method = getattr(candidate, name, None)

        if method is None:
            problems.append(f"missing {name}()")
            continue

        if not callable(method):
            problems.append(f"{name!r} is not callable")
            continue

        if not inspect.iscoroutinefunction(method):
            problems.append(f"{name}() must be async")

    if problems:
        raise InvalidProviderError("; ".join(problems))

    return cast(DNSProvider, candidate)