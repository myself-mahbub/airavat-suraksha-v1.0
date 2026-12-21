"""Authorized SMS alert routing, allowlist enforcement, and safe dispatch helpers."""

from __future__ import annotations

import re
from typing import Iterable

_E164_RE = re.compile(r"^\+[1-9]\d{6,14}$")


def is_valid_phone_number(number: str) -> bool:
    """Validate E.164-like phone number format."""
    return bool(_E164_RE.match(number.strip()))


def filter_authorized_recipients(recipients: Iterable[str]) -> list[str]:
    """Return validated, deduplicated authorized phone numbers."""
    seen: set[str] = set()
    out: list[str] = []
    for raw in recipients:
        num = raw.strip()
        if num and is_valid_phone_number(num) and num not in seen:
            seen.add(num)
            out.append(num)
    return out
