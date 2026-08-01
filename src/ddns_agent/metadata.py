from importlib.metadata import version, PackageNotFoundError

DISTRIBUTION_NAME = "ddns-agent"
APPLICATION_NAME = "DDNS Agent"


def _get_version() -> str:
    try:
        return version(DISTRIBUTION_NAME)
    except PackageNotFoundError:
        # Useful when running directly from an uninstalled source tree.
        return "0.0.0+unknown"


__version__ = _get_version()
USER_AGENT = f"ddns-agent/{__version__}"
