from ddns_agent.plugins.base import ProviderPlugin
from ddns_agent.plugins.secrets.base import SECRETS_PROVIDER_API_VERSION
from ddns_agent.plugins.secrets.dotenv.config import DotenvSecretsConfig
from ddns_agent.plugins.secrets.dotenv.provider import DotenvSecretsProvider


def create_provider(
    config: DotenvSecretsConfig,
) -> DotenvSecretsProvider:
    return DotenvSecretsProvider(config)


PLUGIN = ProviderPlugin(
    api_version=SECRETS_PROVIDER_API_VERSION,
    plugin_version="0.1.0",
    display_name="dotenv file",
    config_model=DotenvSecretsConfig,
    create=create_provider,
)