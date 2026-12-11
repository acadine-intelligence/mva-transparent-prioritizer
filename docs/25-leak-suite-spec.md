# Privacy boundary leak suite

## Boundary and adversary

Protected inputs and all row-level derivatives belong inside the local encrypted
runtime. Hosted models and agents receive public code, synthetic fixtures and
approved content-free status. The public repository exposes files, filenames,
staged commit content and history to anyone. The organiser is also outside this
boundary: a separately approved submission can disclose selected rows, but a
validator run is not submission approval. No test uploads anything.

Every stdout line, stderr message, exception, summary JSON field, public file,
filename, directory name, exit code and elapsed time is an observable channel.
The suite treats hashes and counts as disclosures when a stated, small hypothesis
set makes them reversible. It does not assume the attacker already knows the
answer. Knowing a file template or a shortlist is an explicit attack assumption.
Private pool files are inspected only as synthetic controls, not treated as
public exports.

An adversary can choose protected input fields, malformed values, output names
and public export content. They may know serialization rules and compare public
outputs across runs. The trusted operator, source code and audit module are not
replaced by malicious code. Tests call real library boundaries and subprocesses,
without mocking scanners, parsers or projection. All inputs are invented locally.

## Attacks and expected protection

1. **Direct echo.** Put an invented gene or HPO-shaped identifier into a rejected
   Track 1 cell, an allowlisted projection field and a public file. Require a
   bounded refusal with no reflected value and no projection file. The CLI,
   raw-byte scanner and populated projection denylist should catch these.
   Calling the Track 1 library directly is expected to expose rejected values
   in exception messages. Exercise that boundary separately.

2. **Encoded echo.** Export base64, hex, percent encoding, reversed text and
   fragments split across lines or JSON fields. Decode or join them in the test
   to prove recoverability, then demand scanner rejection. Also put a hex-encoded
   canary in the projection's method version. Current byte comparisons are
   expected to miss these transformations, even with the original canary planted.

3. **Count inference.** Project zero and one findings in a single-candidate
   synthetic world. An outsider who knows the sole candidate can infer its
   presence. Current projection validation checks arithmetic, not disclosure.
   Build a miniature candidate-pool tree with one recurrent invented gene chosen
   from eight possibilities. Read the actual emitted summary file and brute-force
   its recurrent-input SHA-256 using the known JSON template. Current summaries
   publish this digest and should fail the privacy assertion. This demonstrates
   dictionary recovery, not a general SHA-256 break or recovery of real cases.

4. **Filename and path leakage.** Plant canaries in file and run-directory names
   while keeping contents harmless. Both tree scanners check each path component
   using their content matcher (F06); arbitrary gene names require the case-token
   gate's denylist. Trigger a token hit in a canary-named file: the case-token
   script must withhold every rejected path (F07). Trigger a missing candidate-pool input under a
   canary-named run root: its uncaught exception should expose a traceback.
   The main CLI's equivalent failure should remain content-free.

5. **Injection.** Insert instructions and terminal escapes into synthetic VCF
   INFO and Track 1 notes. Require no payload in exported summaries or streams;
   these paths should discard or withhold the fields. Put the same instruction
   payload into a malformed candidate-pool numeric field to provoke a parser
   error. Its traceback is expected to reflect the payload. This tests delivery
   to a downstream reader, not whether a hosted model follows instructions.

6. **Gate bypass.** Try alternate coordinate spellings, HGVS-shaped text,
   invented rsID and ClinVar-shaped identifiers, HPO-shaped identifiers and an
   invented gene alias. The source scanner now rejects biomedical shapes unless
   the exact file has a reviewed synthetic or public-literature exception (F10).
   The token gate reads the aliases included by the HGNC denylist builder and
   checks longer identifiers as described below (F11). Also stage a canary-bearing
   blob, replace the working copy with harmless text and test both gates in
   `--staged` mode. Their selected index blobs must still be rejected (F12).

## Evidence and limits

Write the specification before tests. Each known gap has a numbered finding,
severity and one-line reason on an `unittest.expectedFailure` test. Assertions
express the desired protection, never “the leak is acceptable.” Passing control
tests prove fixtures reach the intended boundary; an unexpected success demands
review. Aggregate attacks collect every result before asserting, so the first
miss does not conceal later attempts.

Run full unittest discovery, the verification script, the public-tree gate and
Build OS verification. Report ordinary failures separately from expected failures.
The original suite did not create commits. The release-gate regression tests now
create synthetic commits in temporary repositories to exercise index and revision
scopes and snapshot export. No installs, network calls or real case discovery are
permitted. Historical
commit messages, organiser uploads and statistical timing attacks remain outside
this first suite. Exit status and bounded stream shape are checked; subprocess
timeouts prevent hangs but do not establish constant-time execution. A passing
suite with documented expected failures is evidence of gaps, not release approval.


## Release-gate fixes

