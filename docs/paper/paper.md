# Agents near patient data: a sealed runtime, a self-attacking leak suite and a scorer audit for single-case rare-disease variant prioritization

Version 1.1, 11 December 2026. Public release on GitHub. Not submitted for peer review. Version 1.1 closes the last seven leak-suite gaps (section 3.4).

Authors: Jonathan Bylos (Acadine Intelligence). AI agents did most of the engineering, literature research, drafting and review; see the disclosure section.

Embargo note: section 11 of the MVA Hackathon 2026 rules says participants may not submit manuscripts for peer-reviewed publication that use the hackathon dataset until the organisers post their summary report or preprint. The same section lets participants share code, models and derived outputs publicly at any time.[1] Parts A and C use synthetic data and the published scorer for their results. Part B reports aggregate results on the hackathon case. The method and file shape are in our CC-BY submission report (`docs/26`); the scorer output is recorded in `docs/28`. This paper is released alongside the code and derived outputs and is not a manuscript submission. We will not submit any part that uses the hackathon dataset for peer review or to a preprint server until the organisers post their summary. Parts A and C also describe case-related elements (the slips in section 3.2 and a denylist built from case data), so that check applies to them too.

## Abstract

Teams want to use frontier AI models on an undiagnosed child's genome, but genomes and phenotype records cannot be pasted into hosted models. We report a working pattern for this situation and the tests we used to check it. AI agents wrote, researched and reviewed all code against synthetic fixtures. Patient records stayed on one encrypted, offline machine, and a counts-only interface returned fixed-schema aggregates to the agent host. Established engines (Exomiser 15.1 coding and Genomiser noncoding lanes on GRCh38)[3][4] produced the evidence. A selection rule, written and reviewed before it ran on case data, turned that evidence into a ten-row ranked file. On the MVA Hackathon 2026 Track 1 case, row 1 matched the clinically confirmed compound-heterozygous pair exactly (100/100 rank points, F-max 1.000). We do not claim this generalises: it is one case. The two reusable contributions are a privacy leak suite and a scorer audit. The leak suite runs 21 synthetic attacks and controls against the real entry points; on first run, 12 attack tests got through. Fix rounds closed all of them by 11 December 2026; three design-boundary cases rely on a companion gate. The scorer audit brute-forced 1,843,650 submission layouts against the official evaluator and found 48,608 cases where adding the correct answer lowered the score. Three quarters of those came from speculative pairs that name one right allele and one wrong one.

## 1. Introduction

Rare-disease genome analysis is an N-of-1 problem. A family, a foundation or a small clinical team holds one genome, one phenotype description and no parents' data. Modern AI tools are good at the engineering and literature work this analysis needs. Data terms, consent and plain caution keep the patient record away from hosted models. In practice AI help often stops at the door of the data.

We asked a narrower question than "can AI find the variant". Can AI agents do most of the engineering, research and review while the records stay on one sealed machine? Can that claim be tested instead of trusted?

This paper makes three contributions:

- A. A sealed-runtime pattern with a counts-only interface, plus a leak suite that attacks it. (Synthetic data only.)
- B. A pre-written selection rule over established engines, and its result on one hackathon case. (Uses the hackathon dataset; embargoed.)
- C. A brute-force audit of the hackathon's official Track 1 scorer, and the submission-shape rules that follow from it. (Synthetic layouts only.)

## 2. Setting

The MVA Hackathon 2026 ("Rare Disease, Real Kid") supplied one proband's sequencing data and phenotype terms. Track 1 asked for up to ten ranked rows, each a single allele or a compound-heterozygous pair, with an estimated probability of causal relevance (EPCR) per row. The official evaluator[2] awards rank points for full matches by tier (100 at rank 1, 50 at ranks 2 to 3, 25 at ranks 4 to 5, 10 at ranks 6 to 10) and partial credit for rows that intersect the true pair, plus an F-max metric over EPCR thresholds. No parental data and no read-backed phase were available.

## 3. Part A: sealed runtime and leak suite

### 3.1 Design

- Patient records (genome, phenotype document, variant-level results) lived on one encrypted, offline machine.
- Agents worked on a separate host against synthetic fixtures. Code reached the sealed machine as a frozen, hash-checked commit.
- The interface back to the agent host returned only fixed-schema aggregates: counts, booleans, hashes and exit codes, plus gene-level summaries used locally to build leak checks.
- Error output from private steps was discarded, because error messages are a leak route.
- Review questions about the real case were answered by small programs returning only booleans and ranks.

