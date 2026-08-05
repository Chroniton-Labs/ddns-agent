from collections.abc import Mapping
from typing import TypeVar

from ddns_agent.config.models import Config, FamilyDiscovery, ProviderInstance
from ddns_agent.config.resolver import SecretResolver
from ddns_agent.plugins.dns.registry import create_dns_provider_registry
from ddns_agent.plugins.ip.base import IPProvider
from ddns_agent.plugins.ip.discovery import FamilyPlan, IPSource, MultiSourceIPProvider
from ddns_agent.plugins.ip.registry import create_ip_provider_registry
from ddns_agent.plugins.registry import ProviderRegistry
from ddns_agent.plugins.secrets.base import SecretsProvider
from ddns_agent.plugins.secrets.registry import create_secrets_provider_registry
from ddns_agent.retry import RetryPolicy
from ddns_agent.service import RecordBinding, Runtime
from ddns_agent.state import build_state_store

_ProviderT = TypeVar("_ProviderT")

# Backends that need no secrets to construct. A credentialed backend's own
# options may reference ONLY these, which are built first — so a backend can
# bootstrap its credential from ${env:...}/${file:...} without any cycle.
_ROOT_BACKENDS = {"env", "dotenv", "file"}


async def build_runtime(config: Config) -> Runtime:
    resolver = await _build_secret_resolver(config)
    state = await build_state_store(config.agent.state)

    ip_instances = await _build_instances(
        create_ip_provider_registry(), config.ip_providers, resolver
    )
    dns_instances = await _build_instances(
        create_dns_provider_registry(), config.dns_providers, resolver
    )

    ip_backends = {name: inst.type for name, inst in config.ip_providers.items()}
    ip_provider = MultiSourceIPProvider(
        ipv4=_family_plan(config.ip_discovery.ipv4, ip_instances, ip_backends),
        ipv6=_family_plan(config.ip_discovery.ipv6, ip_instances, ip_backends),
    )

    records = tuple(
        RecordBinding(
            zone=record.zone,
            name=record.name,
            record_type=record.type,
            ttl=record.ttl,
            provider_name=record.dns_provider,
            backend=config.dns_providers[record.dns_provider].type,
            dns_provider=dns_instances[record.dns_provider],
        )
        for record in config.records
    )

    return Runtime(
        interval=config.agent.interval,
        ip_provider=ip_provider,
        records=records,
        retry=RetryPolicy(
            attempts=config.agent.retry.attempts,
            backoff=config.agent.retry.backoff_seconds,
            max_backoff=config.agent.retry.max_backoff_seconds,
            jitter=config.agent.retry.jitter,
        ),
        state=state,
        force_refresh=config.agent.state.force_refresh,
    )


async def _build_instances(
    registry: ProviderRegistry[_ProviderT],
    instances: Mapping[str, ProviderInstance],
    resolver: SecretResolver,
) -> dict[str, _ProviderT]:
    built: dict[str, _ProviderT] = {}
    for name, instance in instances.items():
        options = await resolver.resolve(instance.options)
        built[name] = registry.create(instance.type, options)
    return built


def _family_plan(
    discovery: FamilyDiscovery | None,
    instances: Mapping[str, IPProvider],
    backends: Mapping[str, str],
) -> FamilyPlan:
    # Referenced names are validated against ip_providers by Config, so lookups
    # here cannot miss.
    if discovery is None:
        return FamilyPlan()
    providers = tuple(
        IPSource(name, backends[name], instances[name]) for name in discovery.providers
    )
    return FamilyPlan(
        providers=providers,
        policy=discovery.policy,
        minimum_responses=discovery.minimum_responses,
    )


async def _build_secret_resolver(config: Config) -> SecretResolver:
    secrets = create_secrets_provider_registry()

    # Phase 1: root backends — a default env instance, plus any configured
    # env/dotenv/file (which need only paths, never a secret).
    backends: dict[str, SecretsProvider] = {"env": secrets.create("env", {})}
    types: dict[str, str] = {"env": "env"}
    for name, inst in config.secrets_providers.items():
        if inst.type in _ROOT_BACKENDS:
            backends[name] = secrets.create(inst.type, inst.options)
            types[name] = inst.type

    # Phase 2: credentialed backends (vault, aws, ...). Resolve THEIR options
    # against the roots only, so e.g. token = "${env:VAULT_TOKEN}" works, while a
    # reference to another credentialed backend fails cleanly (it isn't in the
    # bootstrap resolver).
    bootstrap = SecretResolver(backends, default="env", types=types)
    for name, inst in config.secrets_providers.items():
        if inst.type not in _ROOT_BACKENDS:
            options = await bootstrap.resolve(inst.options)
            backends[name] = secrets.create(inst.type, options)
            types[name] = inst.type

    return SecretResolver(backends, default="env", types=types)