# Plan: Consortium Methods Documentation Kit & Formal Bibliography (`docs/methods/`)

- **Status:** Proposed durable plan (no implementation files created yet)
- **Branch:** `plan/methods-documentation-kit`
- **Target baseline release:** `6.0.0` (Schema `4.0.0`, `2026-12-16`) at build commit `47e1e92851401491c04513c580784c125c673e06` (pinned/tagged `v6.0.0` at `599b49cf558c934cb3b161b2300558b4fab01d78`)
- **Licensing:** All documentation, templates, and bibliography outputs under `docs/methods/` fall under [`LICENSE-DATA`](../LICENSE-DATA) (**CC0-1.0**); builder code under `scripts/` falls under [`LICENSE`](../LICENSE) (**MIT-0**).

---

## 1. Objective and Scope

Create a **consortium-style, provenance-locked, version-controlled reference methods kit** under `docs/methods/` for external manuscripts that cite or consume `enterovirus-genbank-curated` (not a standalone database paper).

Downstream epidemiology and virology papers consume different slices of this repository: metadata only, poliovirus classifications and VDPV emergence groups, Sabin-anchored serotype alignments, genus-wide unified alignments, the non-polio enterovirus comparator partition, or the browser explorer. The kit must therefore support both:

1. **Modular composition** — pick only the modules a paper actually uses and assemble them without repeated boilerplate or dropped caveats.
2. **Pre-composed full-stack ("Total") presets** — drop-in single-paragraph Main Methods and matched Supplemental Methods for papers using the full poliovirus or full enterovirus stack.
3. **Formal scholarly bibliography (`references.bib`) + cohort-scoped extraction** — a deterministic, deduplicated BibTeX bibliography covering every published paper, dissertation, and institutional report that informed curated assertions in `registry/decisions.tsv` and `registry/vdpv_lineage_groups.tsv`, plus a one-command extractor returning only the citations that touched a downstream study's filtered accessions.
4. **Full Human–AI Curation and Engineering Methods Flow (`M7`/`S7`) + Journal AI Disclosure** — an explicit methodological account of the 11-year human-led lineage (2015–2026) and 2026 human–LLM collaboration, distinct from a standalone drop-in publisher AI-disclosure block.

---

## 2. Non-Negotiable Architectural Boundaries

These mirror [`docs/pipeline.md`](pipeline.md) and [`tests/test_note_claims.py`](../tests/test_note_claims.py):

1. **Zero mutation to `src/` or `final/`.** `export/release.py`'s `code_digest()` hashes `src/**/*.py` to produce `code_sha256` in `final/audit/build_manifest.json`. The methods/bibliography builder lives under `scripts/` (`scripts/build_methods_docs.py`, matching `scripts/reconcile_vdpv_lineages.py` and `scripts/audit_note_claims.py`) so `test_release_integrity.py` stays green without forcing a data release rebuild.
2. **Offline, deterministic, timestamp-free routine builds.** `scripts/build_methods_docs.py --build` performs zero network calls, writes zero wall-clock timestamps, and regenerates `docs/methods/` byte-for-byte identically on repeated runs from committed repo artifacts, authored templates, and a committed literature metadata lockfile.
3. **One measured source for every number.** No authored template may hardcode a release version, date, row count, decline count, lineage count, decision count, or alignment width. Every dynamic figure is bound programmatically from `CITATION.cff`, `final/audit/build_manifest.json`, `final/canonical/sequence_metadata.tsv.gz`, `final/alignments/*.provenance.json`, and `registry/*`, eliminating hand-copied prose drift across releases.
4. **Fail closed on drift or unmapped inputs.** An unexpanded `{{token}}`, a missing alignment provenance key, an unrecognized scholarly identifier, or an unclassified new `evidence_reference` string in `registry/decisions.tsv` or `registry/vdpv_lineage_groups.tsv` aborts the build rather than silently dropping a citation or emitting a blank cell.
5. **Every check ships with a mutation that makes it fail.** `tests/test_methods_docs.py` verifies byte-parity, manifest hashes, BibTeX validity, and citation completeness, and includes monkeypatched mutation tests proving each gate fires.
6. **Zero new runtime dependencies.** `scripts/build_methods_docs.py` uses Python standard library modules only (`argparse`, `csv`, `gzip`, `hashlib`, `json`, `pathlib`, `re`, `unicodedata`, `urllib.request`, `xml.etree.ElementTree`), adding nothing to `pixi.toml` or `pyproject.toml`.

---

## 3. Editorial Standard, Voice, and Journal-Publishing Norms

### 3.1 Prose Archetype: Landau & Lifshitz, *Classical Mechanics*

- **Governing rule:** Neither a missing essential detail nor a single extra word.
- **Readability:** Methodologically complete, fluent prose that a second-year graduate student in epidemiology, virology, or computational biology can read straight through without consulting external manuals.
- **Explicit contrasts:**
  - *Not* telegraphic *Emerging Infectious Diseases* dispatch shorthand that omits parameters, reference accessions, or validity bounds.
  - *Not* sprawling 100-page supplemental narratives or defensive disclaimers.
  - *Not* personal-essay voice: individual rhetorical quirks from the maintainer's personal voice card are intentionally omitted so any external consortium author can adopt the prose verbatim. The epistemic core that overlaps with Landau & Lifshitz is retained: zero throat-clearing, zero sign-posting ("In this section we describe…"), zero generic filler ("robust framework", "expert-curated"), operational definitions and boundary conditions stated once in-line where each object is introduced, and consistent American spelling.

### 3.2 Epidemiology and Virology Journal Norms Built In

Target venues span both epidemiology/clinical infectious disease (*Lancet Infectious Diseases*, *Emerging Infectious Diseases*, *Clinical Infectious Diseases*, *Epidemics*) and molecular virology/viral evolution (*Virus Evolution*, *PLOS Pathogens*, *Journal of Virology*, *Nature Microbiology*, *PNAS*):

