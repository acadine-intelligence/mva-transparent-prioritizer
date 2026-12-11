"""Case-derived token gate for the public tree.

The source gate catches biomedical identifier shapes, secrets and machine paths.
It cannot know which gene symbols came out of the private prioritization run, because that list is
itself private. This gate closes that gap: a denylist of tokens is built
locally from the private artifacts (runtime/privacy/denied-tokens.txt, which
is gitignored and never leaves the host). Selected files and path components
are checked with the shared token matcher.
Tokens longer than three characters also match at either edge of a longer
identifier. Short tokens retain whole-word matching. The default scope is HEAD;
--staged reads the index and --working-tree enables local working-file checks.

The review of commit 1783250 found eleven case-derived gene symbols in a
tracked Jev request file, copied from an ignored aggregate report. Every scan
in place at the time passed. This gate would have failed closed.

Usage: python3 scripts/verify_no_case_tokens.py [--denylist PATH]
Exit 0 clear, 2 blocked or the denylist is missing. A missing denylist is a
failure on purpose: the gate must not silently pass on a host that never
built the list.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DEFAULT_DENYLIST = ROOT / "runtime" / "privacy" / "denied-tokens.txt"


def load_denylist(path: Path) -> list[str]:
    tokens = [t.strip() for t in path.read_text(encoding="utf-8").splitlines()]
    return sorted({t for t in tokens if t and not t.startswith("#")})


def history_blobs(root: Path) -> list[tuple[str, str]]:
    """Every (blob sha, path) reachable from any ref, deduplicated by sha."""
    listing = subprocess.run(
        ["git", "rev-list", "--all", "--objects"], cwd=root, check=True, capture_output=True,
    ).stdout.decode("utf-8", "replace").splitlines()
    candidates = [line.split(None, 1) for line in listing]
    candidates = [(sha, path) for sha, *rest in candidates for path in rest[:1]]
    types = subprocess.run(
        ["git", "cat-file", "--batch-check"], cwd=root, check=True,
        input="\n".join(sha for sha, _ in candidates).encode(), capture_output=True,
    ).stdout.decode().splitlines()
    is_blob = {line.split()[0] for line in types if len(line.split()) >= 2 and line.split()[1] == "blob"}
    seen: set[str] = set()
    out = []
    for sha, path in candidates:
        if sha in is_blob and sha not in seen:
            seen.add(sha)
            out.append((sha, path))
    return out


def blob_bytes(root: Path, sha: str) -> bytes:
    return subprocess.run(["git", "cat-file", "-p", sha], cwd=root, check=True, capture_output=True).stdout


class GateArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError("invalid_arguments")


def main() -> int:
    from mva_prioritizer.token_matcher import token_pattern
    from mva_prioritizer.git_scan import scan_files, LIMITS

    ap = GateArgumentParser()
    ap.add_argument("--denylist", type=Path, default=DEFAULT_DENYLIST)
    ap.add_argument("--root", type=Path, default=ROOT, help="tree to scan (default: this checkout)")
    scope = ap.add_mutually_exclusive_group()
    scope.add_argument("--staged", action="store_true")
    scope.add_argument("--rev")
    scope.add_argument("--working-tree", action="store_true")
    scope.add_argument("--history", action="store_true",
                    help="audit reachable history separately from the release snapshot")
    args = ap.parse_args()
    root = args.root.resolve()
    if not args.denylist.is_file():
        print('{"state":"failed_closed","error":"denylist_missing"}', file=sys.stderr)
        return 2
    tokens = load_denylist(args.denylist)
    if not tokens:
        print('{"state":"failed_closed","error":"denylist_empty"}', file=sys.stderr)
        return 2
    rx = token_pattern(t.encode() for t in tokens)
    hits = 0
    if args.history:
        blobs = history_blobs(root)
        for index, (sha, path) in enumerate(blobs, start=1):
            if rx.search(blob_bytes(root, sha)) or any(rx.search(part.encode()) for part in Path(path).parts):
                hits += 1
                print(f"blocked: blob #{index}", file=sys.stderr)
        if hits:
            print('{"state":"failed_closed","error":"case_token_in_history","blobs":%d,"scanned":%d}' % (hits, len(blobs)), file=sys.stderr)
            return 2
        print('{"state":"clear","scope":"history","blobs":%d,"denied_tokens":%d}' % (len(blobs), len(tokens)))
        return 0
    rev = args.rev if args.rev is not None else (None if args.staged or args.working_tree else "HEAD")
    byte_count = 0
    for index, file in enumerate(scan_files(root, staged=args.staged, rev=rev), start=1):
        rel = file.path
        payload = file.read(root)
        byte_count += len(payload)
        if byte_count > LIMITS["max_tree_bytes"]:
            raise ValueError("scan_limit")
        if rx.search(payload) or any(rx.search(part.encode()) for part in Path(rel).parts):
            hits += 1
            print(f"blocked: file #{index}", file=sys.stderr)
    if hits:
        print('{"state":"failed_closed","error":"case_token_present","files":%d}' % hits, file=sys.stderr)
        return 2
    print('{"state":"clear","denied_tokens":%d}' % len(tokens))
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        print('{"state":"failed_closed","error":"scan_unavailable"}', file=sys.stderr)
        code = 2
    raise SystemExit(code)