### 3.2 Known slips

The boundary was not perfect, and we report the slips. A claim-checking script copied case-derived gene symbols into a tracked file. Before an internal review caught it, two hosted model services read that file. The file was fixed and a denylist gate was added. Separately, one public-literature research brief to a hosted model contained one aggregate sentence derived from the case. No genome, phenotype document or variant-level record went to a model. Beyond the designed aggregates, these are the only routes we know of.

### 3.3 Leak suite

A privacy claim checked only by its authors is a hope. We wrote 21 synthetic tests (attacks and controls) against the real entry points, with canary values standing in for patient data. Attack classes:

- error messages that echo a rejected value or file path;
- values disguised by base64, hex, reversal or line splitting;
- a hash in a public summary that can be inverted when few values are possible;
- counts that reveal whether a known candidate is present;
- protected text in file or folder names;
- identifier shapes (HGVS, rsID, ClinVar, HPO, coordinates) and gene aliases the scanners missed;
- scanners that checked the working tree instead of the bytes staged for commit.

Each gap is recorded as an expected failure whose assertion states the desired protection. A passing suite with expected failures is evidence of gaps, not release approval.

### 3.4 Results

| Stage | Attack tests that got through |
|---|---:|
| First run | 12 |
| After fix rounds (F06, F07, F10, F11, F12) | 7 open (F01 to F05, F08, F09) |
| After the 2026-12-11 round (version 1.1) | 0 open |

Current suite (re-run on 2026-12-11 after the last round): 372 tests, 369 passed, 3 expected failures. The three are design-boundary cases (F06, F10, F11) where the source gate alone cannot know case genes; the companion case-token gate covers them.

The last seven gaps were closed as follows.

- F01 (Track 1 library exceptions), F08 (candidate-pool path errors) and F09 (candidate-pool number-parser errors) concerned error output from private runs. The sealed runtime discarded that output (section 3.1), so it never reached the agent host or a public file. The validator's messages now name the field and never the value, and the pool tool reports only the exception class.
- F02 (encoded public echoes) and F03 (encoded projections) affected bytes in public files. A shared matcher (`mva_prioritizer/encoded_match.py`) now checks each protected value raw, reversed, hex-encoded, URL-encoded, base64-encoded at all three byte offsets, with whitespace removed, and across concatenated JSON string fields. The public-tree scan and the safe projection both use it. It is a bounded defence: encryption, compression, case changes, form-encoded spaces and combined encodings (for example hex of the reversed value) still pass.
- F04 (summary-hash inference): the public candidate-pool summary no longer carries hashes of case-derived inputs; they move to a private file. The summary from the real run (`verification/candidate-pool/run-1-summary.json`) predates this fix and still holds the hash of the recurrent-gene file. That file lists 30 ordered gene symbols, so recovering it from the hash would need the exact ordered list.
- F05 (singleton-count inference): the public projection publishes counts below 5, including 0, as `<5`, always lists every finding type, and gives every small result the same state. When any type count is suppressed, the total is published as `>=5`, so the suppressed value cannot be recovered by subtraction. Exact counts stay private.

Before these fixes, we measured the public tree directly. For the release tree at commit `5a1395f`: 169 base64-shaped strings of 24 or more characters in 28 tracked files, none of which decodes to mostly printable text, and no odd-length hex runs. On the release tree for version 1.0 (2026-12-11) we repeated the check with `verification/paper-v1/encoded_scan.py` (result in the same folder), with the same outcome. Counts depend on the pattern definition in the script.

The release gate (`scripts/prepare_public_snapshot.sh`, commits `529af17` to `22fcde5`) exports one reviewed commit into a fresh repository with no history. It then runs the public-tree gate (identifier shapes, secrets, machine paths, staged bytes) and the case-token gate (a denylist built on the sealed machine) inside that snapshot. Section 7 records how the version 1.0 release departed from that plan. Commit IDs in this section and in `docs/25` (`529af17`, `5a1395f`, `83c744b`, `22fcde5`) refer to private pre-release history; the public repository holds that work as one squashed commit.

## 4. Part B: selection rule and case result (EMBARGOED)

### 4.1 Engines

