from dataclasses import dataclass
from typing import Protocol, runtime_checkable

DNS_PROVIDER_API_VERSION = 1


@dataclass(frozen=True, slots=True)
class DNSRecord:
    zone: str
    name: str
    record_type: str
    values: tuple[str, ...]
    ttl: int


@runtime_checkable
class DNSProvider(Protocol):
    async def get_record(
        self,
        *,
        zone: str,
        name: str,
        record_type: str,
    ) -> DNSRecord | None:
        """Return the current DNS record."""

    async def set_record(
        self,
        record: DNSRecord,
    ) -> None:
        """Create or replace a DNS record."""

    async def close(self) -> None:
        """Release resources held by the provider."""
