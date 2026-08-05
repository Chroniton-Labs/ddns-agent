from ddns_agent.plugins.base import ProviderPlugin
from ddns_agent.plugins.ip.base import IP_PROVIDER_API_VERSION
from ddns_agent.plugins.ip.echoip.config import EchoIPConfig
from ddns_agent.plugins.ip.echoip.provider import EchoIPProvider


def create_provider(
    config: EchoIPConfig,
) -> EchoIPProvider:
    return EchoIPProvider(config)


PLUGIN = ProviderPlugin(
    api_version=IP_PROVIDER_API_VERSION,
    plugin_version="0.1.0",
    display_name="echoip",
    config_model=EchoIPConfig,
    create=create_provider,
)