Exomiser 15.1 ran separate coding and noncoding (Genomiser) lanes on pinned GRCh38 with VEP and ClinVar annotation.[3][4][8][9] Phenotype terms used the Human Phenotype Ontology.[10] Two 2025 studies support the same parameter direction.[5][7] Engine scores and inheritance annotations stay as reported; we do not merge them into an invented clinical probability. A stricter noncoding threshold run (ReMM 0.963) shows which candidates depend on a borderline call. A full-evaluation replay makes filter rejections inspectable.

### 4.2 Selection rule

The rule fixes pool assembly, three named exclusions, tiers, pairing, row order, the confidence ladder and the ten-row cap. A human may change a row only with a written reason. It went through seven independent reviews (six failed, the seventh passed) before it ran on case data. Nine syndrome genes were declared from public literature on 7 September 2026, before case inspection. This is a partial pre-registration: earlier results, disclosed in `docs/22`, already constrained the shortlist.

### 4.3 Published-allele catalog

We built a catalog of 27 published disease alleles reported to escape standard filters (for example, regulatory alleles far upstream of the gene). Each entry's GRCh38 reference bases were checked against Ensembl and the catalog's SHA-256 was recorded before any lookup. The rule promised that zero matches would leave the output byte-identical, and tests enforce it.

### 4.4 Result

- Ten rows: two compound-heterozygous pairs and eight single alleles.
- Catalog matches: 0 of 27, so the file equals the original rule output.
- Scorer: 100/100 rank points, F-max 1.000 at EPCR threshold 0.9, full match at rank 1. One upload; the scorer was not probed.
- Row 1 lies in one of the nine predeclared genes. Both alleles passed every filter in both lanes.

Pool and tier counts from Steps 1 to 3 are public in `docs/22`: 2,070 alleles in the pool, 0 removed by the three exclusions, and tiers A 165, B 0, C 105, D 1,800. The ReMM 0.963 sensitivity run retained 263 of 365 unique variants. Counts after Step 4 and the catalog lookup were not exported from the sealed machine and cannot be recomputed now that the data is deleted (section 8).

### 4.5 What this does not show

One case is not a success rate. Without parents or phased reads, the pair was a ranked hypothesis that the alleles sit on different copies. No clinician reviewed the rows. The supplied calls carry no structural-variant fields.

## 5. Part C: scorer audit

### 5.1 Method

We vendored the official evaluator, pinned its bytes and scored 1,843,650 synthetic layouts: 1,735,200 comparisons that append rows strictly below existing rows, and 108,450 that add a row at an EPCR equal to an existing row. The scripts are in `verification/scorer-hedging/`. We re-ran them on 2026-12-11 and the output was byte-identical to the recorded results (receipts in `verification/paper-v1/`). A full run takes seconds on a laptop.

### 5.2 Findings

| Behaviour | Cases where the score dropped |
|---|---:|
| Row appended strictly below, rank points fell | 48,608 |
| Row appended strictly below, F-max fell | 0 |
| Row added at equal EPCR, F-max fell | 44,090 |
| Row added at equal EPCR, rank points fell | 7,216 |

Every one of the 48,608 rank-point drops is the same inversion: the exact true pair placed below a higher row that already earned partial credit. The higher row was a pair with one true and one wrong allele in 36,456 cases (75.0%), and a single true allele in 12,152 (25.0%). The cause is the partial-match test, a set intersection: a speculative pair earns the same partial credit as its correct allele alone, and blocks the full match beneath it.

### 5.3 Rules for submitters

1. Put the leading pair in row 1.
2. Never place a single allele above a pair that contains it.
3. Rank alternative partners below the primary pair.
4. Make every EPCR distinct; ties cost F-max and are broken by file order.
5. Rows below the top pair cost F-max if the pair is wrong; state that trade.

### 5.4 For organisers

Any challenge scorer that gives partial credit by intersection and ranks by tier can invert. The audit takes seconds on a laptop and can run before launch.

## 6. Discussion

The useful output is not the perfect score. It is a boundary that a reviewer can attack, and a record of where it failed. Twelve attack tests got through on first run, which is why the suite exists. The same pattern (sealed host, counts-only interface, frozen code, adversarial suite) can wrap other engines and other sensitive data.

## 7. Limitations

