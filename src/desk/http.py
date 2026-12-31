"""Shared HTTP helper with generous 60s timeout and exponential backoff retries."""

from __future__ import annotations

import logging
import ssl
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

from desk.config import HTTP_BACKOFF_SECONDS, HTTP_MAX_RETRIES, HTTP_TIMEOUT_SECONDS

logger = logging.getLogger(__name__)

# Use a standard HTTP client User-Agent; some public feeds (e.g. FRED) stall on unknown custom strings.
DEFAULT_USER_AGENT = "curl/8.7.1"


def _build_ssl_context() -> ssl.SSLContext | None:
    """Auto-detect system CA bundle on macOS python.org builds when default certs are unlinked."""
    ctx = ssl.create_default_context()
    if ctx.get_ca_certs():
        return ctx
    for candidate in ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt"):
        if Path(candidate).exists():
            return ssl.create_default_context(cafile=candidate)
    return ctx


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

    ssl_ctx = None if opener is not None else _build_ssl_context()
    open_fn = opener or urllib.request.urlopen
    last_error: Exception | None = None

    for attempt in range(1, max_retries + 1):
        req = urllib.request.Request(url, headers=req_headers)
        logger.info("Fetching %s (attempt %d/%d)...", url.split("?", 1)[0], attempt, max_retries)
        try:
            kwargs: dict[str, object] = {"timeout": timeout}
            if ssl_ctx is not None:
                kwargs["context"] = ssl_ctx
            with open_fn(req, **kwargs) as resp:  # type: ignore[attr-defined]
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
