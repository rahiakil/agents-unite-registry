"""Canonical JSON and SHA-256 for the hash chain.

The reference verifier is this package on Python 3.11 or newer. Canonical
bytes are UTF-8 JSON with sorted keys, compact separators, and non-ASCII
left as UTF-8. A trailing newline is part of the JSONL line and is not part
of the hashed bytes.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

GENESIS = "0" * 64


def canonical_bytes(obj: Any) -> bytes:
    return json.dumps(
        obj,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_hex(value: object, length: int | None = None) -> bool:
    if not isinstance(value, str) or not value:
        return False
    if length is not None and len(value) != length:
        return False
    if any(ch not in "0123456789abcdef" for ch in value):
        return False
    return True
