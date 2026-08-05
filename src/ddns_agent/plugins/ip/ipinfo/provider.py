from ipaddress import IPv4Address, IPv6Address, ip_address

import aiohttp

from ddns_agent.domain.types import IPAddressT
from ddns_agent.metadata import USER_AGENT
from ddns_agent.plugins.exceptions import (
    ProviderConfigurationError,
    ProviderResponseError,
    ProviderTemporaryError,
)
from ddns_agent.plugins.ip.ipinfo.config import IPInfoConfig

_PATHS = {"lite": "lite/me", "core": "lookup/me"}


class IPInfoProvider:
    """Discover public IP addresses using the ipinfo.io API (lite or core).

    Address family is forced by hostname: ``v4.api.ipinfo.io`` /
    ``v6.api.ipinfo.io`` are single-family names, so one shared session suffices
    and a host with no IPv6 simply fails to connect (reported as no address).
    """

    def __init__(
        self,
        config: IPInfoConfig,
        *,
        session: aiohttp.ClientSession | None = None,
    ) -> None:
        self._config = config
        self._path = _PATHS[config.api]
        self._session = session
        self._owns_session = session is None
        self._closed = False

    async def get_ipv4(self) -> IPv4Address | None:
        return await self._get_ip("v4", IPv4Address)

    async def get_ipv6(self) -> IPv6Address | None:
        return await self._get_ip("v6", IPv6Address)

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

    async def __aenter__(self) -> "IPInfoProvider":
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
            raise RuntimeError("IPInfoProvider has already been closed")

    def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None:
            timeout = aiohttp.ClientTimeout(
                total=self._config.timeout_seconds,
                connect=min(self._config.timeout_seconds, 5.0),
            )
            self._session = aiohttp.ClientSession(
                timeout=timeout,
                raise_for_status=True,
                headers={
                    "Accept": "application/json",
                    "User-Agent": USER_AGENT,
                    "Authorization": f"Bearer {self._config.token}",
                },
            )

        return self._session

    async def _get_ip(
        self, family: str, expected_type: type[IPAddressT]
    ) -> IPAddressT | None:
        self._ensure_open()
        session = self._get_session()
        url = f"https://{family}.api.ipinfo.io/{self._path}"

        try:
            async with session.get(url) as response:
                payload = await response.json()
        except aiohttp.ClientConnectorError:
            # This family is not reachable from this host (e.g. no IPv6): a
            # legitimate "no address", not a failure.
            return None
        except aiohttp.ClientResponseError as exc:
            if exc.status in (401, 403):
                raise ProviderConfigurationError(
                    "ipinfo rejected the API token"
                ) from exc
            raise ProviderTemporaryError("ipinfo request failed") from exc
        except (aiohttp.ClientError, TimeoutError) as exc:
            raise ProviderTemporaryError("ipinfo request failed") from exc

        raw_addr = payload.get("ip")

        try:
            addr = ip_address(raw_addr)
        except ValueError as exc:
            raise ProviderResponseError(
                f"ipinfo returned invalid IP: {raw_addr!r}"
            ) from exc

        if not isinstance(addr, expected_type):
            expected_family = "IPv4" if expected_type is IPv4Address else "IPv6"
            raise ProviderResponseError(
                f"ipinfo returned a v{addr.version} address, "
                f"but {expected_family} was requested"
            )

        return addr