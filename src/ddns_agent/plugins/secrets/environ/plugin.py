from ddns_agent.plugins.base import ProviderPlugin
from ddns_agent.plugins.secrets.base import SECRETS_PROVIDER_API_VERSION
from ddns_agent.plugins.secrets.environ.config import EnvSecretsConfig
from ddns_agent.plugins.secrets.environ.provider import EnvSecretsProvider


def create_provider(
    config: EnvSecretsConfig,
) -> EnvSecretsProvider:
    return EnvSecretsProvider(config)


PLUGIN = ProviderPlugin(
    api_version=SECRETS_PROVIDER_API_VERSION,
    plugin_version="0.1.0",
    display_name="Environment variables",
    config_model=EnvSecretsConfig,
    create=create_provider,
)