from ddns_agent.plugins.ip.base import IP_PROVIDER_API_VERSION, IPProvider
from ddns_agent.plugins.ip.validation import validate_ip_provider
from ddns_agent.plugins.registry import ProviderRegistry
from ddns_agent.plugins.registry_types import BuiltinPlugin


def create_ip_provider_registry() -> ProviderRegistry[IPProvider]:
    return ProviderRegistry(
        entry_point_group="ddns_agent.ip_providers",
        api_version=IP_PROVIDER_API_VERSION,
        kind="IP provider",
        validate_provider=validate_ip_provider,
        builtins={
            "ipify": BuiltinPlugin("ddns_agent.plugins.ip.ipify", "PLUGIN"),
            "echoip": BuiltinPlugin("ddns_agent.plugins.ip.echoip", "PLUGIN"),
            "ipinfo": BuiltinPlugin("ddns_agent.plugins.ip.ipinfo", "PLUGIN"),
        },
    )
