import asyncio
import signal
from pathlib import Path

import structlog

from ddns_agent.commands.reporting import log_outcomes
from ddns_agent.config.loader import load_config
from ddns_agent.config.models import Config
from ddns_agent.config.runtime import build_runtime
from ddns_agent.errors import DDNSAgentError
from ddns_agent.service import Runtime, sync_once

logger = structlog.get_logger(__name__)


async def ddns_run(config_path: Path, *, dry_run: bool = False) -> int:
    """Run continuously: reconcile every interval until signalled to stop.

    The runtime is built once and reused across cycles. SIGINT/SIGTERM stop the
    agent gracefully; SIGHUP reloads the config (rebuilding providers, so rotated
    secrets and config edits are picked up) while keeping the last-known-good
    runtime if the new config fails to load or build. A failing cycle is logged
    and never terminates the loop.
    """
    config = load_config(config_path)  # fail fast at startup
    runtime = await build_runtime(config)

    loop = asyncio.get_running_loop()
    stop = asyncio.Event()
    reload_requested = asyncio.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)
    if hasattr(signal, "SIGHUP"):
        loop.add_signal_handler(signal.SIGHUP, reload_requested.set)

    logger.info(
        "agent.started",
        interval_seconds=runtime.interval.total_seconds(),
        records=len(runtime.records),
        dry_run=dry_run,
    )
    try:
        while not stop.is_set():
            try:
                outcomes = await sync_once(runtime, dry_run=dry_run)
                log_outcomes(outcomes, dry_run=dry_run)
            except Exception:
                logger.error("sync.cycle_failed", exc_info=True)

            await _sleep(runtime.interval.total_seconds(), stop, reload_requested)

            if stop.is_set():
                break
            if reload_requested.is_set():
                reload_requested.clear()
                config, runtime = await _reload(config_path, config, runtime)
    finally:
        await runtime.aclose()

    logger.info("agent.stopped")
    return 0


async def _reload(
    config_path: Path, config: Config, runtime: Runtime
) -> tuple[Config, Runtime]:
    """Reload config and rebuild the runtime, or keep the current one on failure."""
    logger.info("config.reload_requested")
    try:
        new_config = load_config(config_path)
        new_runtime = await build_runtime(new_config)
    except DDNSAgentError as exc:
        logger.error("config.reload_failed", error=str(exc))
        return config, runtime

    await runtime.aclose()  # release the superseded providers
    logger.info(
        "config.reloaded",
        interval_seconds=new_runtime.interval.total_seconds(),
        records=len(new_runtime.records),
    )
    return new_config, new_runtime


async def _sleep(seconds: float, *events: asyncio.Event) -> None:
    """Sleep up to ``seconds``, waking early if any of ``events`` is set."""
    waiters = [asyncio.ensure_future(event.wait()) for event in events]
    try:
        await asyncio.wait(
            waiters, timeout=seconds, return_when=asyncio.FIRST_COMPLETED
        )
    finally:
        for waiter in waiters:
            waiter.cancel()