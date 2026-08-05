import structlog

from ddns_agent.service import SyncOutcome

logger = structlog.get_logger(__name__)


def log_outcomes(outcomes: list[SyncOutcome], *, dry_run: bool = False) -> int:
    """Log each reconciliation outcome; return 1 if any record errored.

    Shared by the one-shot ``sync`` command and the ``run`` daemon loop so both
    report identically.
    """
    if not outcomes:
        logger.info("sync.no_records")
        return 0

    failures = 0
    for outcome in outcomes:
        fields = {
            "zone": outcome.zone,
            "name": outcome.name,
            "type": outcome.record_type.value,
            **outcome.context,
        }
        if outcome.error is not None:
            failures += 1
            logger.error("record.error", **fields, error=str(outcome.error))
        elif outcome.changed:
            event = "record.would_update" if dry_run else "record.updated"
            logger.info(
                event, **fields, previous=outcome.previous, current=outcome.current
            )
        elif outcome.current is None:
            logger.info("record.skipped", **fields, reason="no address discovered")
        else:
            logger.debug(
                "record.unchanged",
                **fields,
                current=outcome.current,
                source="cache" if outcome.from_cache else "live",
            )

    return 1 if failures else 0