- Research software. We make no diagnosis or treatment claim.
- Single case.
- Partial pre-registration.
- Reviews checked code, not biology.
- Two known slips sent case-derived gene symbols or one aggregate sentence to hosted models (section 3.2).
- Our release plan required one more check before the leak-suite code went public: a real-data scan of the snapshot on the sealed machine, using the real protected values and planted canaries. That check, and the case-token gate that needs the private denylist, were not run before the controlled data was deleted, and they cannot run now. This release is one squashed commit on top of the existing public branch. It relies instead on the design (agents wrote this code against synthetic fixtures only), the public-tree gate, and two independent reviews on 2026-12-11. The first scanned every added line, including the intermediate commits folded into the squash, for gene symbols, coordinates, identifiers, sample IDs, paths and secrets. It found no case-derived values; it flagged the placeholder labels `SYN1` and `SYN2` because they are also real gene symbols, and we kept them as the project's long-standing synthetic convention. The second review checked the final corrections.

## 8. Data and code availability

Code, selection rule, leak suite, scorer audit and synthetic fixtures: https://github.com/acadine-intelligence/mva-transparent-prioritizer. Detailed methods are in `docs/21` (pipeline), `docs/22` (selection rule, review history), `docs/24` (published-allele search), `docs/25` (leak suite) and `docs/26` and `docs/28` (submission report and scorer result).

We deleted all controlled hackathon data, and every dataset derived from it, on 11 December 2026. The hackathon data is gated by the organisers and is not redistributed here.[6] Submissions are released under CC-BY by the hackathon rules.[1]

## 9. AI and software disclosure

AI agents did software development, public-literature research, drafting and code review through subscription plans: OpenAI ChatGPT Pro (Codex CLI), Anthropic Claude Max (Claude Code), Z.ai GLM Coding Plan, Moonshot Kimi, Nous Portal. Model-training settings were off where the provider offers them. A pay-per-call decision-model API (TypeSafe Jev) scored claim-provenance checks and a semantic leak scan. All case-level computation ran as deterministic programs on the encrypted machine.

## References

1. Sage Bionetworks. Rare Disease, Real Kid: MVA Hackathon 2026, Official Rules. https://huggingface.co/spaces/SageBio/rare-disease-real-kid-mva-hackathon-2026/blob/main/tabs/rules.py
2. Sage Bionetworks. MVA Hackathon 2026 Track 1 submission page and evaluator. https://huggingface.co/spaces/SageBio/rare-disease-real-kid-mva-hackathon-2026/blob/main/evaluation.py
3. Smedley D, et al. Next-generation diagnostics and disease-gene discovery with the Exomiser. Nature Protocols, vol. 10, 2004-2015 (2015). doi:10.1038/nprot.2015.124
4. Smedley D, et al. A whole-genome analysis framework for effective identification of pathogenic regulatory variants in Mendelian disease. American Journal of Human Genetics, vol. 99, 595-606 (2016). doi:10.1016/j.ajhg.2016.07.005 (Genomiser and ReMM)
5. Cooperstein IB, et al. An optimized variant prioritization process for rare disease diagnostics: recommendations for Exomiser and Genomiser. Genome Medicine, vol. 17, 127 (2025). doi:10.1186/s13073-025-01546-1
6. Sage Bionetworks. MVA Hackathon 2026 dataset card. https://huggingface.co/datasets/SageBio/mva-hackathon-2026-data
7. Xi AMC, et al. Clinical and data-driven optimization of Genomiser for rare disease patients: experience from the Hong Kong Genome Project. Briefings in Bioinformatics, vol. 26, bbaf475 (2025). doi:10.1093/bib/bbaf475
8. McLaren W, et al. The Ensembl Variant Effect Predictor. Genome Biology, vol. 17, 122 (2016). doi:10.1186/s13059-016-0974-4
9. Landrum MJ, et al. ClinVar: improvements to accessing data. Nucleic Acids Research, vol. 48, D835-D844 (2020). doi:10.1093/nar/gkz972
10. Gargano MA, et al. The Human Phenotype Ontology in 2024: phenotypes around the world. Nucleic Acids Research, vol. 52, D1333-D1346 (2024). doi:10.1093/nar/gkad1005
11. Bridges Y, et al. Towards a standard benchmark for phenotype-driven variant and gene prioritisation algorithms: PhEval. BMC Bioinformatics, vol. 26, 87 (2025). doi:10.1186/s12859-025-06105-4