- **Pinning & analytic attrition:** Every main-text preset and modular assembly pairs the immutable dataset snapshot (release version, linked dataset commit, GenBank query date) with a bracketed **consuming-paper handoff slot** prompting citing authors to report their own filter predicate and analytic $n$.
- **Ascertainment & missingness honesty:** Distinguishes GenBank submission coverage from GPLN surveillance denominators; distinguishes deliberate declines from negative assertions; flags `collection_date_precision == 'range'` midpoints vs. bounds; flags incidental query-induced NPEV ascertainment.
- **ML target-leakage warning:** Explicitly states that `poliovirus_classification` is partly sequence-derived so downstream ML/classification papers do not introduce circularity.
- **Alignment coordinate-frame & gap semantics:** Separates Sabin-frame insertion clipping (`PV{1,2,3}_unified`) from insertion-preserving unified frames (`POLIO`/`NPEV`/`EV_unified`), and distinguishes `unsequenced_nt` (dropped $\ge 30$-codon N-runs) and `unplaced_nt` (gapped distal low-homology clusters) from biological deletions.
- **Human–AI workflow transparency:** Treats the 2015–2026 human-led to human–AI workflow as a first-class methods module (`M7`/`S7`) while providing a separate drop-in publisher AI disclosure block that cleanly separates upstream dataset curation from the citing manuscript's own analysis and writing.

### 3.3 Licensing, Restrictive-Journal Copyright, and Text-Similarity (COPE / iThenticate)

Because `docs/` is already dedicated under **CC0-1.0** ([`LICENSE-DATA`](../LICENSE-DATA)), two separate regimes apply and will be documented explicitly in `docs/methods/README.md`:

