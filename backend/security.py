"""Security utilities: constant-time auth, session/CSRF signing, rate limiting, path safety."""

from __future__ import annotations

import hashlib
import hmac
import html
import json
import secrets
import threading
import time
from pathlib import Path
from typing import Iterable


DEFAULT_PLACEHOLDER_TOKENS = frozenset({
    "",
    "REPLACE_WITH_LOCAL_TOKEN",
    "REPLACE_WITH_REVIEW_TOKEN",
    "CHANGE_ME_TOKEN",
    "CHANGE_ME_LOCAL",
    "secret-tok",
})


def constant_time_equals(a: str | None, b: str | None) -> bool:
    """Compare two strings in constant time, returning False if either is None/empty."""
    if not a or not b:
        return False
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def is_placeholder_secret(value: str | None) -> bool:
    """Return True if secret is empty, a known placeholder, or too short for hardware mode."""
    if not value:
        return True
    stripped = value.strip()
    if stripped in DEFAULT_PLACEHOLDER_TOKENS:
        return True
    if stripped.startswith("REPLACE_") or stripped.startswith("CHANGE_ME"):
        return True
    return len(stripped) < 12


def mask_secret(value: str | None) -> str:
    """Mask a secret for safe logging."""
    if not value:
        return "<unset>"
    if len(value) <= 6:
        return "***"
    return f"{value[:2]}***{value[-2:]}"


def redact_secrets(text: str, secrets_to_hide: Iterable[str]) -> str:
    """Replace any occurrence of known secrets in log text."""
    result = text
    for sec in secrets_to_hide:
        if sec and len(sec) >= 4:
            result = result.replace(sec, "***REDACTED***")
    return result


def safe_resolve_under(root: Path, filename: str) -> Path | None:
    """Resolve filename strictly under root, blocking path traversal and subdirectories."""
    if not filename or "/" in filename or "\\" in filename or ".." in filename:
        return None
    root_resolved = root.resolve()
    candidate = (root_resolved / filename).resolve()
    if candidate.parent != root_resolved:
        return None
    return candidate


def escape_html(value: object) -> str:
    """Escape text for safe HTML rendering."""
    return html.escape(str(value), quote=True)


def sign_session_payload(payload: dict[str, object], secret: str) -> str:
    """Create an HMAC-SHA256 signed session token (base64url-like hex)."""
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    sig = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
    return f"{raw.hex()}.{sig}"


def verify_session_payload(token: str | None, secret: str, now: float | None = None) -> dict[str, object] | None:
    """Verify signed session token and check expiry."""
    if not token or "." not in token or not secret:
        return None
    try:
        raw_hex, sig = token.rsplit(".", 1)
        raw = bytes.fromhex(raw_hex)
    except ValueError:
        return None
    expected = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    exp = data.get("exp")
    ts = now if now is not None else time.time()
    if isinstance(exp, (int, float)) and ts > exp:
        return None
    return data


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(24)


class RateLimiter:
    """Thread-safe sliding-window rate limiter keyed by client IP and action."""

    def __init__(self, max_requests: int = 30, window_s: float = 60.0) -> None:
        self.max_requests = max(1, max_requests)
        self.window_s = max(1.0, window_s)
        self._lock = threading.Lock()
        self._hits: dict[str, list[float]] = {}

    def allow(self, key: str, now: float | None = None) -> bool:
        ts = now if now is not None else time.monotonic()
        cutoff = ts - self.window_s
        with self._lock:
            bucket = self._hits.get(key, [])
            bucket = [t for t in bucket if t > cutoff]
            if len(bucket) >= self.max_requests:
                self._hits[key] = bucket
                return False
            bucket.append(ts)
            self._hits[key] = bucket
            return True
