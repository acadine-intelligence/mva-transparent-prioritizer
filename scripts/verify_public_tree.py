from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


class GateArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError("invalid_arguments")


def main() -> int:
    parser = GateArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--staged", action="store_true")
    scope.add_argument("--rev")
    scope.add_argument("--working-tree", action="store_true")
    args = parser.parse_args()
    rev = args.rev if args.rev is not None else (None if args.staged or args.working_tree else "HEAD")
    try:
        from mva_prioritizer.source_scan import scan_public_source_tree
        result = scan_public_source_tree(args.root, staged=args.staged, rev=rev)
    except Exception:
        print('{"error":"privacy_blocked","state":"failed_closed"}', file=sys.stderr)
        return 2
    print(
        json.dumps(
            {
                "byte_count": result.byte_count,
                "external_actions": result.external_actions,
                "file_count": result.file_count,
                "state": result.state,
            },
            separators=(",", ":"),
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        print('{"error":"privacy_blocked","state":"failed_closed"}', file=sys.stderr)
        code = 2
    raise SystemExit(code)
