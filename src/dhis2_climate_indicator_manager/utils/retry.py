"""Retry helper used by API-facing services."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


def retry_call(
    func: Callable[[], T],
    max_retries: int,
    backoff_seconds: float,
    logger: logging.Logger,
    retryable_exceptions: tuple[type[BaseException], ...],
) -> T:
    attempt = 0
    while True:
        try:
            return func()
        except retryable_exceptions as exc:
            if attempt >= max_retries:
                raise
            sleep_for = backoff_seconds * (2**attempt)
            logger.warning(
                "Operation failed on attempt %s/%s: %s. Retrying in %.2fs.",
                attempt + 1,
                max_retries + 1,
                exc,
                sleep_for,
            )
            time.sleep(sleep_for)
            attempt += 1
