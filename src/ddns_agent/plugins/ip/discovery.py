import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from ipaddress import IPv4Address, IPv6Address, ip_address
from typing import NamedTuple, TypeVar, cast

import structlog

from ddns_agent.domain.types import DiscoveryPolicy
from ddns_agent.plugins.context import log_fields
from ddns_agent.plugins.exceptions import ProviderError, ProviderTemporaryError
from ddns_agent.plugins.ip.base import IPProvider

_Address = TypeVar("_Address", IPv4Address, IPv6Address)

logger = structlog.get_logger(__name__)


class IPSource(NamedTuple):
    """One named, ranked IP provider instance plus its backend type."""

    name: str
    backend: str
    provider: IPProvider


def default_quorum(provider_count: int) -> int:
    """Auto majority quorum for a given number of providers.

    <= 2 providers -> 1 (a majority is meaningless; tolerate one being down).
    >= 3 providers -> a real majority, ``n // 2 + 1`` (2-of-3, 3-of-4, ...).
    """
    if provider_count <= 2:
        return 1
    return provider_count // 2 + 1


@dataclass(frozen=True, slots=True)
class FamilyPlan:
    """Ranked providers and resolution policy for one address family."""

    providers: tuple[IPSource, ...] = ()
    policy: DiscoveryPolicy = DiscoveryPolicy.PRIORITY
    minimum_responses: int | None = None  # None -> default_quorum(len(providers))


class MultiSourceIPProvider:
    """Composite IPProvider resolving each family from ranked, named providers.

    Per family, the resolution policy is either:

    - ``priority``: try providers in list order; the first address wins and the
      rest are not queried (short-circuit).
    - ``majority``: query all providers concurrently; the address returned by
      the most providers wins, provided it reaches the quorum
      (``minimum_responses``, or an auto quorum from the provider count).

    Every queried provider's result is logged at DEBUG (``ip.resolved`` with the
    address, or ``ip.no_address``) or WARNING (``ip.provider_failed``); the
    chosen address is logged at INFO (``ip.selected``).
    """

    def __init__(
        self,
        *,
        ipv4: FamilyPlan | None = None,
        ipv6: FamilyPlan | None = None,
    ) -> None:
        self._ipv4 = ipv4 or FamilyPlan()
        self._ipv6 = ipv6 or FamilyPlan()

    async def get_ipv4(self) -> IPv4Address | None:
        return await self._resolve(self._ipv4, lambda p: p.get_ipv4(), "ipv4")

    async def get_ipv6(self) -> IPv6Address | None:
        return await self._resolve(self._ipv6, lambda p: p.get_ipv6(), "ipv6")

    async def _resolve(
        self,
        plan: FamilyPlan,
        accessor: Callable[[IPProvider], Awaitable[_Address | None]],
        family: str,
    ) -> _Address | None:
        if plan.policy is DiscoveryPolicy.MAJORITY:
            return await self._majority(plan, accessor, family)
        return await self._priority(plan, accessor, family)

    async def _query(
        self,
        source: IPSource,
        accessor: Callable[[IPProvider], Awaitable[_Address | None]],
        family: str,
    ) -> tuple[str, _Address | None, ProviderError | None]:
        fields = log_fields(source.name, source.backend, source.provider)
        try:
            address = await accessor(source.provider)
        except ProviderError as exc:
            logger.warning("ip.provider_failed", family=family, error=str(exc), **fields)
            return source.name, None, exc

        if address is None:
            logger.debug("ip.no_address", family=family, **fields)
        else:
            logger.debug("ip.resolved", family=family, address=str(address), **fields)
        return source.name, address, None

    async def _priority(
        self,
        plan: FamilyPlan,
        accessor: Callable[[IPProvider], Awaitable[_Address | None]],
        family: str,
    ) -> _Address | None:
        errors = 0
        answered = False

        for source in plan.providers:
            _, address, error = await self._query(source, accessor, family)
            if error is not None:
                errors += 1
                continue
            answered = True
            if address is not None:
                logger.info(
                    "ip.selected",
                    family=family,
                    policy="priority",
                    address=str(address),
                    **log_fields(source.name, source.backend, source.provider),
                )
                return address

        if not answered and errors:
            raise ProviderTemporaryError(
                f"all {errors} IP provider(s) failed for {family}"
            )
        return None

    async def _majority(
        self,
        plan: FamilyPlan,
        accessor: Callable[[IPProvider], Awaitable[_Address | None]],
        family: str,
    ) -> _Address | None:
        results = await asyncio.gather(
            *(self._query(source, accessor, family) for source in plan.providers)
        )

        tally: dict[str, list[str]] = {}
        for name, address, _error in results:
            if address is not None:
                tally.setdefault(str(address), []).append(name)

        if not tally:
            return None

        required = plan.minimum_responses
        if required is None:
            required = default_quorum(len(plan.providers))

        winner = max(tally, key=lambda addr: len(tally[addr]))
        votes = len(tally[winner])
        counts = {addr: len(names) for addr, names in tally.items()}

        if votes < required:
            logger.warning(
                "ip.no_consensus", family=family, required=required, counts=counts
            )
            return None

        logger.info(
            "ip.selected",
            family=family,
            policy="majority",
            address=winner,
            providers=tally[winner],
            votes=votes,
            required=required,
            counts=counts,
        )
        return cast(_Address, ip_address(winner))  # family forced -> concrete type

    async def close(self) -> None:
        seen: set[int] = set()
        for source in (*self._ipv4.providers, *self._ipv6.providers):
            if id(source.provider) not in seen:  # one provider may serve both families
                seen.add(id(source.provider))
                await source.provider.close()