from ddns_agent.plugins.base import ProviderPlugin
from ddns_agent.plugins.ip.base import IP_PROVIDER_API_VERSION
from ddns_agent.plugins.ip.ipify.config import IpifyConfig
from ddns_agent.plugins.ip.ipify.provider import IpifyProvider


def create_provider(
    config: IpifyConfig,
) -> IpifyProvider:
    return IpifyProvider(config)


PLUGIN = ProviderPlugin(
    api_version=IP_PROVIDER_API_VERSION,
    plugin_version="0.1.0",
    display_name="ipify",
    config_model=IpifyConfig,
    create=create_provider,
)
