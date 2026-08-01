from ddns_agent.plugins.dns.base import DNS_PROVIDER_API_VERSION, DNSProvider
from ddns_agent.plugins.dns.validation import validate_dns_provider
from ddns_agent.plugins.registry import ProviderRegistry


def create_dns_provider_registry() -> ProviderRegistry[DNSProvider]:
    return ProviderRegistry(
        entry_point_group="ddns_agent.dns_providers",
        api_version=DNS_PROVIDER_API_VERSION,
        kind="DNS provider",
        validate_provider=validate_dns_provider,
    )
