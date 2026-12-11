"""Synthetic release export and scanner scope regressions."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from mva_prioritizer.source_scan import scan_public_source_tree
from mva_prioritizer.token_matcher import token_pattern
from scripts.build_case_token_denylist import from_hgnc_responses

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "SYNTHPRIVATEQZX"


class PublicSnapshotTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.repo = self.base / "repo"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "synthetic")
        self.denylist = self.base / "denylist.txt"
        self.denylist.write_text(TOKEN + "\n")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, capture_output=True,
                              check=True, timeout=20).stdout.decode().strip()

    def commit(self):
        self.git("add", ".")
        self.git("-c", "user.name=Synthetic", "-c", "user.email=synthetic@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "-qm", "Synthetic fixture")
        return self.git("rev-parse", "HEAD")

    def gate(self, script, *scope):
        args = [sys.executable, str(ROOT / "scripts" / script), "--root", str(self.repo), *scope]
        if script == "verify_no_case_tokens.py":
            args += ["--denylist", str(self.denylist)]
        return subprocess.run(args, capture_output=True, text=True, timeout=20)

    def test_scope_reads_selected_blobs_and_paths(self):
        path = self.repo / "export.txt"
        # The source gate recognises the machine path; the token gate recognises the token.
        blocked = TOKEN + "\n/" + "Users" + "/" + TOKEN + "/run\n"
        path.write_text(blocked)
        bad = self.commit()
        path.write_text("harmless\n")
        good = self.commit()
        path.write_text(blocked)
        self.git("add", ".")
        path.write_text("harmless\n")
        for script in ("verify_public_tree.py", "verify_no_case_tokens.py"):
            for scope, expected in (((), 0), (("--rev", good), 0), (("--rev", bad), 2),
                                    (("--staged",), 2), (("--working-tree",), 0)):
                with self.subTest(script=script, scope=scope):
                    result = self.gate(script, *scope)
                    self.assertEqual(result.returncode, expected)
                    self.assertNotIn(TOKEN, result.stdout + result.stderr)
                    self.assertNotIn("export.txt", result.stdout + result.stderr)
        self.git("reset", "--hard", good)
        for relative in (TOKEN + ".txt", TOKEN + "/status.txt"):
            p = self.repo / relative
            p.parent.mkdir(exist_ok=True)
            p.write_text("harmless")
        commit = self.commit()
        for scope in (("--staged",), ("--rev", commit), ("--working-tree",)):
            result = self.gate("verify_no_case_tokens.py", *scope)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn(TOKEN, result.stdout + result.stderr)
            self.assertNotIn("status.txt", result.stdout + result.stderr)

    def test_alias_builder_and_joined_token_boundaries(self):
        directory = self.base / "hgnc"
        directory.mkdir()
        (directory / "response.json").write_text(json.dumps({"response": {"docs": [{
            "symbol": TOKEN, "alias_symbol": [TOKEN + "ALIAS", "XY"],
            "prev_symbol": [TOKEN + "OLD"],
        }]}}))
        tokens = from_hgnc_responses(directory)
        self.assertTrue({TOKEN, TOKEN + "ALIAS", TOKEN + "OLD", "XY"} <= tokens)
        matcher = token_pattern(t.encode() for t in tokens | {"ABC"})
        for token in (TOKEN, TOKEN + "ALIAS", TOKEN + "OLD"):
            for affix in ("_suffix", "-suffix", ".suffix", "123", "letters"):
                self.assertIsNotNone(matcher.search((token + affix).encode()))
                self.assertIsNotNone(matcher.search((affix + token).encode()))
        self.assertIsNotNone(matcher.search(b" ABC "))
        self.assertIsNotNone(matcher.search(b" ABC_suffix "))
        self.assertIsNone(matcher.search(b" ABC123 prefixABC "))
        self.assertIsNone(matcher.search(("prefix" + TOKEN + "suffix").encode()))

    def test_short_tokens_block_content_and_filenames_at_punctuation_boundaries(self):
        self.denylist.write_text("QZ\n")
        for value, expected in (("QZ_transcript", 2), ("QZ-like", 2), ("QZ.txt", 2),
                                ("transcript_QZ", 2), ("like-QZ", 2), ("txt.QZ", 2),
                                ("QZX", 0), ("XQZ", 0), ("QZ1", 0), ("1QZ", 0)):
            for in_name in (False, True):
                with self.subTest(value=value, in_name=in_name):
                    path = self.repo / (value if in_name else "export.txt")
                    path.write_text("harmless" if in_name else value)
                    self.assertEqual(self.gate("verify_no_case_tokens.py", "--working-tree").returncode,
                                     expected)
                    path.unlink()
        for token in (b"Q", b"QZ", b"QZX"):
            matcher = token_pattern([token])
            for boundary in (b"_", b"-", b"."):
                self.assertIsNotNone(matcher.search(token + boundary + b"suffix"))
                self.assertIsNotNone(matcher.search(b"prefix" + boundary + token))
            self.assertIsNone(matcher.search(token + b"X"))
            self.assertIsNone(matcher.search(b"X" + token))

    def test_token_gate_reports_only_scan_ordinals_in_every_scope(self):
        names = ("a-clear.txt", "b-unlisted-sensitive-name.txt", "c-" + TOKEN + ".txt")
        for name, payload in zip(names, ("clear", TOKEN, "harmless")):
            (self.repo / name).write_text(payload)
        commit = self.commit()
        for scope in ((), ("--rev", commit), ("--staged",), ("--working-tree",), ("--history",)):
            with self.subTest(scope=scope):
                result = self.gate("verify_no_case_tokens.py", *scope)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                for name in names:
                    self.assertNotIn(name, result.stderr)
                self.assertNotIn(str(self.repo), result.stderr)
                self.assertNotIn(TOKEN, result.stderr)
                lines = result.stderr.splitlines()
                self.assertEqual(len(lines), 3)
                if scope == ("--history",):
                    # The clear blob is first in this single-commit tree's scan order.
                    self.assertEqual(lines[:2], ["blocked: blob #2", "blocked: blob #3"])
                    self.assertEqual(json.loads(lines[-1]), {
                        "state": "failed_closed", "error": "case_token_in_history",
                        "blobs": 2, "scanned": 3,
                    })
                else:
                    self.assertEqual(lines[:2], ["blocked: file #2", "blocked: file #3"])
                    self.assertEqual(json.loads(lines[-1]), {
                        "state": "failed_closed", "error": "case_token_present", "files": 2,
                    })

    def test_release_gate_blocks_hgvs_intervals_in_unallowlisted_files(self):
        operations = ("del", "dup", "insAC", "delinsAC", "inv", "con")
        payloads = [prefix + ".4242_4244" + operation
                    for prefix in ("c", "g", "n", "m", "r", "p")
                    for operation in operations]
        payloads += ["p.Arg42_Gly44" + operation
                     for operation in ("del", "dup", "insSer", "delinsSer", "inv", "con")]
        payloads += ["c.123+5_123+9" + operation for operation in operations]
        payloads += [prefix + ".(4242_4244)del" for prefix in ("c", "g", "n", "m", "r", "p")]
        payloads += ["c.(123+5_123+9)_(124-9_124-5)del", "c.(?_123)_(456_?)dup",
                     "c.-12_-10del", "c.*12_*14delinsAC", "r.42_44insac",
                     "g.(4242_4244)_(4250_4252)inv", "n.(?_42)_(44_?)con",
                     "m.(42_44)dup", "p.(Arg42_Gly44del)", "p.(Arg42_Gly44)del",
                     "p.(Arg42_Gly44)_(Ser46_Val48)delinsSer"]
        path = self.repo / "unallowlisted.txt"
        for payload in payloads:
            with self.subTest(payload=payload):
                path.write_text(payload)
                commit = self.commit()
                path.write_text("harmless")
                self.assertEqual(self.gate("verify_public_tree.py", "--rev", commit).returncode, 2)
                self.assertEqual(self.gate("verify_public_tree.py", "--staged").returncode, 2)

    def test_release_gate_blocks_single_position_and_protein_forms(self):
        """Review of 83c744b: single-position delins, protein frameshifts and RNA substitutions."""
        payloads = ["c.4242delinsAC", "g.4242delinsAC", "c.4242dupA", "c.4242insT", "c.4242+5delG",
                    "p.Arg42GlyfsTer12", "p.Arg42fs", "p.Arg42GlyfsTer?", "p.Met1ext-5", "p.(Arg42Gly)",
                    "r.4242a>c", "r.4242u>g", "c.4242A>G", "n.42del"]
        path = self.repo / "unallowlisted.txt"
        for payload in payloads:
            with self.subTest(payload=payload):
                path.write_text(payload)
                commit = self.commit()
                path.write_text("harmless")
                self.assertEqual(self.gate("verify_public_tree.py", "--rev", commit).returncode, 2)
                self.assertEqual(self.gate("verify_public_tree.py", "--staged").returncode, 2)

    def test_page_and_section_references_are_not_shapes(self):
        from mva_prioritizer.biomedical_shapes import contains_biomedical_shape
        for text in (b"see p.123 of the report", b"section c.4 and r.2", b"p. 42", b"version 1.2.3"):
            with self.subTest(text=text):
                self.assertFalse(contains_biomedical_shape(text))

    def test_allowlist_is_exact_tracked_scoped_and_does_not_exempt_secrets(self):
        payload = "HP:" + "9999931"
        (self.repo / "example.txt").write_text(payload)
        self.commit()
        config = self.repo / "config/public-shape-allowlist.tsv"
        config.parent.mkdir()
        config.write_text("example.txt\tSynthetic ontology example.\n")
        with self.assertRaises(ValueError):
            scan_public_source_tree(self.repo)
        self.git("add", ".")
        self.assertEqual(scan_public_source_tree(self.repo, staged=True).state, "clear")
        self.assertEqual(self.gate("verify_public_tree.py").returncode, 2)
        self.commit()
        self.assertEqual(self.gate("verify_public_tree.py").returncode, 0)
        (self.repo / "another.txt").write_text(payload)
        self.assertEqual(self.gate("verify_public_tree.py", "--working-tree").returncode, 2)
        (self.repo / "another.txt").unlink()
        (self.repo / "example.txt").write_text("/" + "Users" + "/synthetic/file")
        self.assertEqual(self.gate("verify_public_tree.py", "--working-tree").returncode, 2)
        (self.repo / "example.txt").write_text("harmless")
        p = self.repo / (payload + ".txt")
        p.write_text("harmless")
        config.write_text(config.read_text() + p.name + "\tSynthetic name.\n")
        self.assertEqual(self.gate("verify_public_tree.py", "--working-tree").returncode, 2)

    def test_staged_and_commit_shapes_ignore_working_copy_allowlist_edits(self):
        path = self.repo / "export.txt"
        payloads = ["chr" + "9:999991:A:T", "9-" + "999991-A-T", "chr9 " + "g.999991A>T",
                    "NM_" + "999999991.1:c.91A>T", "rs" + "999999991",
                    "HP:" + "9999991", "VCV" + "999999991", "RCV" + "999999991",
                    "SCV" + "999999991", "p." + "Arg91Ter"]
        for payload in payloads:
            with self.subTest(payload=payload):
                path.write_text(payload)
                self.git("add", ".")
                path.write_text("harmless")
                self.assertEqual(self.gate("verify_public_tree.py", "--staged").returncode, 2)
        path.write_text(payloads[0])
        commit = self.commit()
        config = self.repo / "config/public-shape-allowlist.tsv"
        config.parent.mkdir()
        config.write_text("export.txt\tSynthetic example.\n")
        self.assertEqual(self.gate("verify_public_tree.py", "--rev", commit).returncode, 2)
        self.assertEqual(self.gate("verify_public_tree.py", "--staged").returncode, 2)
        self.git("add", ".")
        self.assertEqual(self.gate("verify_public_tree.py", "--staged").returncode, 0)

    def test_gate_errors_do_not_echo_arguments_or_filesystem_paths(self):
        for script in ("verify_public_tree.py", "verify_no_case_tokens.py"):
            for scope in (("--rev", TOKEN), ("--unknown-" + TOKEN,), ("--rev",)):
                result = self.gate(script, *scope)
                self.assertEqual(result.returncode, 2)
                self.assertNotIn(TOKEN, result.stdout + result.stderr)
                self.assertNotIn(str(self.repo), result.stdout + result.stderr)
                self.assertNotIn("Traceback", result.stdout + result.stderr)

    def test_nonregular_git_entries_fail_closed(self):
        (self.repo / "link").symlink_to("missing-" + TOKEN)
        commit = self.commit()
        for script in ("verify_public_tree.py", "verify_no_case_tokens.py"):
            for scope in (("--staged",), ("--rev", commit), ("--working-tree",)):
                result = self.gate(script, *scope)
                self.assertEqual(result.returncode, 2)
                self.assertNotIn(TOKEN, result.stdout + result.stderr)

    def copy_gates(self):
        for directory in ("mva_prioritizer", "config", "schemas"):
            shutil.copytree(ROOT / directory, self.repo / directory,
                            ignore=shutil.ignore_patterns("__pycache__"))
        (self.repo / "scripts").mkdir()
        for name in ("verify_public_tree.py", "verify_no_case_tokens.py"):
            shutil.copy2(ROOT / "scripts" / name, self.repo / "scripts" / name)
        (self.repo / ".gitignore").write_text("__pycache__/\n")

    def snapshot(self, commit, destination):
        return subprocess.run(["bash", str(ROOT / "scripts/prepare_public_snapshot.sh"),
                               commit, str(destination), str(self.denylist)], cwd=self.repo,
                              capture_output=True, text=True, timeout=30)

    def test_snapshot_is_one_orphan_commit_with_no_remote_and_exact_selected_bytes(self):
        self.copy_gates()
        (self.repo / "export.txt").write_text(TOKEN)
        self.commit()
        (self.repo / "export.txt").write_text("harmless\n")
        clean = self.commit()
        (self.repo / "export.txt").write_text(TOKEN)
        destination = self.base / "snapshot"
        result = self.snapshot(clean, destination)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout), {"state": "prepared"})
        self.assertEqual(result.stderr, "")
        self.assertEqual((destination / "export.txt").read_text(), "harmless\n")
        def git(*args):
            return subprocess.check_output(["git", "-C", str(destination), *args]).decode().strip()
        self.assertEqual(git("rev-list", "--count", "--all"), "1")
        self.assertEqual(len(git("rev-list", "--parents", "HEAD").split()), 1)
        self.assertEqual(git("log", "-1", "--format=%an"), "Acadine Intelligence")
        self.assertEqual(git("remote"), "")
        result = self.snapshot(clean, destination)
        self.assertEqual(result.returncode, 2)
        self.assertEqual((destination / "export.txt").read_text(), "harmless\n")

    def test_snapshot_refuses_content_paths_and_missing_denylist_without_echo(self):
        self.copy_gates()
        (self.repo / "export.txt").write_text(TOKEN)
        bad = self.commit()
        destination = self.base / TOKEN
        for commit in (bad, "missing-" + TOKEN):
            result = self.snapshot(commit, destination)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(json.loads(result.stdout), {"state": "failed_closed"})
            self.assertEqual(result.stderr, "")
            self.assertFalse(destination.exists())
        (self.repo / "export.txt").write_text("harmless")
        (self.repo / (TOKEN + ".txt")).write_text("harmless")
        bad_path = self.commit()
        self.assertEqual(self.snapshot(bad_path, destination).returncode, 2)
        self.assertFalse(destination.exists())
        (self.repo / (TOKEN + ".txt")).unlink()
        clean = self.commit()
        self.denylist.unlink()
        self.assertEqual(self.snapshot(clean, destination).returncode, 2)
        self.assertFalse(destination.exists())


if __name__ == "__main__":
    unittest.main()
