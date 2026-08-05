from ddns_agent.plugins.exceptions import PluginError


class InvalidProviderError(PluginError, TypeError):
    pass
