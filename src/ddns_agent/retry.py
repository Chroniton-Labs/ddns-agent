import asyncio
import random
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TypeVar

from ddns_agent.plugins.exceptions import ProviderTemporaryError

_T = TypeVar("_T")

OnRetry = Callable[[int, ProviderTemporaryError, float], None]


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    """How to retry a provider call that fails transiently.

    ``attempts`` is the total number of tries (1 disables retry). The base delay
    grows exponentially (``backoff * 2**(n-1)``), capped at ``max_backoff``; then
    ``jitter`` randomizes that fraction of it to decorrelate concurrent retries
    (0 = fixed, 0.5 = equal jitter, 1 = full jitter). Only
    ``ProviderTemporaryError`` is retried.
    """

    attempts: int = 3
    backoff: float = 0.5
    max_backoff: float = 10.0
    jitter: float = 0.5

    def delay_before(
        self, attempt: int, *, rng: Callable[[], float] = random.random
    ) -> float:
        base = min(self.max_backoff, self.backoff * 2 ** (attempt - 1))
        return base * (1 - self.jitter) + base * self.jitter * rng()


async def with_retry(
    policy: RetryPolicy,
    op: Callable[[], Awaitable[_T]],
    *,
    on_retry: OnRetry | None = None,
) -> _T:
    """Await ``op``, retrying ``ProviderTemporaryError`` per ``policy``.

    A non-temporary error propagates immediately; the last temporary error is
    re-raised once attempts are exhausted.
    """
    for attempt in range(1, policy.attempts + 1):
        try:
            return await op()
        except ProviderTemporaryError as exc:
            if attempt == policy.attempts:
                raise
            delay = policy.delay_before(attempt)
            if on_retry is not None:
                on_retry(attempt, exc, delay)
            await asyncio.sleep(delay)
    raise AssertionError("unreachable")  # attempts >= 1, so the loop returns or raises