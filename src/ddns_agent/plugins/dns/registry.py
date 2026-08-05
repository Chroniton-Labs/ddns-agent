from ddns_agent.plugins.dns.base import DNS_PROVIDER_API_VERSION, DNSProvider
from ddns_agent.plugins.dns.validation import validate_dns_provider
from ddns_agent.plugins.registry import ProviderRegistry
from ddns_agent.plugins.registry_types import BuiltinPlugin


def create_dns_provider_registry() -> ProviderRegistry[DNSProvider]:
    return ProviderRegistry(
        entry_point_group="ddns_agent.dns_providers",
        api_version=DNS_PROVIDER_API_VERSION,
        kind="DNS provider",
        validate_provider=validate_dns_provider,
        builtins={
            "mock": BuiltinPlugin("ddns_agent.plugins.dns.mock", "PLUGIN"),
            "gcp": BuiltinPlugin("ddns_agent.plugins.dns.gcp_cloud_dns", "PLUGIN"),
        },
    )