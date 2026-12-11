#!/usr/bin/env bash
# Usage: prepare_public_snapshot.sh COMMIT NEW_DIRECTORY DENYLIST
exec python3 - "$@" <<'PY'
"""Export one reviewed commit and verify a fresh, history-free repository."""
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile


def prepare():
    if len(sys.argv) != 4:
        raise ValueError("invalid_arguments")
    revision, output, denylist = sys.argv[1:]
    destination = Path(output).absolute()
    denied = Path(denylist).resolve(strict=True)
    if not denied.is_file() or destination.exists() or destination.is_symlink():
        raise ValueError("invalid_inputs")
    if denied.is_relative_to(destination):
        raise ValueError("unsafe_denylist")
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="Acadine Intelligence", GIT_COMMITTER_NAME="Acadine Intelligence",
               GIT_AUTHOR_EMAIL="snapshot@acadine.invalid", GIT_COMMITTER_EMAIL="snapshot@acadine.invalid")

    def run(*argv, cwd=None):
        return subprocess.run(argv, cwd=cwd, env=env, capture_output=True,
                              check=True, timeout=60).stdout

    commit = run("git", "rev-parse", "--verify", "--end-of-options", revision + "^{commit}").decode().strip()
    archive = run("git", "archive", "--format=tar", commit)
    destination.mkdir(mode=0o700)
    try:
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as tree:
            for member in tree:
                path = Path(member.name)
                if (path.is_absolute() or ".." in path.parts or ".git" in path.parts
                        or not (member.isfile() or member.isdir())):
                    raise ValueError("unsafe_archive")
                target = destination / path
                if member.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with tree.extractfile(member) as source, target.open("xb") as sink:
                        shutil.copyfileobj(source, sink)
                    target.chmod(0o755 if member.mode & 0o111 else 0o644)
        run("git", "init", "-q", "--template=", "-b", "public", cwd=destination)
        run("git", "add", "--all", "--force", cwd=destination)
        run("git", "-c", "core.hooksPath=" + os.devnull, "-c", "commit.gpgsign=false",
            "commit", "--allow-empty", "-qm", "Public snapshot", cwd=destination)
        run(sys.executable, "scripts/verify_public_tree.py", "--rev", "HEAD", cwd=destination)
        run(sys.executable, "scripts/verify_no_case_tokens.py", "--rev", "HEAD",
            "--denylist", str(denied), cwd=destination)
    except BaseException:
        shutil.rmtree(destination)
        raise


try:
    prepare()
except BaseException:
    print(json.dumps({"state": "failed_closed"}, separators=(",", ":")))
    sys.exit(2)
print(json.dumps({"state": "prepared"}, separators=(",", ":")))
PY
