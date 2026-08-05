from pathlib import Path

import structlog

from ddns_agent.commands.reporting import log_outcomes
from ddns_agent.config.loader import load_config
from ddns_agent.config.runtime import build_runtime
from ddns_agent.service import sync_once

logger = structlog.get_logger(__name__)


async def ddns_sync(config_path: Path, *, dry_run: bool = False) -> int:
    config = load_config(config_path)
    runtime = await build_runtime(config)
    if dry_run:
        logger.info("sync.dry_run")
    try:
        outcomes = await sync_once(runtime, dry_run=dry_run)
    finally:
        await runtime.aclose()
    return log_outcomes(outcomes, dry_run=dry_run)