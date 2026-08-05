import logging
import sys

import structlog


def configure_logging(verbosity: int) -> None:
    """Configure structlog for the CLI.

    verbosity: 0 -> INFO (default), 1+ -> DEBUG. INFO surfaces the useful
    operational events (which provider produced each IP, records updated or
    skipped); DEBUG adds the quiet ones (providers that returned nothing,
    unchanged records). Rendered to stderr so command output stays separable.
    """
    level = logging.INFO if verbosity == 0 else logging.DEBUG

    structlog.configure(
        wrapper_class=structlog.make_filtering_bound_logger(level),
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="%H:%M:%S"),
            structlog.dev.ConsoleRenderer(),
        ],
        logger_factory=structlog.PrintLoggerFactory(file=sys.stderr),
        cache_logger_on_first_use=True,
    )