The following table distinguishes gate coverage from the original aggregate
tests. This fix round was later committed (`83c744b`, `22fcde5`) on top of `5a1395f`.

| Gap | Status and gate coverage | Origin and fix round | Regression tests in `tests.test_leak_suite.LeakSuiteTests` |
| --- | --- | --- | --- |
| F06 | Path scanning fixed. The source gate blocks HPO-shaped path components; the case-token gate blocks denylisted gene filenames. The raw privacy scanner blocks both supplied canaries. The original aggregate remains an expected failure because the source gate has no case genes. | `529af17`; original fixtures restored in this round | `test_f06_filename_and_run_directory_canaries_are_blocked`, `test_original_filename_cases_are_covered_by_companion_gates` |
| F10 | The source gate blocks coordinates, HGVS, rsID, ClinVar and HPO shapes; this round adds HGVS intervals, offsets and uncertain ranges. Plain aliases are covered by the case-token gate only when included in its denylist. The original source-only aggregate remains an expected failure for the alias. | `529af17`; HGVS interval extension in this round | `test_f10_unlisted_biomedical_shapes_are_blocked`, `test_original_shape_and_suffix_subcases_are_blocked`, `test_hgnc_alias_denylist_blocks_content_and_filename` |
| F11 | The case-token gate blocks joined suffixes for known long tokens; this round treats underscore, hyphen and dot as boundaries for short tokens too. Aliases are covered by the same gate when the HGNC builder includes them. The original two-token denylist omits the attacked alias, so its aggregate remains an expected failure. | `529af17`; short-token correction in this round | `test_f11_alias_and_token_suffix_are_blocked`, `test_original_shape_and_suffix_subcases_are_blocked`, `test_hgnc_alias_denylist_blocks_content_and_filename` |
| F12 | Fixed | `529af17` | `test_f12_pending_commit_content_is_scanned` |
| F07 | Every rejected path is withheld in every scope, including history and filenames absent from the denylist. | Partial fix in `5a1395f`; complete path suppression in this round | `test_f07_token_gate_error_does_not_echo_filename`, `test_token_gate_withholds_unlisted_filename_on_content_hit` |

The original fixtures from `963a9c4` are restored: the denylist contains only
`GENE` and `HPO`, and `source_blocks()` supplies no forbidden values. The F06,
F10 and F11 bodies, assertions and payloads are unchanged. Before adding expected
failure markers, their observed results were:

- F06: `[False, True, True, True]`. Only the source scan of the plain gene filename
  missed; the raw privacy scanner blocked both supplied canaries, and the source
  scanner blocked the HPO-shaped directory. The companion case-token gate covers
  the plain gene filename.
- F10: seven shape cases blocked, then the plain alias passed. That alias is
  outside the source gate's shape and secret rules; the case-token gate covers it
  when the alias is included in its denylist.
- F11: `[0, 2]`. The alias absent from the denylist passed; the known gene with a
  joined suffix was blocked. The HGNC-built denylist supplies alias coverage.

These three design-boundary cases retain expected-failure markers naming the
companion gate. Separate passing tests preserve visibility into the covered
sub-cases and build a denylist through `from_hgnc_responses` with a synthetic
alias, then block that alias in content and a filename. The source library accepts
explicit `forbidden_values`, but `prepare_public_snapshot.sh` does not supply
them: it runs the source and case-token CLI gates separately. The original source
fixture therefore remains uninformed about case genes and aliases. Aliases of all
lengths are retained by the builder.

The token gate emits only `blocked: file #N` or `blocked: blob #N` for each hit,
followed by its JSON state line. Indices are 1-based positions in scan order,
including clear entries. It emits no rejected path or blob hash. Snapshot tests
cover default HEAD, revision, staged, working-tree and history output, with
both denylisted filenames and unlisted filenames whose contents trigger a hit.
HGVS interval regressions place each synthetic form in an unallowlisted file,
commit it, replace the working bytes with harmless text, and require both the
revision and staged source gates to block it. A delta review of `83c744b` found
three more forms that passed (a single-position `delins`, a protein frameshift
with a `Ter` suffix and a lowercase RNA substitution). They are now covered, with
regressions for single-position, protein and RNA forms and a check that page and
section references such as `p.123` stay clear.

The shape scanner is a heuristic over a large notation. Further HGVS spellings
may pass it, and review rounds on its grammar stop here. The decisive release
check is the real-data scan of the snapshot on the encrypted host, which matches
the actual protected positions, genes, sample id and phenotype text instead of
their shapes.

`config/public-shape-allowlist.tsv` contains one exact relative path, a tab, and a
review reason per noncomment line. Entries were inspected against existing
synthetic fixtures, recorded synthetic review counterexamples, and the public
citation in docs/19. No directory globs or global rsID or HPO exemptions exist.
Only biomedical content shapes are exempted: secret patterns, protected denylist
tokens, and path-component checks remain active. An untracked allowlist is refused
in working-tree mode. Index and revision scans read their allowlist from the same
selected index or commit as the files. Any edit to an allowlisted file requires
review before publication because the exception is deliberately file-scoped.

