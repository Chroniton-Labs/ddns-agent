import asyncio
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import structlog

from ddns_agent.domain.types import IPAddress, RecordType
from ddns_agent.plugins.context import log_fields
from ddns_agent.plugins.dns.base import DNSProvider, DNSRecord
from ddns_agent.plugins.exceptions import ProviderError, ProviderTemporaryError
from ddns_agent.plugins.ip.base import IPProvider
from ddns_agent.retry import OnRetry, RetryPolicy, with_retry
from ddns_agent.state import InMemoryStateStore, RecordState, StateStore, state_key

logger = structlog.get_logger(__name__)


def _retry_logger(event: str, **context: object) -> OnRetry:
    def hook(attempt: int, exc: ProviderTemporaryError, delay: float) -> None:
        logger.warning(
            event, attempt=attempt, delay=round(delay, 2), error=str(exc), **context
        )

    return hook


@dataclass(frozen=True, slots=True)
class RecordBinding:
    """One managed DNS record plus the provider that owns it."""

    zone: str
    name: str
    record_type: RecordType
    ttl: int
    provider_name: str
    backend: str
    dns_provider: DNSProvider


@dataclass(frozen=True, slots=True)
class Runtime:
    """Everything the agent needs to run, assembled from config."""

    interval: timedelta
    ip_provider: IPProvider
    records: tuple[RecordBinding, ...]
    retry: RetryPolicy = RetryPolicy()
    state: StateStore = field(default_factory=InMemoryStateStore)
    force_refresh: timedelta | None = None

    async def aclose(self) -> None:
        """Close every underlying provider exactly once, then the state store.

        A single DNS provider instance may back several records, so providers
        are de-duplicated by identity before closing.
        """
        seen: set[int] = set()
        providers = (self.ip_provider, *(binding.dns_provider for binding in self.records))
        for provider in providers:
            if id(provider) not in seen:
                seen.add(id(provider))
                await provider.close()
        await self.state.close()


@dataclass(frozen=True, slots=True)
class SyncOutcome:
    """Result of reconciling one record in a sync cycle."""

    zone: str
    name: str
    record_type: RecordType
    previous: tuple[str, ...] | None
    current: str | None
    changed: bool
    error: Exception | None = None
    from_cache: bool = False
    context: Mapping[str, object] = field(default_factory=dict)


async def sync_once(
    runtime: Runtime, *, dry_run: bool = False, now: datetime | None = None
) -> list[SyncOutcome]:
    """Reconcile every record once.

    Each family is discovered once, then records reconcile concurrently with
    per-record error isolation. A record whose discovered address already
    matches the cached, DNS-confirmed value takes a fast path that issues no
    DNS calls, unless it is due for a forced refresh. ``dry_run`` reads and
    compares but never writes DNS or the cache.
    """
    if now is None:
        now = datetime.now(UTC)

    families = {binding.record_type for binding in runtime.records}
    discovered = {
        family: await _discover(runtime.ip_provider, family, runtime.retry)
        for family in families
    }

    outcomes = list(
        await asyncio.gather(
            *(
                _reconcile(
                    binding,
                    *discovered[binding.record_type],
                    retry=runtime.retry,
                    dry_run=dry_run,
                    store=runtime.state,
                    force_refresh=runtime.force_refresh,
                    now=now,
                )
                for binding in runtime.records
            )
        )
    )

    if not dry_run:
        live = {
            state_key(b.provider_name, b.zone, b.name, b.record_type.value)
            for b in runtime.records
        }
        runtime.state.prune(live)
        await runtime.state.flush()

    return outcomes


async def _discover(
    ip_provider: IPProvider, family: RecordType, retry: RetryPolicy
) -> tuple[IPAddress | None, ProviderError | None]:
    accessor = ip_provider.get_ipv4 if family is RecordType.A else ip_provider.get_ipv6
    try:
        address = await with_retry(
            retry, accessor, on_retry=_retry_logger("ip.retry", family=family.value)
        )
        return address, None
    except ProviderError as exc:
        return None, exc


async def _reconcile(
    binding: RecordBinding,
    address: IPAddress | None,
    discovery_error: ProviderError | None,
    *,
    retry: RetryPolicy,
    dry_run: bool,
    store: StateStore,
    force_refresh: timedelta | None,
    now: datetime,
) -> SyncOutcome:
    def outcome(
        *,
        previous: tuple[str, ...] | None = None,
        current: str | None = None,
        changed: bool = False,
        error: Exception | None = None,
        from_cache: bool = False,
    ) -> SyncOutcome:
        return SyncOutcome(
            zone=binding.zone,
            name=binding.name,
            record_type=binding.record_type,
            previous=previous,
            current=current,
            changed=changed,
            error=error,
            from_cache=from_cache,
            # Computed per return so a provider's context (e.g. the GCP principal,
            # known only once its client has authenticated) is as complete as
            # possible by the time the outcome is built.
            context=log_fields(
                binding.provider_name, binding.backend, binding.dns_provider
            ),
        )

    if discovery_error is not None:
        return outcome(error=discovery_error)

    current = str(address) if address is not None else None
    key = state_key(
        binding.provider_name, binding.zone, binding.name, binding.record_type.value
    )

    # Fast path: discovered address already matches the last DNS-confirmed value
    # and the record is not due for a forced re-check -> zero DNS calls.
    if not dry_run and current is not None:
        cached = store.get(key)
        due = cached is None or (
            force_refresh is not None and (now - cached.confirmed_at) >= force_refresh
        )
        if cached is not None and cached.values == (current,) and not due:
            return outcome(previous=cached.values, current=current, from_cache=True)

    dns = binding.dns_provider
    on_retry = _retry_logger(
        "dns.retry",
        zone=binding.zone,
        name=binding.name,
        type=binding.record_type.value,
    )
    try:
        existing = await with_retry(
            retry,
            lambda: dns.get_record(
                zone=binding.zone, name=binding.name, record_type=binding.record_type
            ),
            on_retry=on_retry,
        )
        previous = existing.values if existing is not None else None

        if current is None:
            return outcome(previous=previous)

        if existing is not None and existing.values == (current,):
            if not dry_run:
                store.put(key, RecordState((current,), now))
            return outcome(previous=previous, current=current)

        if not dry_run:
            record = DNSRecord(
                zone=binding.zone,
                name=binding.name,
                record_type=binding.record_type,
                values=(current,),
                ttl=binding.ttl,
            )
            await with_retry(retry, lambda: dns.set_record(record), on_retry=on_retry)
            store.put(key, RecordState((current,), now))
        return outcome(previous=previous, current=current, changed=True)
    except ProviderError as exc:
        return outcome(current=current, error=exc)
