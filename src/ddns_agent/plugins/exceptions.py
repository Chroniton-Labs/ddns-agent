# Plugin Errors
class PluginError(RuntimeError):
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
class ProviderError(RuntimeError):
    """Base exception for provider failures."""


class ProviderTemporaryError(ProviderError):
    """The operation may succeed if retried later."""


class ProviderResponseError(ProviderError):
    """The provider returned an invalid or unexpected response."""


class ProviderConfigurationError(ProviderError):
    """The provider configuration is invalid."""