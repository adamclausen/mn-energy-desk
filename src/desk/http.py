"""Shared HTTP helper with generous 60s timeout and exponential backoff retries."""

from __future__ import annotations

import logging
import time
import urllib.error
import urllib.request
from typing import Callable

from desk.config import HTTP_BACKOFF_SECONDS, HTTP_MAX_RETRIES, HTTP_TIMEOUT_SECONDS

logger = logging.getLogger(__name__)

DEFAULT_USER_AGENT = "mn-energy-desk/0.1 (paper-procurement-research; +https://github.com)"


def fetch_text(
    url: str,
    *,
    timeout: int = HTTP_TIMEOUT_SECONDS,
    max_retries: int = HTTP_MAX_RETRIES,
    backoff_seconds: float = HTTP_BACKOFF_SECONDS,
    headers: dict[str, str] | None = None,
    opener: Callable[..., object] | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> str:
    """Fetch a URL as UTF-8 text with retries and exponential backoff.

    Uses a 60s default timeout so transient API slowness on GitHub Actions
    does not break daily runs.
    """
    req_headers = {"User-Agent": DEFAULT_USER_AGENT}
    if headers:
        req_headers.update(headers)

    open_fn = opener or urllib.request.urlopen
    last_error: Exception | None = None

    for attempt in range(1, max_retries + 1):
        req = urllib.request.Request(url, headers=req_headers)
        try:
            with open_fn(req, timeout=timeout) as resp:  # type: ignore[attr-defined]
                raw = resp.read()
                if isinstance(raw, bytes):
                    return raw.decode("utf-8", errors="replace")
                return str(raw)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
            if attempt >= max_retries:
                break
            wait = backoff_seconds * (2 ** (attempt - 1))
            logger.warning(
                "HTTP fetch attempt %d/%d failed for %s (%s); retrying in %.1fs",
                attempt,
                max_retries,
                url,
                exc,
                wait,
            )
            sleep_fn(wait)

    raise RuntimeError(f"Failed to fetch {url} after {max_retries} attempts: {last_error}")
