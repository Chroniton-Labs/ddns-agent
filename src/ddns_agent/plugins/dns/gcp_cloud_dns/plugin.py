from ddns_agent.plugins.base import ProviderPlugin
from ddns_agent.plugins.dns.base import DNS_PROVIDER_API_VERSION
from ddns_agent.plugins.dns.gcp_cloud_dns.config import GcpCloudDnsConfig
from ddns_agent.plugins.dns.gcp_cloud_dns.provider import GcpCloudDnsProvider


def create_provider(
    config: GcpCloudDnsConfig,
) -> GcpCloudDnsProvider:
    return GcpCloudDnsProvider(config)


PLUGIN = ProviderPlugin(
    api_version=DNS_PROVIDER_API_VERSION,
    plugin_version="0.1.0",
    display_name="Google Cloud DNS",
    config_model=GcpCloudDnsConfig,
    create=create_provider,
)