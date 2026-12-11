"""Biomedical identifier shapes requiring explicit file-level review."""
from __future__ import annotations

import re


# Shape detection, not HGVS validation: retain uncertain endpoints, intronic
# offsets and protein residue labels so intervals cannot evade the source gate.
HGVS_POSITION = rb"(?:[A-Z][a-z]{0,2})?(?:[-*]?[0-9]+|\?)(?:[+-](?:[0-9]+|\?))?"
HGVS_RANGE = HGVS_POSITION + rb"_" + HGVS_POSITION
HGVS_ENDPOINT = rb"(?:" + HGVS_POSITION + rb"|\(" + HGVS_RANGE + rb"\))"
HGVS_INTERVAL = (
    rb"(?:[NXY][MRP]_[0-9]+(?:\.[0-9]+)?:)?[cgmnpr]\.\(?"
    rb"(?:" + HGVS_ENDPOINT + rb"_" + HGVS_ENDPOINT + rb"|\(" + HGVS_RANGE + rb"\))"
    rb"(?:delins|del|dup|ins|inv|con)[A-Za-z0-9_*?]*\)?"
)


SHAPES = re.compile(
    rb"(?<![A-Za-z0-9])(?:"
    rb"chr(?:[1-9]|1[0-9]|2[0-2]|X|Y|MT?):[0-9]+(?:[:_-][ACGTN]+){0,2}"
    rb"|(?:[1-9]|1[0-9]|2[0-2]|X|Y|MT?):[0-9]{3,}(?:[:_-][ACGTN]+){0,2}"
    rb"|(?:chr)?(?:[1-9]|1[0-9]|2[0-2]|X|Y|MT?)[-_][0-9]+(?:[-_][ACGTN]+){2}"
    rb"|(?:chr)?(?:[1-9]|1[0-9]|2[0-2]|X|Y|MT?)\s+g\.[0-9]+[ACGTN]+>[ACGTN]+"
    rb"|" + HGVS_INTERVAL +
    rb"|(?:[NXY][MRP]_[0-9]+(?:\.[0-9]+)?:)?[cgmnpr]\.[0-9*+-]+(?:[ACGTUNacgun]+>[ACGTUNacgun]+"
    rb"|(?:delins|del|dup|ins|inv|con)[A-Za-z0-9_*?]*|[A-Z][a-z]{2})"
    rb"|(?:[NXY]P_[0-9]+(?:\.[0-9]+)?:)?p\.\(?[A-Z][a-z]{0,2}[0-9]+"
    rb"(?:[A-Z][a-z]{0,2}|\*|=|del|dup|ins|fs|ext)[A-Za-z0-9*=?_-]*\)?"
    rb"|rs[0-9]+|HP:[0-9]{7}|(?:VCV|RCV|SCV)[0-9]+(?:\.[0-9]+)?"
    rb")(?![A-Za-z0-9])"
)


def contains_biomedical_shape(payload: bytes) -> bool:
    return SHAPES.search(payload) is not None


def parse_allowlist(payload: bytes) -> set[str]:
    """Read exact relative paths and review reasons separated by one tab."""
    paths = set()
    for line in payload.decode("utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        path, reason = line.split("\t", 1)
        if not reason.strip() or path.startswith("/") or any(
            part in ("", ".", "..") for part in path.split("/")
        ) or path in paths or any(char in path for char in "*?[]\\"):
            raise ValueError("invalid_shape_allowlist")
        paths.add(path)
    return paths
