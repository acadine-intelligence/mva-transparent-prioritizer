"""Count encoded-looking strings in the tracked tree (paper section 3.4, F02/F03 check).

Pattern: runs of 24+ base64 alphabet characters, excluding runs that are pure hex
or pure letters (hashes and words). Each run is base64-decoded; a decode with more
than 80 percent printable ASCII is reported as a finding. Hex runs of 16+ characters
with odd length are also reported. Prints counts only, never matched values.

Usage: python3 verification/paper-v1/encoded_scan.py   (from the repository root)
"""
import base64
import binascii
import json
import re
import subprocess

B64 = re.compile(rb"[A-Za-z0-9+/]{24,}={0,2}")
HEX = re.compile(rb"\b[0-9a-fA-F]{16,}\b")


def main() -> None:
    files = subprocess.run(["git", "ls-files", "-z"], capture_output=True, check=True).stdout.split(b"\0")
    runs, run_files, printable, odd_hex = 0, set(), 0, 0
    for name in filter(None, files):
        try:
            data = open(name, "rb").read()
        except OSError:
            continue
        for match in B64.finditer(data):
            value = match.group()
            if re.fullmatch(rb"[0-9a-fA-F]+", value) or re.fullmatch(rb"[A-Za-z]+", value):
                continue
            runs += 1
            run_files.add(name)
            try:
                decoded = base64.b64decode(value + b"=" * (-len(value) % 4))
            except binascii.Error:
                continue
            if decoded and sum(32 <= c < 127 for c in decoded) / len(decoded) > 0.8:
                printable += 1
        odd_hex += sum(len(m.group()) % 2 for m in HEX.finditer(data))
    print(json.dumps({"base64_shaped_runs": runs, "files_with_runs": len(run_files),
                      "decodes_mostly_printable": printable, "odd_length_hex_runs": odd_hex}))


if __name__ == "__main__":
    main()
