from ddns_agent.plugins.registry import ProviderRegistry
from ddns_agent.plugins.registry_types import BuiltinPlugin
from ddns_agent.plugins.secrets.base import (
    SECRETS_PROVIDER_API_VERSION,
    SecretsProvider,
)
from ddns_agent.plugins.secrets.validation import validate_secrets_provider


def create_secrets_provider_registry() -> ProviderRegistry[SecretsProvider]:
    return ProviderRegistry(
        entry_point_group="ddns_agent.secrets_providers",
        api_version=SECRETS_PROVIDER_API_VERSION,
        kind="secrets provider",
        validate_provider=validate_secrets_provider,
        builtins={
            # Backend name is "env"; the package is "environ" to avoid the
            # standard Python .gitignore "env/" (virtualenv) rule ignoring it.
            "env": BuiltinPlugin("ddns_agent.plugins.secrets.environ", "PLUGIN"),
            "dotenv": BuiltinPlugin("ddns_agent.plugins.secrets.dotenv", "PLUGIN"),
            "file": BuiltinPlugin("ddns_agent.plugins.secrets.file", "PLUGIN"),
        },
    )