from ipaddress import IPv4Address, IPv6Address
from typing import Protocol, runtime_checkable

IP_PROVIDER_API_VERSION = 1


@runtime_checkable
class IPProvider(Protocol):
    async def get_ipv4(self) -> IPv4Address | None:
        """Discover the current public IPv4 address."""

    async def get_ipv6(self) -> IPv6Address | None:
        """Discover the current public IPv6 address."""

    async def close(self) -> None:
        """Release resources held by the provider."""
