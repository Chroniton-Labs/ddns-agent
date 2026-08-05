from ddns_agent.errors import DDNSAgentError


class ConfigError(DDNSAgentError):
    pass


class SecretResolutionError(ConfigError):
    """Raised when a ${backend:key} reference cannot be resolved."""
