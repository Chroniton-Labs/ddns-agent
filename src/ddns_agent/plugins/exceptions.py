from ddns_agent.errors import DDNSAgentError


# Plugin Errors
class PluginError(DDNSAgentError):
    pass


class PluginNotFoundError(PluginError):
    pass


class DuplicatePluginError(PluginError):
    pass


class InvalidPluginError(PluginError):
    pass


class IncompatiblePluginError(PluginError):
    pass


class PluginConfigurationError(PluginError):
    pass


class PluginCreationError(PluginError):
    pass

# Provider Errors
class ProviderError(DDNSAgentError):
    """Base exception for provider failures."""


class ProviderTemporaryError(ProviderError):
    """The operation may succeed if retried later."""


class ProviderResponseError(ProviderError):
    """The provider returned an invalid or unexpected response."""


class ProviderConfigurationError(ProviderError):
    """The provider configuration is invalid."""


class SecretNotFoundError(ProviderError):
    """A requested secret does not exist in the backend."""