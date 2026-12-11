"""Read scanner inputs from a working tree, index, or pinned commit tree."""
from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

from .contract import load_contract
from .paths import read_regular_input

LIMITS = load_contract().value["privacy_scan"]
LIST_LIMIT = load_contract().value["public_source_scan"]["max_git_listing_bytes"]


def git(root: Path, *args: str) -> bytes:
    try:
        result = subprocess.run(["git", *args], cwd=root, check=True,
                                capture_output=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        raise ValueError("source_scan_unavailable") from None
    if result.stderr:
        raise ValueError("source_scan_unavailable")
    return result.stdout


@dataclass(frozen=True)
class ScanFile:
    path: str
    oid: str | None

    def read(self, root: Path) -> bytes:
        if self.oid is None:
            return read_regular_input(root, self.path, max_bytes=LIMITS["max_file_bytes"])
        if int(git(root, "cat-file", "-s", self.oid)) > LIMITS["max_file_bytes"]:
            raise ValueError("scan_limit")
        return git(root, "cat-file", "blob", self.oid)


def scan_files(root: Path, *, staged: bool = False, rev: str | None = None) -> list[ScanFile]:
    if staged and rev is not None:
        raise ValueError("invalid_scan_scope")
    if rev is not None:
        commit = git(root, "rev-parse", "--verify", "--end-of-options", rev + "^{commit}").decode().strip()
        listing = git(root, "ls-tree", "-r", "-z", "--full-tree", commit)
    elif staged:
        listing = git(root, "ls-files", "-s", "-z")
    else:
        listing = git(root, "ls-files", "--cached", "--others", "--exclude-standard", "-z")
    if len(listing) > LIST_LIMIT:
        raise ValueError("scan_limit")
    files = []
    for entry in listing.split(b"\0"):
        if not entry:
            continue
        oid = None
        if staged or rev is not None:
            metadata, entry = entry.split(b"\t", 1)
            mode, second, third = metadata.split()
            if mode not in (b"100644", b"100755"):
                raise ValueError("unsafe_public_tree")
            if staged:
                if third != b"0":
                    raise ValueError("unmerged_index")
                oid = second.decode("ascii")
            else:
                if second != b"blob":
                    raise ValueError("unsafe_public_tree")
                oid = third.decode("ascii")
        try:
            path = entry.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError("unsafe_public_tree") from None
        if path.startswith("/") or any(part in ("", ".", "..") for part in path.split("/")):
            raise ValueError("unsafe_public_tree")
        files.append(ScanFile(path, oid))
    if len(files) > LIMITS["max_files"] or len({f.path for f in files}) != len(files):
        raise ValueError("scan_limit")
    return sorted(files, key=lambda f: f.path)
