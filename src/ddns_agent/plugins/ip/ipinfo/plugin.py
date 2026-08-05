from ddns_agent.plugins.base import ProviderPlugin
from ddns_agent.plugins.ip.base import IP_PROVIDER_API_VERSION
from ddns_agent.plugins.ip.ipinfo.config import IPInfoConfig
from ddns_agent.plugins.ip.ipinfo.provider import IPInfoProvider


def create_provider(
    config: IPInfoConfig,
) -> IPInfoProvider:
    return IPInfoProvider(config)


PLUGIN = ProviderPlugin(
    api_version=IP_PROVIDER_API_VERSION,
    plugin_version="0.1.0",
    display_name="ipinfo",
    config_model=IPInfoConfig,
    create=create_provider,
)