from ipaddress import IPv4Address, IPv6Address, ip_address

import aiohttp

from ddns_agent.domain.types import IPAddressT
from ddns_agent.metadata import USER_AGENT
from ddns_agent.plugins.exceptions import ProviderResponseError, ProviderTemporaryError
from ddns_agent.plugins.ip.ipify.config import IpifyConfig

DEFAULT_IPV4_URL = "https://api.ipify.org?format=json"
DEFAULT_IPV6_URL = "https://api6.ipify.org?format=json"


class IpifyProvider:
    """Discover public IP addresses using the ipify API."""

    def __init__(
        self,
        config: IpifyConfig,
        *,
        session: aiohttp.ClientSession | None = None,
    ) -> None:
        self._config = config
        self._session = session
        self._owns_session = session is None
        self._closed = False

    async def get_ipv4(self) -> IPv4Address | None:
        return await self._get_ip(DEFAULT_IPV4_URL, IPv4Address)

    async def get_ipv6(self) -> IPv6Address | None:
        return await self._get_ip(DEFAULT_IPV6_URL, IPv6Address)

    async def close(self) -> None:
        if self._closed:
            return

        self._closed = True
        if (
            self._owns_session
            and self._session is not None
            and not self._session.closed
        ):
            await self._session.close()

    async def __aenter__(self) -> IpifyProvider:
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
            raise RuntimeError(
                "IpifyProvider has already been closed"
            )

    def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None:
            timeout = aiohttp.ClientTimeout(
                total=self._config.timeout_seconds,
                connect=min(
                    self._config.timeout_seconds,
                    5.0,
                ),
            )

            self._session = aiohttp.ClientSession(
                timeout=timeout,
                raise_for_status=True,
                headers={
                    "Accept": "application/json",
                    "User-Agent": USER_AGENT,
                },
            )

        return self._session

    async def _get_ip(self, url: str, expected_type: type[IPAddressT]) -> IPAddressT | None:
        self._ensure_open()
        session = self._get_session()

        try:
            async with session.get(url) as response:
                payload = await response.json()
        except aiohttp.ClientConnectorError:
            # This family is not reachable from this host (e.g. no IPv6): a
            # legitimate "no address", not a failure.
            return None
        except (aiohttp.ClientError, TimeoutError) as exc:
            raise ProviderTemporaryError("ipify request failed") from exc

        raw_addr = payload.get("ip")

        try:
            addr = ip_address(raw_addr)
        except ValueError as e:
            raise ProviderResponseError(f"ipify returned invalid IP: {raw_addr!r}") from e

        if not isinstance(addr, expected_type):
            expected_family = (
                "IPv4"
                if expected_type is IPv4Address
                else "IPv6"
            )
            raise ProviderResponseError(
                f"ipify returned {addr.version=}, but "
                f"{expected_family} was requested"
            )

        return addr



