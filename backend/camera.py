"""Authenticated ESP32-CAM snapshot client with validation, atomic writes, and health checks."""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class CaptureResult:
    """Metadata for a validated JPEG capture."""

    image_ref: str
    sha256: str
    captured_at: float
    size_bytes: int


def is_valid_jpeg(data: bytes) -> bool:
    """Check JPEG SOI (FF D8) and EOI (FF D9) markers and minimum size."""
    return len(data) >= 4 and data[:2] == b"\xff\xd8" and data[-2:] == b"\xff\xd9"


class CameraClient:
    """Fetches authenticated JPEG snapshots from ESP32-CAM with bounded retries."""

    def __init__(
        self,
        base_url: str,
        auth_token: str,
        captures_dir: str | Path = "captures",
        timeout_s: float = 5.0,
        max_retries: int = 2,
        max_bytes: int = 2 * 1024 * 1024,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.auth_token = auth_token
        self.captures_dir = Path(captures_dir)
        self.timeout_s = timeout_s
        self.max_retries = max(0, max_retries)
        self.max_bytes = max(1024, max_bytes)
        self.last_ok: bool | None = None
        self.last_error: str | None = None
        self.consecutive_failures: int = 0
        self.last_checked_at: float | None = None

    def check_health(self, now: float | None = None) -> bool:
        """Query ESP32-CAM /health endpoint with authentication."""
        ts = now if now is not None else time.time()
        self.last_checked_at = ts
        req = urllib.request.Request(
            f"{self.base_url}/health",
            headers={"X-Auth-Token": self.auth_token},
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                if resp.status != 200:
                    self.last_ok = False
                    self.last_error = f"http_{resp.status}"
                    self.consecutive_failures += 1
                    return False
                body = json.loads(resp.read(4096).decode("utf-8", errors="replace"))
                ok = isinstance(body, dict) and body.get("camera") == "ok"
                self.last_ok = ok
                self.last_error = None if ok else "camera_unavailable"
                self.consecutive_failures = 0 if ok else self.consecutive_failures + 1
                return ok
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            self.last_ok = False
            self.last_error = str(exc)
            self.consecutive_failures += 1
            return False

    def capture_with_metadata(self, event_id: str, now: float | None = None) -> CaptureResult | None:
        """Request snapshot for event_id; validate JPEG, write atomically, and return metadata."""
        if not event_id or "/" in event_id or "\\" in event_id or ".." in event_id:
            self.last_error = "invalid_event_id"
            return None

        last_err = "unknown"
        for attempt in range(self.max_retries + 1):
            req = urllib.request.Request(
                f"{self.base_url}/capture",
                headers={"X-Auth-Token": self.auth_token},
                method="GET",
            )
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                    if resp.status != 200:
                        last_err = f"http_{resp.status}"
                        continue
                    ctype = (resp.headers.get("Content-Type") or "").lower()
                    if ctype and "jpeg" not in ctype and "jpg" not in ctype and "octet-stream" not in ctype:
                        last_err = f"unexpected_content_type:{ctype}"
                        continue
                    data = resp.read(self.max_bytes + 1)
                    if len(data) > self.max_bytes:
                        last_err = "payload_too_large"
                        break
                    if not is_valid_jpeg(data):
                        last_err = "invalid_jpeg"
                        continue

                    ts = now if now is not None else time.time()
                    self.captures_dir.mkdir(parents=True, exist_ok=True)
                    tmp_path = self.captures_dir / f".{event_id}.tmp"
                    out_path = self.captures_dir / f"{event_id}.jpg"
                    tmp_path.write_bytes(data)
                    os.replace(tmp_path, out_path)

                    digest = hashlib.sha256(data).hexdigest()
                    self.last_ok = True
                    self.last_error = None
                    self.consecutive_failures = 0
                    return CaptureResult(
                        image_ref=str(out_path),
                        sha256=digest,
                        captured_at=ts,
                        size_bytes=len(data),
                    )
            except urllib.error.HTTPError as exc:
                last_err = f"http_{exc.code}"
                if exc.code in (401, 403):
                    # Do not retry auth failures
                    break
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_err = str(exc)

            if attempt < self.max_retries:
                time.sleep(min(0.2 * (attempt + 1), 1.0))

        self.last_ok = False
        self.last_error = last_err
        self.consecutive_failures += 1
        return None

    def capture(self, event_id: str) -> str | None:
        """Request snapshot for event_id; return relative path or None on failure."""
        res = self.capture_with_metadata(event_id)
        return res.image_ref if res is not None else None

    def prune_captures(self, retention_days: int, now: float | None = None) -> int:
        """Delete capture JPEGs older than retention_days."""
        if retention_days <= 0 or not self.captures_dir.is_dir():
            return 0
        cutoff = (now if now is not None else time.time()) - (retention_days * 86400.0)
        removed = 0
        for p in self.captures_dir.glob("*.jpg"):
            try:
                if p.stat().st_mtime < cutoff:
                    p.unlink()
                    removed += 1
            except OSError:
                continue
        return removed