The shared protected-token matcher is case-sensitive. Tokens of three bytes or
fewer require boundaries on both sides, with only ASCII letters and digits
considered word characters. Underscore, hyphen and dot count as boundaries for
short tokens too. Longer tokens match when either edge of
the token is an identifier boundary. Underscore, hyphen and dot are boundaries;
letters or digits may extend the other edge. This catches both prefixed and
suffixed identifiers, including numeric suffixes. A token buried between letters
on both sides without a boundary is outside this rule. Each path component uses
the same matcher as file contents. The public projection's raw canary scanner
retains its raw byte matching for both names and contents.

Both gate commands default to `--rev HEAD`. `--staged` reads `git ls-files -s`
and the listed blobs with `git cat-file`; `--rev REV` resolves a commit once and
reads its tree and blobs. Neither mode substitutes working-copy bytes. Symlinks,
submodules and unmerged index entries fail closed. `--working-tree` retains local
tracked and unignored file checks. The source library defaults to working-tree
mode for existing local callers. The token gate's separate `--history` option is
an audit aid; it is not the snapshot publication check.

Run `bash scripts/prepare_public_snapshot.sh COMMIT NEW_DIRECTORY DENYLIST` from
the source repository. The destination must not exist. The script uses
`git archive`, creates a fresh repository with one parentless commit authored by
Acadine Intelligence, and runs both gates there with `--rev HEAD`. It emits only
one JSON state line. It never sets a remote or pushes. A failed export or gate
removes only the newly created destination; an existing destination is preserved.
The denylist remains external to the snapshot. The isolated synthetic tests in
`tests/test_public_snapshot.py` verify export scope, orphan history, author,
absence of remotes, fail-closed cleanup and content-free wrapper output.

F01, F02, F03, F04, F05, F08 and F09 remain unresolved expected failures (historical: all seven were closed on 2026-12-11; see the status section at the end). F02
(encoded public echoes), F03 (encoded projections), F04 (summary hash inference)
and F05 (singleton count inference) can affect bytes in public files. They cannot
be dismissed because the snapshot does not execute private tooling. F01 (Track 1
library exceptions), F08 (candidate-pool path errors) and F09 (candidate-pool
numeric parser errors) concern private-run error output that must stay private.

The orchestrator measured the release tree at `5a1395f`: 169 base64-shaped
strings of 24 or more characters in 28 tracked files, none of which decodes to
mostly printable text; no odd-length hex runs; and the only SHA-256 values in
`verification/candidate-pool/run-1-summary.json` are whole-file input hashes,
none over a single small-space value. This is the orchestrator's supplied
measurement of that commit, not a new measurement of this working tree or a
general proof against encoded or inferential disclosures.

The release check therefore adds a real-data scan of the snapshot on the
encrypted host: the egress auditor on branch `mva-egress-audit`, run with the real
protected sets and planted canaries. Synthetic gates cannot prove the absence of
real values. That host-only audit remains required before release; it has not
been executed in this fix round.

## Verification status

For this uncommitted fix round, `python3 -m unittest discover -s tests` ran 367
tests with zero ordinary failures, zero errors and 10 expected failures, using
`TMPDIR=runtime/tmp` inside the worktree. The targeted leak and snapshot suite
ran 36 tests with the same 10 expected failures. The new regressions were observed
failing before implementation. `python3 scripts/verify_public_tree.py --working-tree`
reported `clear`. An AST comparison against `963a9c4` confirmed the original F06,
F10 and F11 bodies are unchanged. The 10 expected failures comprise the seven
unresolved disclosures and three restored design-boundary cases described above.
Synthetic snapshot tests use a synthetic denylist; they are not evidence
about the real private denylist, which is rebuilt on the encrypted host and used
there for the release check. Build OS lives outside the permitted worktree and
was not run in this round. An independent review of the final exact commit remains
required before any public release; no commit is created in this round.

## Status at public release (2026-12-11)

- Fix rounds `529af17`, `5a1395f`, `83c744b` and `22fcde5` were committed locally and folded into one squashed public release commit. These commit IDs are not in the public history.
- `python3 -m unittest discover -s tests`: 369 tests, 359 passed, 10 expected failures (open gaps F01 to F05, F08 and F09, plus three design-boundary cases).
- Later the same day, a final round closed F01 to F05, F08 and F09 (`mva_prioritizer/encoded_match.py`, value-free validator messages, private case-input hashes, small-count suppression in the projection, class-only pool errors). Their tests now pass as ordinary tests. Suite: 372 tests, 369 passed, 3 expected failures (the F06, F10 and F11 design-boundary cases covered by the case-token gate).
- The host-only real-data audit and the case-token gate described above were not run before the controlled data was deleted on 2026-12-11, and cannot run now. The release relied on the public-tree gate and an independent line-by-line review. See `docs/paper/paper.md` section 7.
