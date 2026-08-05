import socket
from ipaddress import IPv4Address, IPv6Address, ip_address

import aiohttp

from ddns_agent.domain.types import IPAddressT
from ddns_agent.metadata import USER_AGENT
from ddns_agent.plugins.exceptions import (
    ProviderResponseError,
    ProviderTemporaryError,
)
from ddns_agent.plugins.ip.echoip.config import EchoIPConfig


class EchoIPProvider:
    """Discover public IP addresses using an echoip-style service.

    The address family is forced per request (via the connector), because the
    service reports whichever address the connection arrived on — so ``get_ipv4``
    must connect over IPv4 and ``get_ipv6`` over IPv6. One session is kept per
    family, since ``family`` is a connector-level setting.
    """

    def __init__(self, config: EchoIPConfig) -> None:
        self._config = config
        self._sessions: dict[int, aiohttp.ClientSession] = {}
        self._closed = False

    async def get_ipv4(self) -> IPv4Address | None:
        return await self._get_ip(socket.AF_INET, IPv4Address)

    async def get_ipv6(self) -> IPv6Address | None:
        return await self._get_ip(socket.AF_INET6, IPv6Address)

    async def close(self) -> None:
        if self._closed:
            return

        self._closed = True
        for session in self._sessions.values():
            if not session.closed:
                await session.close()

    async def __aenter__(self) -> "EchoIPProvider":
        self._ensure_open()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: object | None,
    ) -> None:
        await self.close()

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("EchoIPProvider has already been closed")

    def _session(self, family: int) -> aiohttp.ClientSession:
        session = self._sessions.get(family)
        if session is None:
            timeout = aiohttp.ClientTimeout(
                total=self._config.timeout_seconds,
                connect=min(self._config.timeout_seconds, 5.0),
            )
            session = aiohttp.ClientSession(
                connector=aiohttp.TCPConnector(family=family),
                timeout=timeout,
                raise_for_status=True,
                headers={
                    "Accept": "application/json",
                    "User-Agent": USER_AGENT,
                },
            )
            self._sessions[family] = session

        return session

    async def _get_ip(
        self, family: int, expected_type: type[IPAddressT]
    ) -> IPAddressT | None:
        self._ensure_open()

        try:
            async with self._session(family).get(self._config.host) as response:
                payload = await response.json()
        except aiohttp.ClientConnectorError:
            # This family is not reachable from this host (e.g. no IPv6): a
            # legitimate "no address", not a failure.
            return None
        except (aiohttp.ClientError, TimeoutError) as exc:
            raise ProviderTemporaryError("echoip request failed") from exc

        raw_addr = payload.get("ip")

        try:
            addr = ip_address(raw_addr)
        except ValueError as exc:
            raise ProviderResponseError(
                f"echoip returned invalid IP: {raw_addr!r}"
            ) from exc

        # The family was forced, so a mismatch is anomalous; treat as no result.
        return addr if isinstance(addr, expected_type) else None