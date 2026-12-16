"""Retry transient API failures without logging URLs containing credentials."""

import json
import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import requests

LOG = logging.getLogger(__name__)


class SourceError(RuntimeError):
    """An API request or response failed its source contract."""


def retry_after(value: str | None) -> float:
    if not value:
        return 0
    try:
        return max(0, float(value))
    except ValueError:
        try:
            return max(0, (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds())
        except (ValueError, TypeError):
            return 0


def get_json(
    session: requests.Session,
    url: str,
    params: dict,
    *,
    timeout: int,
    retries: int,
    archive: Callable[[bytes], None],
    sleep: Callable[[float], None] = time.sleep,
) -> dict:
    for attempt in range(retries + 1):
        delay = 0
        try:
            response = session.get(url, params=params, timeout=timeout)
        except (requests.Timeout, requests.ConnectionError) as exc:
            reason = type(exc).__name__
        except requests.RequestException:
            raise SourceError("HTTP request failed") from None
        else:
            status = response.status_code
            if 200 <= status < 300:
                body = response.content
                api_key = params.get("api_key")
                if api_key:
                    body = body.replace(api_key.encode(), b"[REDACTED]")
                archive(body)
                try:
                    payload = json.loads(body) if body != response.content else response.json()
                except ValueError:
                    raise SourceError("Source returned invalid JSON") from None
                if not isinstance(payload, dict) or "error" in payload:
                    raise SourceError("Source returned an error or a malformed document")
                return payload
            reason = f"HTTP {status}"
            if status not in {408, 429, 500, 502, 503, 504}:
                raise SourceError(reason)
            delay = retry_after(response.headers.get("Retry-After"))

        if attempt < retries:
            wait = max(2**attempt, delay)
            LOG.warning(
                "event=source_retry reason=%s attempt=%d wait_seconds=%g", reason, attempt + 1, wait
            )
            sleep(wait)
    raise SourceError(f"Source request exhausted retries ({reason})")
