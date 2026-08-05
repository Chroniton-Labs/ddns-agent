import argparse
import asyncio
from collections.abc import Sequence

import structlog

from ddns_agent.commands.run import ddns_run
from ddns_agent.commands.sync import ddns_sync
from ddns_agent.config.discovery import resolve_config_path
from ddns_agent.errors import DDNSAgentError
from ddns_agent.logging_config import configure_logging
from ddns_agent.metadata import __version__

logger = structlog.get_logger(__name__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog='ddns-agent')
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    with_config = argparse.ArgumentParser(add_help=False)
    with_config.add_argument("-c", "--config", action="store", required=False)
    with_config.add_argument(
        "-v",
        "--verbose",
        action="count",
        default=0,
        help="Increase log verbosity (-v info, -vv debug)",
    )
    with_config.add_argument(
        "--dry-run",
        action="store_true",
        help="Resolve IPs and report what would change, without updating DNS",
    )

    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("sync", parents=[with_config], help="Synchronize DNS records once")
    sub.add_parser(
        "run",
        parents=[with_config],
        help="Run continuously, syncing on the configured interval",
    )

    return parser


async def async_main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    configure_logging(getattr(args, "verbose", 0))
    try:
        match args.command:
            case "sync":
                return await ddns_sync(
                    resolve_config_path(args.config), dry_run=args.dry_run
                )
            case "run":
                return await ddns_run(
                    resolve_config_path(args.config), dry_run=args.dry_run
                )
            case _:
                return 1
    except (DDNSAgentError, FileNotFoundError) as exc:
        logger.error("command.failed", error=str(exc))
        return 2


def main(argv: Sequence[str] | None = None) -> int:
    try:
        return asyncio.run(async_main(argv))
    except KeyboardInterrupt:
        return 130