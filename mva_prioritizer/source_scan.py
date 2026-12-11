from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .biomedical_shapes import contains_biomedical_shape, parse_allowlist
from .token_matcher import token_pattern
from .git_scan import scan_files, git
from .contract import load_contract
from .paths import PathSecurityError, validate_directory_root


CONTRACT = load_contract().value
SOURCE_SCAN_CONTRACT = CONTRACT["public_source_scan"]
PRIVACY_CONTRACT = CONTRACT["privacy_scan"]


@dataclass(frozen=True)
class PublicSourceScanResult:
    state: str
    file_count: int
    byte_count: int
    external_actions: int


def scan_public_source_tree(
    public_root: Path, *, forbidden_values: tuple[bytes, ...] = (),
    staged: bool = False, rev: str | None = None,
) -> PublicSourceScanResult:
    try:
        root = validate_directory_root(public_root)
    except (OSError, PathSecurityError):
        raise ValueError("unsafe_public_tree") from None

    files = scan_files(root, staged=staged, rev=rev)
    allowlist_path = "config/public-shape-allowlist.tsv"
    allowlist_file = next((f for f in files if f.path == allowlist_path), None)
    if allowlist_file is not None and not staged and rev is None:
        tracked = git(root, "ls-files", "--cached", "-z").split(b"\0")
        if allowlist_path.encode() not in tracked:
            raise ValueError("untracked_shape_allowlist")
    allowed_shapes = parse_allowlist(allowlist_file.read(root)) if allowlist_file else set()

    protected = token_pattern(forbidden_values)
    byte_count = 0
    for file in files:
        relative_path = file.path
        _validate_public_name(relative_path)
        for component in Path(relative_path).parts:
            name_bytes = component.encode("utf-8")
            if (_contains_blocked_content(name_bytes)
                    or contains_biomedical_shape(name_bytes) or protected.search(name_bytes)):
                raise ValueError("privacy_blocked")
        try:
            payload = file.read(root)
        except PathSecurityError:
            raise ValueError("unsafe_public_tree") from None
        byte_count += len(payload)
        if byte_count > PRIVACY_CONTRACT["max_tree_bytes"]:
            raise ValueError("scan_limit")
        if relative_path not in allowed_shapes and contains_biomedical_shape(payload):
            raise ValueError("privacy_blocked")
        if _contains_blocked_content(payload) or protected.search(payload):
            raise ValueError("privacy_blocked")

    return PublicSourceScanResult(
        state="clear",
        file_count=len(files),
        byte_count=byte_count,
        external_actions=0,
    )


def _validate_public_name(relative_path: str) -> None:
    path = Path(relative_path)
    name = path.name.lower()
    allowed_names = set(SOURCE_SCAN_CONTRACT["allowed_names"])
    if name not in allowed_names and (
        name in SOURCE_SCAN_CONTRACT["denied_names"]
        or any(name.startswith(prefix) for prefix in SOURCE_SCAN_CONTRACT["denied_name_prefixes"])
    ):
        raise ValueError("privacy_blocked")
    if any(name.endswith(suffix) for suffix in SOURCE_SCAN_CONTRACT["denied_suffixes"]):
        raise ValueError("privacy_blocked")
    if any(part.lower() in SOURCE_SCAN_CONTRACT["denied_path_segments"] for part in path.parts):
        raise ValueError("privacy_blocked")


def _contains_blocked_content(payload: bytes) -> bool:
    rules = set(SOURCE_SCAN_CONTRACT["content_rules"])
    checks = {
        "aws_access_key": re.compile(b"AKIA" + rb"[0-9A-Z]{16}").search,
        "bearer_token": re.compile(b"Bearer" + rb"[ \t]+[A-Za-z0-9._~+/=-]{20,}").search,
        "openai_style_key": re.compile(
            rb"(?<![A-Za-z0-9])" + b"sk-" + rb"[A-Za-z0-9_-]{20,}"
        ).search,
        "private_key": re.compile(
            b"-----BEGIN " + rb"(?:RSA |EC |OPENSSH )?" + b"PRIVATE KEY-----"
        ).search,
        "source_machine_path": lambda value: any(
            signature in value
            for signature in (
                b"/" + b"Users" + b"/",
                b"/" + b"Volumes" + b"/",
                b"C:" + b"\\" + b"Users" + b"\\",
            )
        ),
    }
    return any(checks[rule](payload) for rule in rules)