1. **Reuse rights.** The repository dedicates its original methods text under CC0-1.0. Identify separately licensed third-party material and check the journal’s author agreement for terms covering the submitted manuscript.
2. **Publication ethics.** Journal policies on verbatim reuse, attribution, and text similarity vary. Check the target journal’s instructions and disclose reused wording. The assembly guide will include the following recommendations.
   - Retain the versioned repository citation in Main Text (and, if reusing a preset verbatim, note in the cover letter that the dataset summary follows the repository's CC0-1.0 reference methods documentation).
   - Keep the built-in one-line provenance header in Supplemental Methods: *"Reproduced/adapted from the CC0-1.0 reference methods documentation of `enterovirus-genbank-curated` v{{release_version}} ({{dataset_commit}})."*

---

## 4. Target Directory Layout

When implemented, the repository gains the following files—strictly separating **authored/locked inputs** from **deterministically generated outputs**:

```text
scripts/
└── build_methods_docs.py                 # Offline deterministic builder + --fetch-literature + --assemble + --subset-bib + --check

tests/
└── test_methods_docs.py                  # Byte-parity, manifest, BibTeX, CLI, and mutation-tested gates

docs/methods/
├── sources/                              # INPUTS (authored or fetch-locked, version-controlled)
│   ├── snapshot.json                     # Dataset commit and release input hashes verified at Stage 0
│   ├── origin.md                         # Maintainer attribution, dates, and sources for historical claims
│   ├── citation_aliases.tsv              # Audited map of non-PMID references, URLs, dissertations, reports, & non-bib exclusions
│   ├── literature_metadata.json          # Committed offline scholarly metadata lockfile (populated by --fetch-literature)
│   └── templates/                        # Authored Landau & Lifshitz templates with {{token}} bindings (no hardcoded counts)
│       ├── README.md.tmpl
│       ├── presets/
│       │   ├── total-poliovirus.md.tmpl
│       │   └── total-enterovirus.md.tmpl
│       ├── main/
│       │   ├── M0-core-anchor.md.tmpl
│       │   ├── M1-polio-classification.md.tmpl
│       │   ├── M2-epi-date-scope.md.tmpl
│       │   ├── M3-vdpv-lineages.md.tmpl
│       │   ├── M4a-sabin-alignments.md.tmpl
│       │   ├── M4b-unified-alignments.md.tmpl
│       │   ├── M5-npev-comparator.md.tmpl
│       │   ├── M6-explorer.md.tmpl
│       │   ├── M7-ai-collaboration.md.tmpl
│       │   ├── handoff-template.md.tmpl
│       │   └── data-availability-and-ai-disclosure.md.tmpl
│       └── supplement/
│           ├── S0-source-carve-governance.md.tmpl
│           ├── S1-polio-classification.md.tmpl
│           ├── S2-epi-date-scope.md.tmpl
│           ├── S3-vdpv-lineages.md.tmpl
│           ├── S4a-sabin-alignments.md.tmpl
│           ├── S4b-unified-alignments.md.tmpl
│           ├── S5-npev-comparator.md.tmpl
│           ├── S6-explorer.md.tmpl
│           └── S7-human-ai-workflow.md.tmpl
│
├── README.md                             # GENERATED: Assembly guide, journal pairing map, CC0/COPE reuse note, CLI recipes
├── methods_manifest.json                 # GENERATED: Provenance lock (release_version, all input SHA-256s, all output SHA-256s)
├── references.bib                        # GENERATED: Formal, sorted, deduplicated BibTeX (PMID/PMC/DOI articles + dissertations + reports)
├── reference_map.tsv                     # GENERATED: Citekey <-> canonical ID <-> PMID/PMCID/DOI <-> active decision & lineage counts
├── presets/                              # GENERATED: Ready-to-use full-stack single-paragraph Main & concatenated Supplements
│   ├── total-poliovirus.md
│   ├── total-poliovirus-supplement.md
│   ├── total-enterovirus.md
│   └── total-enterovirus-supplement.md
├── main/                                 # GENERATED: Composable Main-Text inserts & standalone blocks
│   ├── M0-core-anchor.md
│   ├── M1-polio-classification.md
│   ├── M2-epi-date-scope.md
│   ├── M3-vdpv-lineages.md
│   ├── M4a-sabin-alignments.md
│   ├── M4b-unified-alignments.md
│   ├── M5-npev-comparator.md
│   ├── M6-explorer.md
│   ├── M7-ai-collaboration.md
│   ├── handoff-template.md
│   └── data-availability-and-ai-disclosure.md
└── supplement/                           # GENERATED: Paired Supplemental Methods + dynamically generated audit tables
    ├── S0-source-carve-governance.md
    ├── S1-polio-classification.md
    ├── S2-epi-date-scope.md
    ├── S3-vdpv-lineages.md
    ├── S4a-sabin-alignments.md
    ├── S4b-unified-alignments.md
    ├── S5-npev-comparator.md
    ├── S6-explorer.md
    ├── S7-human-ai-workflow.md
    └── tables.md                         # GENERATED directly from manifest/provenance/canonical data (Tables S1, S2, S3)
```

---

## 5. Module Specifications (`M0`–`M7`, `S0`–`S7`, Presets, Tables)

Each Main-Text composable insert (`M1`–`M6`) is authored in matching past-tense scientific register with zero restated version/query boilerplate so `M0` + any 2–3 inserts + `handoff-template` reads naturally as one ~150–210 word paragraph. `M7` is authored both as a standalone single-paragraph AI methods block (~120–160 words) and with a 1–2 sentence condensed hook inside the `Total` presets.

Treat all word budgets as provisional. Before finalizing them, render both Total prototypes with actual values, the snapshot link, all required caveats, and a representative completed handoff. Record word counts and check each against the module contracts. Adjust the budgets if essential qualifications would otherwise be lost.

### 5.1 Module Contracts

| Module | Use When Paper Relies On | Main-Text Scope & Budget | Supplemental (`S*`) Technical Scope (~250–450 words each) | Traveling Caveats (Must Never Be Omitted) |
|---|---|---|---|---|
| **M0 / S0** | *Mandatory anchor* for any use of the repo | ~55–70 words. Names `enterovirus-genbank-curated` v`{{release_version}}` (`{{release_date}}`, linked to `{{dataset_commit}}`), EV-C scope (nearly comprehensive for *Enterovirus C* by count with intensive human review of poliovirus records; incomplete outside EV-C), frozen NCBI GenBank Nucleotide query (`{{query_date}}`; `{{source_records}}` raw → `{{canonical_rows}}` curated: `{{vouched_rows}}` `vouched` poliovirus, `{{provisional_rows}}` `provisional` non-polio EV), deterministic rules (`{{rules_published}}` active rules) + append-only human curation ledger (`{{active_decisions}}` active assertions), field-level provenance, and decline-over-imputation semantics. | Query definition (`raw/genbank_query.md`), SHA-256 archive authentication (`raw/raw_manifest.json`), carve predicates & `R-MEMBERSHIP-AA-1` (<8% / ≥15% capsid AA p-distance; `{{membership_rescue_rows}}` rescued; 2 undecided patent records `E00765.1`, `E01571.1`), `{{excluded_total}}` exclusions (`{{excluded_non_ev}}` non-EV + `{{excluded_ledger}}` ledger-excluded), normalized `final/source/` relational layer (noting Biopython structured-comment parse loss on 5 records), `curation_queue.tsv` (`{{declined_cells}}` declined cells across `{{queue_groups}}` groups), and reproducibility boundary (deterministic metadata/source builds; carried verified 5.5.0 alignment files and `source/genbank_source.duckdb` tracked in `final/audit/release_file_manifest.tsv`, 70 files; legacy `sequence_evidence.tsv.gz` retired in 6.0.0). | GenBank is a convenience deposit corpus, not a surveillance denominator; coverage outside EV-C is incomplete; `curation_status` reflects review depth; blanks represent non-determinations, never imputed defaults. |
| **M1 / S1** | Poliovirus serotype, GPLN lineage class, or construct filtering | ~45–60 words. Typing (`PV1`–`PV3` via organism/definition metadata plus capsid-AA serotype band; `{{polio_untyped_rows}}` short/crossover fragments left blank); split classification authority (GPLN nucleotide divergence vs. Sabin 1–3 `AY184219`/`AY184220`/`AY184221` for `Sabin-like`/`VDPV`/`wild`; deposit metadata and cited literature for `cVDPV`/`iVDPV`/`Sabin`/`nOPV`/lab classes); `engineered_or_construct` (`{{engineered_true_rows}}` TRUE). | `R-TYPE-2` 1.1.0 (`<8.0%` capsid AA p-distance over `≥50` codons), `R-CLASS-2` (VP1-first, P1-capsid fallback; `≥50` nt floor; chunked-homogeneity 150-nt indel guard; `<1.0%` PV1/PV3 & `<0.6%` PV2 Sabin-like; `≥15.0%` wild), reference-title text fallback & unanimous measured-sibling isolate linkage, `{{declined_classification}}` declined classifications, `R-CONSTRUCT-2` operational definition (assembled non-natural genotypes vs. natural patent re-deposits), `input_dependencies` in `final/dictionaries/canonical_data_dictionary.tsv` (replacing retired `ml_utility`/`ml_leakage_risk`), and audit pointers (`classification_divergence.tsv.gz`, `decisions.tsv`). | `poliovirus_classification` is partly sequence-derived (**ML target-leakage warning**, measured via `input_dependencies`); epidemiological refinements (`cVDPV`/`iVDPV`) depend on published or deposited context, so unpublished transmission may remain `VDPV`. |
| **M2 / S2** | Collection dates, geography, surveillance stream, origin, specimen, or `sequence_scope` | ~40–55 words. ISO 8601 `collection_date` coupled to `collection_date_precision` (`day`, `month`, `year`, `range`, `NA`), Direct Submission year ceiling & GPEI identifier recovery, non-imputed `sample_origin`/`surveillance_stream`/`specimen_type`, and annotation-derived `sequence_scope`. | `R-DATE-2` 1.1.0 & `R-DATE-PRECISION-2` (`{{dates_na}}` blank/`NA` via `row_counts.missing_collection_dates` under enforced `blank iff NA` invariant; `{{dates_range}}` interval rows storing floor-of-mean midpoint in `collection_date` and exact bounds in `collection_year_earliest`/`latest`; Gregorian calendar validation and precision-preserving `collection_date_curated` overrides, 5 records corrected at source-supported precision in 6.0.0; 21 GPEI identifier conventions), `country`/`admin1`/`locality` non-duplication basis, exact decline counts (`{{declined_specimen}}` specimen, `{{declined_stream}}` stream, `{{declined_origin}}` origin; rejection of `default_stool`), and `R-SCOPE-2` 7-branch annotation precedence (poliovirus only; `not_applicable` outside poliovirus). | Molecular-clock analyses must use `collection_year_earliest`/`latest` (or exclude `range` rows) rather than midpoint values; `sequence_scope` reflects deposit *annotation*, not alignment coverage (use `.coverage.tsv.gz` for coverage filters). |
| **M3 / S3** | VDPV emergence groups, longitudinal iVDPV patients, or replicate/clone deduplication | ~50–65 words. `vdpv_lineage_group` and `vdpv_lineage_group_status` across all `{{vdpv_reconciled_rows}}` clean non-engineered VDPV records (`{{vdpv_resolved_rows}}` [{{vdpv_resolved_pct}}%] resolved into `{{vdpv_groups}}` active groups: `{{vdpv_grouped_rows}}` `grouped`, `{{vdpv_singleton_rows}}` `singleton`; `{{vdpv_unresolved_rows}}` `unresolved`), preserving GPLN emergence codes where published, audited offline across 12 Sabin-rooted ML trees, with deterministic replicate/clone grouping (`{{replicate_rows}}` records in `{{replicate_groups}}` groups). | `R-LINEAGE-1` / `R-LINEAGE-STATUS-1` unified post-pass (`{{vdpv_direct_rows}}` direct ledger rows + `{{vdpv_sibling_rows}}` unanimous same-isolate non-VP1 siblings from `≥250` nt VP1 donors), 12-tree offline `IQ-TREE2` (`GTR+G4`, 1,000 SH-aLRT; +1,000 UFBoot on PV1 primary VP1 and PV3; seed 42) 4-alignment reconciliation protocol per serotype (primary VP1 `≥250` nt, gatekeeper-masked VP1 [PV1: 99, 106, 134; PV2: 143; PV3: 6, 54], 3rd-codon-position VP1, P1 capsid `≥1,500` nt; 30-nt primer-end masks on 4 untrimmed CODEHOP partial VP1s), breakdown of the `{{vdpv_unresolved_rows}}` `unresolved` records (5 non-VP1 3D recombination risk, 3 unlinked non-VP1, 1 deposit discrepancy `KX162715`), and `specimen_replicate_group` (`TECH-*`/`REP-*`, `CLONE-*`, `ISO-*` with `≤2` nt complete-linkage VP1 guard). | `singleton` reflects GenBank release cardinality, not single-case epidemiology; offline phylogenetic verification outputs are version-locked in `registry/`; 5 non-VP1 3D fragments are intentionally left `unresolved` for recombination safety. |
| **M4a / S4a** | Sabin-anchored per-serotype alignments (`PV1`/`PV2`/`PV3_unified`) & region coordinates | ~45–60 words. Per-serotype whole-genome MSAs (`PV1`: `{{pv1_rows}}` × `{{pv1_width}}` nt; `PV2`: `{{pv2_rows}}` × `{{pv2_width}}` nt; `PV3`: `{{pv3_rows}}` × `{{pv3_width}}` nt) in exact Sabin 1–3 genome coordinates (`AY184219`–`AY184221`): structural 5'/3'NCR alignment via Infernal `cmalign` v`{{infernal_version}}` + pairwise codon-aware translate–align–backtranslate (TAB) CDS projection + mature-peptide map (`reference_region_coordinates.tsv`). | Sabin-anchored (`cmbuild --hand`) covariance models retaining match columns (`#=GC RF` = Sabin genome), TAB pairwise protein-to-codon projection with frameshift re-phasing and dual do-no-harm guards (`+2.0` pp nucleotide, `30.0` pp amino-acid), `reference_region_coordinates.tsv` (5'UTR, 12 mature peptides with `3D` extending through stop codon, 3'UTR), and measured clipping cost (`7,245` nt across `118` full-length PV1 rows, ~0.1% of placed bases). | **Insertions relative to Sabin are clipped by construction**—suited to coordinate-indexed site/reversion inference, not indel discovery (use `M4b`); `{{polio_untyped_rows}}` untyped `PV?` records are absent. |
| **M4b / S4b** | Unified insertion-preserving alignments (`POLIO`/`NPEV`/`EV_unified`) | ~50–65 words. Three stitched whole-genome MSAs (`POLIO_unified`: `{{polio_aln_rows}}` × `{{polio_aln_width}}` nt; `NPEV_unified`: `{{npev_aln_rows}}` × `{{npev_aln_width}}` nt; `EV_unified`: `{{ev_aln_rows}}` × `{{ev_aln_width}}` nt): structural `cmalign` v`{{infernal_version}}` 5'/3'NCRs stitched to codon-aware `MAFFT` v`{{mafft_version}}` backtranslated CDS, with automated ORF/padding/placement hygiene tracked in per-record `.coverage.tsv.gz`. | Three-block stitching, homology-guided 6-frame ORF segmentation (`6`-mer protein / `12`-mer 5'NCR pools), 5'UTR/capsid boundary cutting, non-coding 5'NCR routing, 4 temporary RefSeq rhinovirus clade exemplars (`NC_001490.1`, `NC_001617.1`, `NC_038311.1`, `NC_038312.1`) removed before backtranslation, pinned MAFFT penalties (`--op 4.5`/`6.0`, `--ep 0.5`, `--lop -24.0`, `8` threads), removal of `≥30`-codon all-N padding (`unsequenced_nt`: `{{ev_unseq_nt}}` nt in EV) and gapping of distal low-homology flung clusters (`unplaced_nt`: `{{ev_flung_codons}}` codons in EV), `evgc alignment-verify`, and the carried-alignment disclosure (6.0.0 carries forward the verified 5.5.0 alignment files built with the historical `--add` backbone / `--addfragments` addon split recorded in `.coverage.tsv.gz`, while retiring `sequence_evidence.tsv.gz` and the `backbone`/`addon` heuristic so future from-scratch `evgc alignment-build` runs route all coding sequences through the unified `--add` pass). | Alignment columns are not reference genome coordinates; distinguish `unsequenced_nt` and `unplaced_nt` (in `.coverage.tsv.gz`) from biological deletions; future from-scratch alignment builds use the unified `--add` pass rather than reproducing the carried 5.5.0 tier split. |
| **M5 / S5** | Non-polio enterovirus partition (`14,216` `provisional` rows) | ~35–50 words. Defines the `{{provisional_rows}}` `non_polio_enterovirus` records across EV-A/B/C/D, CVA/CVB, echoviruses, and RV-A/B/C (`R-TYPE-2` metadata typing; `{{npev_untyped_rows}}` untyped) explicitly as an unvouched comparator panel captured incidentally by NCBI's poliovirus query expansion. | Explains NCBI query translation (`"Enterovirus C"[Organism]` + `"polio"` all-fields terms), taxonomic enrichment (heavy *Enterovirus C* and polio-co-mentioned surveillance/recombination bias), `provisional` status and Schema 4.0.0 harmonized missingness (`sequence_scope = not_applicable`, blank `sample_origin` and `surveillance_stream` when undetermined, no vouched literature/visual review), and pending sequence-based NPEV typing panel. | **Not a representative or comprehensive GenBank NPEV sample** (coverage outside EV-C is incomplete); unsuitable for unbiased NPEV prevalence or global diversity claims. |
| **M6 / S6** | Interactive web explorer (`site/`) if cited for visual QC or interactive browsing | ~30–40 words. Notes the static read-only browser explorer over `final/` providing linked divergence, MDS, neighbor-joining, and alignment views with shareable URL-hash state. | Six linked views (synonymous vs. non-synonymous per-codon divergence, masked Hamming nucleotide & protein classical MDS with square-root transform, deterministic neighbor-joining over up to `2,500` mutually comparable overlap-degree-ordered tips, sampled alignment raster + complete column coverage track), read-only invariant (fixes occur upstream only), and NPEV union-coverage consensus indel-inflation caveat. | Exploratory/QC instrument only; divergence axes are uncorrected per-codon counts (**not `dN/dS`**); NPEV consensus is a coverage union, inflating apparent indels on fragments. |
| **M7 / S7** | Human–AI curation & engineering methodology (standalone paragraph or full-stack supplement) | ~120–160 words (standalone) + 1–2 sentence hook in `Total` presets. Traces the 11-year human-led origin (2015–2026) into the 2026 human–LLM collaboration; specifies exact authority split (human: definitions, GPLN priors, precedence, visual outlier review, scientific sign-off; LLM agents: pipeline code, corpus-wide diagnostics, candidate literature triage, contract tests) and build-time determinism (zero LLM execution at build time). | Use [`docs/history.md`](history.md) and cited commits for the 2026 workflow. Attribute earlier events to the maintainer in `sources/origin.md`, distinguishing recollection from contemporaneous evidence. Omit unconfirmed details from all rendered modules and presets. Claims to verify include (1) 2015 manual GenBank poliovirus curation motivated by convergent-evolution / directional `dN/dS` separation of `iVDPV` vs. `cVDPV` (presented 2017 to the GPEI Cessation Risk Task Team [CRTT], Mike Famulare, Institute for Disease Modeling [IDM]), paused by GenBank metadata incompleteness; (2) 2026 revival extending the 2015 template across 11 years of deposits via agentic AI (Anthropic Claude Opus/Sonnet/Haiku plus cross-provider review); (3) explicit authority matrix; (4) concrete AI failure modes encountered and mitigated (wrong-model fit on `sequence_scope`, coarsening framed as conservative, self-certifying checks, threshold overfitting) via independent multi-agent adversarial review, mutation-tested contracts, sandboxed read isolation from `final/`, and visual falsification on the explorer. | Zero LLMs run during `evgc build-metadata` or `evgc alignment-build`; AI collaboration occurs strictly upstream of committed `registry/` artifacts and code, with every determination auditable per cell. |

### 5.2 Presets, Handoff, Disclosures, and Generated Tables

- **`presets/total-poliovirus.md` (~175–210 words):** Cohesive single-paragraph Main Methods fusing `M0 + M1 + M2 + M3 + M4a` (with an inline `[or M4b]` swap note for insertion-preserving `POLIO_unified`), condensed `M7` epistemic hook, and the bracketed analytic-subset handoff.
- **`presets/total-enterovirus.md` (~180–215 words):** Cohesive single-paragraph Main Methods fusing `M0 + M1 (brief) + M2 (brief) + M4b + M5`, condensed `M7` hook, and analytic-subset handoff.
- **`presets/total-poliovirus-supplement.md` & `total-enterovirus-supplement.md`:** Automatically assembled full Supplemental Methods packages (CC0-1.0 provenance header + `S0–S4a/b` + `S7` [+ `S5` for EV] + relevant generated tables from `tables.md`).
- **`main/handoff-template.md`:** Standardized 1–2 sentence analytic subsetting template (`virus_group`, `engineered_or_construct`, `sequence_scope`, date/coverage bounds, replicate deduplication, resulting $n$).
- **`main/data-availability-and-ai-disclosure.md`:** Two copy-pasteable blocks:
  1. **Data Availability & Attribution:** Commit permalink (`{{dataset_commit}}`), pinned `v{{release_version}}` (`{{release_date}}`), CC0-1.0 data / MIT-0 code, NCBI GenBank attribution, and primary-literature provenance via `registry/decisions.tsv` + `docs/methods/references.bib` (`--subset-bib`).
  2. **Journal Boilerplate AI Disclosure:** Publisher-ready 2–4 sentence block cleanly separating upstream dataset curation (human-directed AI collaboration, deterministic at build time, citing `S7`/`docs/history.md`) from `[placeholder: manuscript-specific AI disclosure]`.
- **`supplement/tables.md` (100% programmatically generated):**
  - **Table S1:** Snapshot disposition (`25,727` → `24,305`), partition/status totals, and per-column coverage (`source`, `filled`, `blank`, `declined`) directly from `build_manifest.json`.
  - **Table S2:** Poliovirus classification thresholds, observed class counts (from `sequence_metadata.tsv.gz`), VDPV 12-tree reconciliation protocol & action breakdown (from `vdpv_lineage_reconciliation.tsv`), gatekeeper codons, and replicate-group counts.
  - **Table S3:** Reference alignments (`PV1`, `PV2`, `PV3`, `POLIO`, `NPEV`, `EV`), stack type, row counts, total & block widths (`5ncr`/`cds`/`3ncr`), `unsequenced_nt`/`unplaced_nt`, reference/clipping behavior, and pinned tool versions (`registry/toolchain.json`).

---

## 6. Formal BibTeX (`references.bib`) and Citation Resolution Specification

### 6.1 Audited Citation Inventory (Release `6.0.0` Baseline)

A live audit of active rows in `registry/decisions.tsv` (`7,650` active rows; `422` distinct non-empty `evidence_reference` strings, reflecting 3 new precision-preserving date overrides in 6.0.0) and `registry/vdpv_lineage_groups.tsv` (`357` active groups; `221` distinct `key_evidence_references` strings) establishes the exact corpus to resolve:

1. **Explicit numeric PMIDs:** `140` unique `PMID:` identifiers in `evidence_reference` / `key_evidence_references`, plus `1` PubMed URL (`http://www.ncbi.nlm.nih.gov/pubmed/11991962`) — driving `4,622` active decisions (`60.4%`). *(Stage 1 will also inspect the `4` PMIDs currently appearing only inside `decisions.tsv`'s `reason` column to verify whether each belongs in `citation_aliases.tsv` or is purely contextual.)*
2. **PMCIDs (deduplicated to PMID):** `48` unique `PMC` identifiers, including `4` PMC-only strings without a co-occurring PMID (`PMC2284416`, `PMC2655595`, `PMC8659190`, `PMC10078846`). During `--fetch-literature`, every PMCID is mapped via the NCBI PMC ID Converter API so papers cited by PMCID and PMID merge into **one** canonical BibTeX entry.
3. **Explicit DOIs:** `2` DOIs (`10.1056/NEJMoa1008677`, `10.1128/mbio.00669-26`). Any DOI that resolves to an indexed PMID merges into that PMID's canonical entry (preserving both `pmid` and `doi` fields); DOIs without a PMID remain DOI-keyed `@article` entries via Crossref metadata.
4. **Dissertations (`@phdthesis`):** `Vollnberg 2008 dissertation (RKI)` (`16` active decisions) — resolved with full bibliographic metadata (author, title, university/RKI, year, URL/handle if indexed) in `literature_metadata.json` and mapped in `citation_aliases.tsv`.
5. **Named published works cited without numeric IDs (enumerated in `citation_aliases.tsv`):**
   - `MMWR:mm6025a3` (resolve to PMID / MMWR `@article`)
   - *"Twenty-eight years of poliovirus replication in an immunodeficient individual: impact on the global polio eradication initiative"* (Dunn et al. 2015, *PLOS Pathogens*; resolve PMID)
   - *"Detection of unidentified polio sequences isolated from stool specimens of patients of acute flaccid paralysis (AFP) from 2019 to 2022 in Uganda"* (verify publication status via `final/source/normalized_tsv/references.tsv.gz` + PubMed)
   - `Siqueira et al. (2017)` (`MG571844–46`; resolve PMID via GenBank `references.tsv.gz` / PubMed)
   - `Cameroon EV-C 5'UTR-VP4 surveillance (PMID Sadeuh-Mba)` & sibling Cameroon rows (verify exact PMID via GenBank `references.tsv.gz`)
   - *"A Sabin 3-derived poliovirus recombinant … homologous with indigenous human enterovirus"* (`CAM2083`; verify exact PMID via GenBank `references.tsv.gz`)
   - `WHO 43rd Polio IHR Emergency Committee statement (Nov 2025)` (`@techreport` / `@misc`).
6. **Non-bibliography source classes (explicitly classified in `citation_aliases.tsv` / pattern rules so zero strings go unaccounted for):**
   - `genbank_record` (GenBank accessions, source notes, unpublished RKI Berlin / China CDC submissions)
   - `patent` (patent filings such as `KR1020170012566-A`, `JP2017519506-A`, `WO2013095119`, `JP2005224237-A`, `JP2018514566-A`, `JP 1986074585-A`, `WO2009114693` — tracked by pattern in `citation_aliases.tsv` and summarized in `reference_map.tsv` / `README`, excluded from scholarly `references.bib` by default unless promoted)
   - `internal_audit` (`releases/2.4.1/...`, `c1_construct_reference_resolution.md`, `docs/engineered-full-population-readjudication.md`, `legacy WPV1 reconciliation (D4)`, `origin_unknown review pass`, direct alignment measurements, curator notes).

### 6.2 Stable BibTeX Citekeys

Persist the assigned `citekey` and identifier aliases for each work in `literature_metadata.json`. On refresh, match existing identifiers first. Preserve the key when a DOI-only work gains a PMID or author metadata changes. Reserve previous keys, including retired keys. If identifiers connect two existing entries, require a reviewed merge and retain the old key mapping. Apply the naming rules below only to new works.

Every citekey must match `^[A-Za-z][A-Za-z0-9_-]*$` (strict ASCII, zero slashes, colons, dots, spaces, or diacritics; first-author surname ASCII-transliterated and CamelCased):

1. **Papers with a PMID** *(including PMCID- and DOI-linked articles indexed in PubMed)*:
   `<FirstAuthorSurname><Year>_PMID<pmid>` (e.g., `Burns2013_PMID23408630`). Check uniqueness across all entry types.
2. **Papers with a DOI and no PMID** *(e.g., recent 2026 articles not yet assigned a PMID)*:
   `<FirstAuthorSurname><Year>_<AbbrevDOI>`, where `<AbbrevDOI>` strips the `10.<registrant>/` prefix and all non-alphanumeric characters (e.g., `10.1128/mbio.00669-26` → `Dote2026_mbio0066926`). If the sanitized DOI suffix is empty, longer than 20 characters, purely numeric-opaque, or collides, fall back to deterministic `<FirstAuthorSurname><Year>a`, `<FirstAuthorSurname><Year>b`, … ordered by normalized DOI string among new works, skipping reserved keys.
3. **Dissertations (`@phdthesis`) and non-PMID/non-DOI institutional reports (`@techreport` / `@misc`):**
   `<AuthorOrOrg><Year>_<ShortSlug>` (e.g., `Vollnberg2008_RKI`, `WHO2025_IHR43`), with deterministic `a`/`b` suffix on any collision, skipping reserved keys.

### 6.3 BibTeX Formatting & Determinism

- Entries sorted lexicographically by `citekey`.
- Fixed field order per entry type (`author`, `title`, `journal`/`school`/`institution`, `year`, `volume`, `number`, `pages`, `doi`, `pmid`, `pmcid`, `url`, `note`).
- Standard LaTeX escaping (`&`, `%`, `_`, `#`, Unicode accents) and brace-protection for case-sensitive virology acronyms/proper nouns (`{VDPV}`, `{cVDPV}`, `{cVDPV2}`, `{iVDPV}`, `{WPV}`, `{WPV1}`, `{OPV}`, `{bOPV}`, `{mOPV2}`, `{nOPV2}`, `{IPV}`, `{VP1}`, `{P1}`, `{Sabin}`, `{GPLN}`, `{WHO}`, `{AFP}`, `{RNA}`, `{DNA}`, `{PCR}`, `{EV-C}`).
- Generated `docs/methods/reference_map.tsv` records: `citekey`, `entry_type`, `canonical_id`, `pmid`, `pmcid`, `doi`, `year`, `first_author`, `n_active_decisions`, `n_lineage_groups`, `n_canonical_accessions`.

---

## 7. Deterministic Builder Specification (`scripts/build_methods_docs.py`)

### 7.1 CLI Subcommands

```bash
# 1. Explicit network refresh of scholarly metadata (NEVER run by --build or pytest)
python scripts/build_methods_docs.py --fetch-literature [--email EMAIL]

# 2. Offline deterministic build of all files under docs/methods/
python scripts/build_methods_docs.py --build [--output-dir docs/methods]

# 3. Byte-for-byte staleness verification against committed docs/methods/
python scripts/build_methods_docs.py --check

# 4. Consortium custom-slice assembler (outputs one stitched main or supplement document)
python scripts/build_methods_docs.py --assemble M0 M1 M3 M4a --tier main [--out FILE]
python scripts/build_methods_docs.py --assemble S0 S1 S3 S4a S7 --tier supplement [--with-tables] [--out FILE]
# Main assemblies always include the handoff once.

# 5. Cohort-scoped BibTeX extractor (returns only papers informing a study's filtered accessions)
python scripts/build_methods_docs.py --subset-bib accessions.txt --out subset.bib [--summary-tsv subset_refs.tsv]
```

### 7.2 Authoritative Data Bindings

Every template token resolves deterministically from committed repository files:

| Authoritative Source File | Bound Metrics / Values |
|---|---|
| `CITATION.cff` | `release_version`, `release_date`, citation title, author, license (`CC0-1.0`) |
| `raw/genbank_query.md` | `query_date` from the unique `Date run` line, normalized to ISO 8601. Fail on missing, malformed, or ambiguous dates. |
| `docs/methods/sources/snapshot.json` | `dataset_commit` (full SHA of the data snapshot). Verify release input hashes offline and require matching versions in `CITATION.cff` and the build manifest. Never derive the pin from the builder’s current HEAD. |
| `docs/history.md` and `docs/methods/sources/origin.md` | Evidence for M7/S7 and condensed history in presets. Record sources and attribution for each historical claim. |
| `final/audit/build_manifest.json` | `source_records`, `canonical_rows`, `vouched_records`, `provisional_records`, `excluded_as_non_enterovirus`, `excluded_by_ledger`, `included_by_membership_rescue`, `provenance_rows`, `rules_published`, `decision_applications`, `curation_queue_records`, `curation_queue_groups`, `missing_collection_dates`, `vdpv_lineage_grouped` / `vdpv_lineage_singleton` / `vdpv_lineage_unresolved` / `vdpv_lineage_not_applicable`, `code_sha256`, input hashes |
| `final/canonical/sequence_metadata.tsv.gz` | `engineered_true_rows`, per-class `poliovirus_classification` counts, `polio_untyped_rows` (`virus_group == poliovirus` & blank `virus_type`), `npev_untyped_rows`, `collection_date_precision` distribution including `dates_range` (count rows with precision `range`) |
| `final/alignments/*.provenance.json` | Per-artifact `rows`, `width_nt`, `block_widths` (`5ncr`/`cds`/`3ncr`), `blocks_present`, `stack`, `threads`, `unsequenced_nt_dropped`, `flung_clusters_gapped.codons`, `tool_identity`, artifact SHA-256s |
| `registry/decisions.tsv` | Total rows, `active` / `retired` / `superseded` counts, `vdpv_direct_rows`, active citation links |
| `registry/vdpv_lineage_groups.tsv` & `vdpv_lineage_reconciliation.tsv` | `vdpv_groups` (active), `vdpv_reconciled_rows`, `reconciliation_action` breakdown, `replicate_rows`, `replicate_groups`, lineage citation links |
| `registry/rules.json` & `registry/toolchain.json` | 17 active deterministic rules (`rules.json`), exact pinned `mafft` and `infernal` versions |
| `docs/methods/sources/literature_metadata.json` & `citation_aliases.tsv` | `bib_entry_count`, `bib_article_count`, `bib_dissertation_count`, `bib_report_count`, `active_decisions_with_bib_ref`, rendered `references.bib` and `reference_map.tsv` |

### 7.3 Provenance Stamp (`docs/methods/methods_manifest.json`)

Contains zero timestamps. Records:
- `release_version`, `release_date`, `schema_version`, `dataset_commit`, `query_date`
- `builder_sha256` (`scripts/build_methods_docs.py`)
- `inputs`: SHA-256 of `snapshot.json`, `raw/genbank_query.md`, `docs/history.md`, `origin.md`, `CITATION.cff`, `build_manifest.json`, `sequence_metadata.tsv.gz`, all 6 alignment `.provenance.json` files, `decisions.tsv`, `rules.json`, `toolchain.json`, `vdpv_lineage_groups.tsv`, `vdpv_lineage_reconciliation.tsv`, `citation_aliases.tsv`, `literature_metadata.json`, and every template file under `docs/methods/sources/templates/`
- `outputs`: SHA-256 of every generated file under `docs/methods/` (excluding `methods_manifest.json` itself).

### 7.4 `--subset-bib` Join Semantics

Accept one accession or accession.version per line, TSV/CSV with an `accession` or `version` column, or FASTA headers (first token after `>`). Resolve each input against the pinned canonical table. Validate any supplied version before reducing to the base accession. Reject unknown accessions, version mismatches, and conflicting columns with the offending input locations. Deduplicate valid records.

For each canonical record, take the union of two independent paths:

1. Match `registry/decisions.tsv` on `accession` and `status == active`. Report decisions without an accession separately in the inventory. Never infer a cohort match from free text or `subject_key`.
2. For every assigned canonical `vdpv_lineage_group`, look up exactly one active `registry/vdpv_lineage_groups.tsv` row by `lineage_group_id` and include its `key_evidence_references`, even when there is no direct decision. Fail on missing or ambiguous assigned groups. Unresolved and inapplicable records retain any direct citations.

Deduplicate by canonical work, sort by locked citekey, and count distinct accessions per work. The optional summary TSV distinguishes direct, inherited, and overlapping support. A known record with no scholarly evidence returns an empty bibliography successfully.

---

## 8. Verification and Mutation-Testing Plan (`tests/test_methods_docs.py`)

All tests run offline via `pixi run -e align pytest`:

1. **Byte-for-byte reproducibility:** Run `build_methods_docs.build_all()` into `tmp_path` and assert the exact generated file set and byte-for-byte equality with committed outputs under `docs/methods/`, excluding authored `sources/`.
2. **Manifest hash closure:** Recompute every declared input and output SHA-256 in `docs/methods/methods_manifest.json` and confirm exact bidirectional file coverage under `docs/methods/`.
3. **Complete scholarly citation closure:** Scan live active `registry/decisions.tsv` and `registry/vdpv_lineage_groups.tsv`; assert zero unclassified `evidence_reference` strings and 100% presence of every mapped scholarly identifier in `references.bib` and `reference_map.tsv`.
4. **BibTeX structural & citekey invariants:** Verify every citekey matches `^[A-Za-z][A-Za-z0-9_-]*$`, uniqueness, lexicographic sort, balanced braces, mandatory fields per entry type (`@article`, `@phdthesis`, `@techreport`/`@misc`), and zero duplicate PMIDs or DOIs.
5. **Template hygiene:** Scan every rendered markdown file for residual `{{`, `}}`, `TODO`, or `TBD` tokens.
6. **CLI functional tests:** Exercise `--assemble` (both `main` and `supplement` tiers, including `--with-tables`), `--subset-bib` (tested on a VDPV accession, a `Vollnberg 2008` dissertation accession, a multi-PMID accession, and an accession with zero literature decisions), and `--check`.
   - **Inheritance regression:** Verified on 6.0.0 at Stage 0 (2,743 resolved records include 249 without direct lineage assignments). Assert that `AJ783722.1` alone returns PMID `15996707` through `PV1-ZAF-2001-2` despite having no direct decision. Test duplicate input and a work reached through both paths for single counting.
7. **Mutation tests (proving every gate fails loudly):**
   - Inject an unmapped PMID into the citation scanner → builder raises / exits non-zero.
   - Inject an unclassified free-text string into `evidence_reference` → builder fails closed.
   - Inject an unknown `{{bogus_token}}` into a template → builder fails closed.
   - Mutate one rendered file in `tmp_path` → `--check` exits non-zero.
   - Remove a required provenance key, alter a pinned input, or supply a conflicting release version → build fails even after regenerating output hashes.
   - Duplicate a PMID, PMCID, or normalized DOI across works → reject the lockfile. Simulate a DOI gaining a PMID and a new key collision → existing citekeys must remain unchanged.
   - Remove the inherited citation from the fixture result or misroute its group → the independent expected PMID assertion fails.
   - Supply an unknown accession or a stale version → extraction fails before writing a partial bibliography.
   - Leave an obsolete output or delete an expected file → `--check` rejects the file set. Compare generated paths separately from authored `sources/` inputs.
8. **Repository regression suite:** Run full `pixi run -e align pytest` and `pixi run -e align evgc validate-contracts` to verify `src/`, `final/`, `test_release_integrity.py`, and `test_module_boundaries.py` are completely unaffected.

---

## 9. Staged Implementation Roadmap

| Stage | Deliverable | Exit Gate |
|---|---|---|
| **Stage 0 — Evidence and interface contracts** | Verify the baseline commit and record its release input hashes in `sources/snapshot.json`. Map each dynamic token to a source field or derivation, document the §7.4 join and error cases, and record historical sources in `sources/origin.md`. | Before the citation audit, reconcile the release and query dates, reproduce the baseline inheritance counts and fixture in §8, and confirm every planned historical claim has evidence, explicit maintainer attribution, or a recorded omission. |
| **Stage 1 — Citation Audit & Lockfile** | Audit all 422 `decisions.tsv` + 221 `vdpv_lineage_groups.tsv` reference strings (plus the 4 `reason`-only PMIDs); author `citation_aliases.tsv`; implement `--fetch-literature` in `scripts/build_methods_docs.py`; fetch, deduplicate, and verify `literature_metadata.json` (including `Vollnberg 2008` dissertation, MMWR, named papers, and DOIs). | 100% of active reference strings classified; zero duplicate PMID/PMC/DOI entries; all citekeys valid and collision-free. |
| **Stage 2 — Deterministic Builder & Tables** | Implement `--build`, `--check`, `--assemble`, `--subset-bib`, dynamic token extraction, `references.bib` & `reference_map.tsv` renderers, Tables S1–S3 generator, and `methods_manifest.json`. | Offline rebuild into `tmp_path` is byte-identical across repeated runs with zero network access. |
| **Stage 3 — Landau & Lifshitz Templates** | Author `README.md.tmpl`, `M0`–`M7`, `S0`–`S7`, `presets/total-{poliovirus,enterovirus}.md.tmpl`, `handoff-template.md.tmpl`, and `data-availability-and-ai-disclosure.md.tmpl`; audit every sentence for tight prose, zero missing essential details, exact traveling caveats, and factual accuracy against `final/`, `registry/`, `docs/history.md`, and the 2015–2026 origin record. | Both rendered prototypes pass the caveat and length review in §5. Every dynamic number bound via `{{token}}`; independent claim-and-conciseness review passes. |
| **Stage 4 — Full Build, Tests & Root Pointer** | Run `--build` to generate `docs/methods/`; implement `tests/test_methods_docs.py` (including mutation tests); add a concise 2-line pointer in root `README.md` to `docs/methods/README.md`. | Full `pixi run -e align pytest` and `pixi run -e align evgc validate-contracts` pass cleanly. |
| **Stage 5 — Maintainer Review & Merge** | Review rendered presets (`total-poliovirus.md`, `total-enterovirus.md`), `M7`/`S7` 2015–2026 history, sample `--assemble` and `--subset-bib` outputs, and `references.bib` spot checks with Mike; merge branch to `main`. | Maintainer sign-off; clean PR merge. |

---

## 10. Minor Edge Cases to Settle During Stage 1 / Stage 4

1. **Patent citations (`KR1020170012566-A`, `WO2013095119`, etc.):** Planned default is to classify them explicitly as `patent` in `citation_aliases.tsv` and exclude them from scholarly `references.bib` (since GenBank `PAT` deposits carry them natively), while keeping them queryable in `registry/decisions.tsv`. Easy to switch to `@misc` BibTeX entries in Stage 1 if preferred.
2. **Four PMIDs appearing only in `decisions.tsv`'s `reason` text:** Stage 1 will inspect all four and determine whether each is load-bearing (mapped via `citation_aliases.tsv`) or incidental background context.
3. **Root `README.md` pointer:** Planned default in Stage 4 is to add a 2-line *"Describing this dataset in manuscripts"* link to `docs/methods/README.md` under Licensing and citation.
