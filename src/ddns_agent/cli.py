import asyncio
from collections.abc import Sequence


async def async_main(argv: Sequence[str] | None = None) -> int:
    # Parse arguments and execute the selected command.
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    try:
        return asyncio.run(async_main(argv))
    except KeyboardInterrupt:
        return 130