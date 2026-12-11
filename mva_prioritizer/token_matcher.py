"""Shared protected-token matching for bytes and path components."""
from __future__ import annotations

import re
from typing import Iterable


def token_pattern(tokens: Iterable[bytes]) -> re.Pattern[bytes]:
    alternatives = []
    for token in sorted(set(tokens)):
        if not token:
            raise ValueError("invalid_forbidden_values")
        escaped = re.escape(token)
        if len(token) <= 3:
            alternatives.append(rb"(?<![A-Za-z0-9])" + escaped + rb"(?![A-Za-z0-9])")
        else:
            alternatives.append(rb"(?<![A-Za-z0-9])" + escaped)
            alternatives.append(escaped + rb"(?![A-Za-z0-9])")
    return re.compile(b"|".join(alternatives) if alternatives else rb"(?!)")
