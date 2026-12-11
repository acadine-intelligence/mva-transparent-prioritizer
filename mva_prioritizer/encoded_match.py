"""Find protected values in public bytes, including simple reversible encodings.

Closes leak-suite gaps F02 and F03. A raw substring check misses a protected
value that was base64-encoded, hex-encoded, URL-encoded, reversed, split across
lines, or split across JSON string fields. This matcher checks each of those
views. It fails closed: a match in any view blocks.

It is a bounded defence, not a proof. Encryption, compression, arbitrary
ciphers and multi-step encodings still pass. Short values raise false positives,
so callers keep their own minimum lengths.
"""
from __future__ import annotations

import base64
import json
import re
from typing import Iterable
from urllib.parse import unquote_to_bytes

_WHITESPACE = re.compile(rb"\s+")
_MIN_BASE64_CORE = 4


def _base64_cores(value: bytes) -> set[bytes]:
    """Base64 substrings that encode `value` at each of the three byte offsets."""
    cores: set[bytes] = set()
    for offset in range(3):
        start = (offset * 8 + 5) // 6
        end = ((offset + len(value)) * 8) // 6
        for encode in (base64.b64encode, base64.urlsafe_b64encode):
            core = encode(b"\0" * offset + value)[start:end]
            if len(core) >= _MIN_BASE64_CORE:
                cores.add(core)
    return cores


def _json_string_join(payload: bytes) -> bytes | None:
    try:
        document = json.loads(payload)
    except (UnicodeDecodeError, ValueError, RecursionError):
        return None
    parts: list[str] = []

    def walk(node: object) -> None:
        if isinstance(node, str):
            parts.append(node)
        elif isinstance(node, dict):
            for key, child in node.items():
                walk(child)
        elif isinstance(node, list):
            for child in node:
                walk(child)

    walk(document)
    return "".join(parts).encode("utf-8", "surrogatepass")


def _views(payload: bytes) -> list[bytes]:
    views = [payload, _WHITESPACE.sub(b"", payload)]
    try:
        views.append(unquote_to_bytes(payload))
    except ValueError:
        pass
    joined = _json_string_join(payload)
    if joined is not None:
        views.append(joined)
    return views


def contains_protected(payload: bytes, forbidden: Iterable[bytes]) -> bool:
    values = tuple(forbidden)
    views = _views(payload)
    lowered = [view.lower() for view in views]
    for value in values:
        compact = _WHITESPACE.sub(b"", value)
        needles = {value, value[::-1], compact} - {b""}
        hex_needle = value.hex().encode()
        cores = _base64_cores(value)
        for view, low in zip(views, lowered):
            if any(needle in view for needle in needles):
                return True
            if hex_needle in low:
                return True
            if any(core in view for core in cores):
                return True
    return False
