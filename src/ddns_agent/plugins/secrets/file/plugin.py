from ddns_agent.plugins.base import ProviderPlugin
from ddns_agent.plugins.secrets.base import SECRETS_PROVIDER_API_VERSION
from ddns_agent.plugins.secrets.file.config import FileSecretsConfig
from ddns_agent.plugins.secrets.file.provider import FileSecretsProvider


def create_provider(
    config: FileSecretsConfig,
) -> FileSecretsProvider:
    return FileSecretsProvider(config)


PLUGIN = ProviderPlugin(
    api_version=SECRETS_PROVIDER_API_VERSION,
    plugin_version="0.1.0",
    display_name="Secret files",
    config_model=FileSecretsConfig,
    create=create_provider,
)