# Plan: Two-Scale Consortium Methods Packet & Formal Bibliography (`docs/methods/`)

- **Status:** Proposed durable plan (no implementation files created yet)
- **Branch:** `plan/methods-documentation-kit`
- **Target baseline release:** `6.0.0` (Schema `4.0.0`, `2026-12-16`) at build commit `47e1e92851401491c04513c580784c125c673e06` (pinned/tagged `v6.0.0` at `599b49cf558c934cb3b161b2300558b4fab01d78`; inventory SHA-256 `496e0b9f39efa6d5d9e09f05a956aba266639da5a082a77ccef8ce81a0718099`)
- **Licensing:** All documentation, templates, graph manifests, and bibliography outputs under `docs/methods/` fall under [`LICENSE-DATA`](../LICENSE-DATA) (**CC0-1.0**); builder code under `scripts/` falls under [`LICENSE`](../LICENSE) (**MIT-0**).

---

## 1. Objective and Two-Scale Packet Architecture

Create a **consortium-style, provenance-locked, version-controlled Methods Packet** under `docs/methods/` for external manuscripts and technical studies that consume `enterovirus-genbank-curated` (not a standalone database paper).

### 1.1 Strictly Two Scales of Hierarchy

The packet is organized into **two—and only two—scales of hierarchy**, designed so any downstream paper can extract either a full-stack packet or a custom subset without duplication or missing prerequisites:

1. **Scale 1 — Main-Manuscript Summary Blocks (`M0`–`M7`, including `M4a`/`M4b`):**
   - Each supported methods topic has a **standalone one-paragraph summary** functioning as an **abstract / executive summary** of the expanded methods beneath it.
   - Standalone on its own: concise, fluent, methodologically honest, and carrying every mandatory scope caveat—**not** intended to be sufficient to reimplement the pipeline from scratch.
   - Composable (via shared `M0` anchor + zero restated version/query boilerplate) and also shipped as pre-composed full-stack single-paragraph presets (`total-poliovirus`, `total-enterovirus`, `total-full-stack`).
2. **Scale 2 — Telescoping Expanded Methods Directed Acyclic Graph (`T01`–`T13` Technical/Computational + `C01`–`C08` Curation Process):**
   - Beneath Scale 1 sits a **single Directed Acyclic Graph (DAG)** of **21 orthogonal, re-implementable specification nodes**—13 computational/technical nodes (`T01`–`T13`) and 8 curation-process/governance nodes (`C01`–`C08`)—plus 4 programmatically generated reference tables (`Tables S1–S4`).
   - **Re-implementability bar:** Each Scale 2 node is written so a qualified second-year graduate student or computational virologist **could in principle reimplement that exact computational stage or curation protocol without reading the repository's Python or TypeScript source code** (stating exact inputs, data structures, equations/thresholds/regexes, tie-breaking rules, failure/decline guards, and output contracts).
   - **Why a DAG rather than a flat 1-to-1 list:** Multiple Scale 1 summaries share core technical and curation primitives (for example, the Sabin coordinate frame and k-mer sequence evidence engine `T02` serves `M0`, `M1`, `M3`, and `M4a`; the decision-ledger contract `C01` serves every curated block; ORF segmentation `T07` and structural NCR alignment `T08` serve both `M4a` and `M4b`). Declaring explicit prerequisite edges in `docs/methods/sources/graph.json` lets `--assemble` compute the **topological closure** of any chosen subset of Scale 1 blocks—guaranteeing **zero duplicated derivations** and **complete prerequisite closure**.

### 1.2 Two Edge Types in the Scale 2 DAG (`graph.json`)

To keep targeted supplements tight while still supporting strict raw-to-end re-implementability, Scale 2 nodes declare two distinct edge classes:

- **`requires` (hard prerequisite edge):** Always traversed in topological closure. Required to execute or interpret the node at build time (e.g., `T04` requires `T02`, `T03`, `C01`).
- **`references` (soft / offline-upstream edge):** Emitted as an explicit cross-reference pointer under default `--closure standard`, and expanded transitively under `--closure full` for strict end-to-end re-implementability from `raw/sequence.gb.zip` (e.g., `T06` offline 12-tree VDPV reconciliation reads VP1/P1 from `PV{1,2,3}_unified` [`T09`], so a metadata-only VDPV paper need not embed `cmalign` NCR alignment unless it asks for `--closure full`; likewise `T13` explorer algorithms reference `T09` and `T10`).

### 1.3 Additional Packet Deliverables

- **Formal scholarly bibliography (`references.bib`) + cohort-scoped extraction (`--subset-bib`):** Deterministic, deduplicated BibTeX covering every published article, dissertation, and institutional report cited by active rows in `registry/decisions.tsv` and `registry/vdpv_lineage_groups.tsv`, plus an exact cohort extractor returning only citations linked to a study's filtered accessions.
- **Standalone Journal Disclosures (`data-availability-and-ai-disclosure.md`):** Drop-in Data Availability / Attribution text and a separate publisher AI Disclosure block distinguishing upstream dataset curation from the citing manuscript's own analysis and writing.

---

## 2. Non-Negotiable Architectural Boundaries

These mirror [`docs/pipeline.md`](pipeline.md), [`docs/reproducibility.md`](reproducibility.md), and [`tests/test_note_claims.py`](../tests/test_note_claims.py):

1. **Zero mutation to `src/` or `final/`.** `export/release.py`'s `code_digest()` hashes `src/**/*.py` to produce `code_sha256` in `final/audit/build_manifest.json`. The packet builder lives under `scripts/build_methods_docs.py` (matching `scripts/reconcile_vdpv_lineages.py`, `scripts/audit_note_claims.py`, `scripts/stage_release.py`, and `scripts/install_release.py`), keeping `test_release_integrity.py` green without forcing a data release rebuild.
2. **Offline, deterministic, timestamp-free routine builds.** `scripts/build_methods_docs.py --build` performs zero network calls, writes zero wall-clock timestamps, and regenerates all outputs under `docs/methods/` byte-for-byte identically across runs from committed repo artifacts, authored templates, `graph.json`, and the committed literature lockfile.
3. **One measured source for every number.** No authored template may hardcode a release version, commit SHA, query date, row count, decline count, lineage count, decision count, or alignment width. Every dynamic figure is bound programmatically from `CITATION.cff`, `raw/genbank_query.md`, `final/audit/build_manifest.json`, `final/canonical/sequence_metadata.tsv.gz`, `final/dictionaries/canonical_data_dictionary.tsv`, `final/alignments/*.provenance.json`, and `registry/*`.
4. **Fail closed on drift, graph defects, or unmapped inputs.** An unexpanded `{{token}}`, a cycle or orphan node in `graph.json`, a missing alignment provenance key, an unrecognized scholarly identifier, or an unclassified new `evidence_reference` string in `registry/decisions.tsv` or `registry/vdpv_lineage_groups.tsv` aborts the build.
5. **Every check ships with a mutation that makes it fail.** `tests/test_methods_docs.py` verifies byte-parity, manifest hashes, DAG acyclicity/closure, BibTeX validity, and citation completeness, and includes monkeypatched mutation tests proving each gate fires.
6. **Zero new runtime dependencies.** `scripts/build_methods_docs.py` uses Python standard library modules only (`argparse`, `collections`, `csv`, `gzip`, `hashlib`, `json`, `pathlib`, `re`, `unicodedata`, `urllib.request`, `xml.etree.ElementTree`), adding nothing to `pixi.toml` or `pyproject.toml`.

---

## 3. Editorial Standard, Voice, and Journal-Publishing Norms

### 3.1 Prose Archetype: Landau & Lifshitz, *Classical Mechanics*

- **Governing rule:** Neither a missing essential detail nor a single extra word.
- **Readability:** Methodologically complete, fluent prose that a second-year graduate student in epidemiology, virology, or computational biology can read straight through without external manuals.
- **Two-scale calibration:**
  - **Scale 1 (Abstracts):** Executive-summary economy—states *what* was done, *what* inputs/thresholds/references governed it, *what* quantities resulted, and *which* validity limits constrain downstream inference, without deriving sub-algorithms.
  - **Scale 2 (DAG Nodes):** Complete operational specification—every formula, threshold, precedence order, regular expression, tie-breaker, guard, file schema, and curation rule required to reimplement the stage independently from scratch.
- **Explicit contrasts:** Neither telegraphic *EID* dispatch omission nor sprawling 100-page supplemental prose; individual personal-essay voice quirks are excluded so any consortium author can adopt the prose verbatim, while retaining zero throat-clearing, zero sign-posting ("In this section we describe…"), zero filler ("robust framework", "expert-curated"), inline validity domains, and American spelling.

### 3.2 Epidemiology and Virology Journal Norms Built In

Target venues span epidemiology/clinical infectious disease (*Lancet Infectious Diseases*, *Emerging Infectious Diseases*, *Clinical Infectious Diseases*, *Epidemics*) and molecular virology/viral evolution (*Virus Evolution*, *PLOS Pathogens*, *Journal of Virology*, *Nature Microbiology*, *PNAS*):

- **Pinning & analytic attrition:** Pairs the immutable snapshot (`v6.0.0`, Schema `4.0.0`, commit `47e1e92`, GenBank query `2026-05-07`) with a mandatory **consuming-paper handoff slot** prompting authors to state their own filter predicate and analytic $n$.
- **EV-C scope, ascertainment & missingness honesty:** States explicitly that the dataset covers *Enterovirus C* nearly comprehensively by count (`16,838` explicit EV-C vs. `16,847` retrospective NCBI query; exact overlap unverified), that coverage outside EV-C is incomplete, that GenBank is not a surveillance denominator, that `vouched` indicates batch-level curation coverage rather than guaranteed individual field sign-off, and that Schema `4.0.0` blanks represent non-determinations rather than imputed defaults.
- **Non-independence & provenance filtering:** Explains build-measured `input_dependencies` (`final/dictionaries/canonical_data_dictionary.tsv`) and row-level typed `source_field` filtering (`final/audit/projection_provenance.tsv.gz`) so ML or statistical modeling studies can prevent sequence/target leakage explicitly.
- **Alignment frame & gap semantics:** Distinguishes Sabin-anchored insertion clipping (`PV{1,2,3}_unified`) from insertion-preserving unified frames (`POLIO`/`NPEV`/`EV_unified`), separates `unsequenced_nt` and `unplaced_nt` from biological deletions, and discloses the carried `5.5.0` alignment files vs. retired `backbone`/`addon` tier split.
- **Human–AI workflow transparency:** Separates the substantive methodological account (`M7` → `C07`/`C08`) from the publisher-facing AI Disclosure boilerplate.

### 3.3 Licensing, Reuse Rights, and Publication Ethics (COPE / iThenticate)

1. **Reuse rights:** The repository dedicates its original methods documentation under **CC0-1.0** ([`LICENSE-DATA`](../LICENSE-DATA)). Citing authors should identify separately licensed third-party material (underlying GenBank records and cited primary papers per [`NOTICE`](../NOTICE)) and check the target journal's author agreement for terms covering the submitted manuscript.
2. **Publication ethics:** Journal policies on verbatim methodological reuse, attribution, and text-similarity screening vary. `docs/methods/README.md` instructs authors to check target journal instructions and disclose reused wording:
   - Retain the versioned repository citation and commit pin in Main Text (and note in the cover letter when reusing a Scale 1 summary verbatim).
   - Keep the built-in one-line provenance header in assembled Scale 2 Supplemental Methods: *"Reproduced/adapted from the CC0-1.0 reference methods documentation of `enterovirus-genbank-curated` v{{release_version}} ({{dataset_commit}})."*

---

## 4. Detailed Two-Scale Methods Packet Outline

### 4.1 Scale 1 → Scale 2 Directed Graph Overview

```text
Scale 1 (Main-Manuscript 1-Paragraph Abstracts)       Scale 2 (Re-Implementable DAG Nodes)
───────────────────────────────────────────────       ────────────────────────────────────
M0  Corpus, EV-C Scope, Provenance & Verification ──► T01, T03, T11, T12, C01, C02, C03
M1  Polio Typing, GPLN Classification & Constructs ─► T04, C04
M2  Dates, Geography, Epi & Sequence Scope ─────────► T05, C05
M3  VDPV Lineage Grouping & Replicate Hygiene ──────► T06, C06   (references T09 offline)
M4a Sabin-Anchored Per-Serotype Alignments ─────────► T09        (requires T02, T07, T08)
M4b Unified Insertion-Preserving Alignments ────────► T10        (requires T07, T08)
M5  Non-Polio EV Comparator Partition ──────────────► C03, T04, T05
M6  Interactive Read-Only Browser Explorer (site/) ─► T13        (references T09, T10; requires T11)
M7  Human–AI Curation & Engineering Workflow ───────► C07, C08   (requires T12, C01, C02)
```

*Note:* Every Scale 2 node also inherits its transitive `requires` prerequisites in canonical topological order when assembled (`--closure standard`), or both `requires` and `references` under `--closure full`.

### 4.2 Scale 1: Main-Manuscript Summary Blocks (`M0`–`M7`)

Every Scale 1 block is written as a standalone one-paragraph executive abstract (provisional word budgets verified against rendered 6.0.0 prototypes in Stage 3—never dropping an essential qualification to hit a number).

| ID | Block Title | Telescopes To (Direct Roots) | Attached Tables | Executive Abstract Scope & Mandatory Traveling Caveats |
|---|---|---|---|---|
| **`M0`** | **Corpus Acquisition, EV-C Scope, Provenance & Release Verification** *(Mandatory Anchor)* | `T01`, `T03`, `T11`, `T12`, `C01`, `C02`, `C03` | `S1`, `S2` | Release `v{{release_version}}` (Schema `{{schema_version}}`, `{{release_date}}`, commit `{{dataset_commit}}`); frozen NCBI GenBank Nucleotide query (`{{query_date}}`, `{{source_records}}` → `{{canonical_rows}}` rows × `28` columns: `12` transported + `16` projected); near-comprehensive EV-C coverage (`16,838` explicit EV-C vs. `16,847` retrospective NCBI query; incomplete outside EV-C); `{{vouched_records}}` `vouched` poliovirus vs. `{{provisional_records}}` `provisional` NPEV; `{{rules_published}}` deterministic rules + append-only ledger (`{{active_decisions}}` active) + `review_register.tsv.gz`; typed `projection_provenance.tsv.gz`, measured `input_dependencies`, harmonized Schema `4.0.0` missingness, and external-anchor `evgc verify-release`. **Caveats:** GenBank ≠ surveillance denominator; incomplete outside EV-C; `vouched` = batch review coverage, not guaranteed per-field sign-off; blanks ≠ imputed defaults. |
| **`M1`** | **Poliovirus Serotype Typing, GPLN Classification & Construct Adjudication** | `T04`, `C04` | `S2`, `S3` | `virus_type` (`PV1`–`PV3` from ledger/metadata + capsid-AA serotype band; `{{polio_untyped_rows}}` blank); split-authority `poliovirus_classification` (GPLN VP1-first / P1-fallback nucleotide divergence vs. Sabin 1–3 `AY184219`–`AY184221` for `Sabin-like`/`VDPV`/`wild`; deposit metadata, cited literature, and measured-sibling isolate linkage for `cVDPV`/`iVDPV`/`Sabin`/`nOPV`/DI-particle/lab tiers; `{{declined_classification}}` declined); `engineered_or_construct` (`{{engineered_true_rows}}` TRUE). **Caveats:** Sequence-derived non-independence (`input_dependencies` — ML leakage warning); unpublished circulation may remain `VDPV`. |
| **`M2`** | **Temporal, Geographic, Epidemiologic & Sequence-Scope Harmonization** | `T05`, `C05` | `S1`, `S2` | ISO 8601 `collection_date` paired with `collection_date_precision` (`day`/`month`/`year`/`range`/`NA`; `{{missing_collection_dates}}` blank/`NA`; `{{dates_range}}` `range` midpoints with exact `collection_year_earliest`/`latest` bounds); Gregorian-validated precision-preserving overrides; GPEI identifier year recovery under Direct Submission ceiling; non-duplicating `country`/`admin1`/`locality`; non-imputed `sample_origin`/`surveillance_stream`/`specimen_type` (harmonized Schema `4.0.0` blanks); annotation-derived `sequence_scope` (`not_applicable` outside poliovirus). **Caveats:** Use interval bounds (or exclude `range`) for molecular clocks; `sequence_scope` measures deposit *annotation*, not alignment coverage (use `.coverage.tsv.gz`). |
| **`M3`** | **VDPV Emergence & Longitudinal Patient Lineage Grouping and Replicate Hygiene** | `T06`, `C06` | `S3` | `vdpv_lineage_group` and `vdpv_lineage_group_status` across `{{vdpv_reconciled_rows}}` clean non-engineered VDPV records (`{{vdpv_resolved_rows}}` [`{{vdpv_resolved_pct}}`%] resolved into `{{vdpv_groups}}` active groups: `{{vdpv_grouped_rows}}` `grouped`, `{{vdpv_singleton_rows}}` `singleton`; `{{vdpv_unresolved_rows}}` `unresolved`); GPLN emergence codes preserved where published; same-isolate non-VP1 propagation; offline 12-tree `IQ-TREE2` sensitivity reconciliation + mechanical note-claim audit (`audit_note_claims.py`); deterministic replicate/clone grouping (`{{replicate_rows}}` rows / `{{replicate_groups}}` groups). **Caveats:** `singleton` = GenBank release cardinality, not epidemiological chain size; offline reconciliation is version-locked in `registry/`; 5 non-VP1 3D fragments stay `unresolved` for recombination safety. |
| **`M4a`** | **Sabin-Anchored Per-Serotype Alignments (`PV1`/`PV2`/`PV3_unified`) & Region Map** | `T09` | `S4` | Per-serotype whole-genome MSAs (`PV1`: `{{pv1_rows}}`×`{{pv1_width}}` nt; `PV2`: `{{pv2_rows}}`×`{{pv2_width}}` nt; `PV3`: `{{pv3_rows}}`×`{{pv3_width}}` nt) in exact Sabin 1–3 coordinates (`AY184219`–`AY184221`): structural Infernal `cmalign` v`{{infernal_version}}` NCRs + pairwise codon-aware translate–align–backtranslate (TAB) CDS projection + Sabin mature-peptide map (`reference_region_coordinates.tsv`). **Caveats:** Insertions relative to Sabin are clipped by construction (unsuitable for insertion discovery—use `M4b`); `{{polio_untyped_rows}}` untyped `PV?` rows absent; verified 5.5.0 alignment files carried forward in 6.0.0. |
| **`M4b`** | **Unified Insertion-Preserving Alignments (`POLIO`/`NPEV`/`EV_unified`)** | `T10` | `S4` | Three stitched whole-genome MSAs (`POLIO`: `{{polio_aln_rows}}`×`{{polio_aln_width}}` nt; `NPEV`: `{{npev_aln_rows}}`×`{{npev_aln_width}}` nt; `EV`: `{{ev_aln_rows}}`×`{{ev_aln_width}}` nt) preserving CDS insertions: homology-guided ORF segmentation & boundary cutting, structural `cmalign` v`{{infernal_version}}` NCRs, codon-aware `MAFFT` v`{{mafft_version}}` backtranslated CDS, explicit `unsequenced_nt` and `unplaced_nt` tracking in `.coverage.tsv.gz`. **Caveats:** Columns are alignment coordinates, not genome positions; distinguish `unsequenced_nt` and `unplaced_nt` from biological deletions; 6.0.0 carries verified 5.5.0 alignments while retiring the legacy `backbone`/`addon` split for future builds. |
| **`M5`** | **Non-Polio Enterovirus Comparator Partition & Provisional Typing** | `C03`, `T04`, `T05` | `S1` | `{{provisional_records}}` `non_polio_enterovirus` rows (`6,782` explicit EV-C; `7,434` outside EV-C or genus-only) typed via metadata/definition rules (`R-TYPE-2`, `{{npev_untyped_rows}}` untyped), `provisional` review status, Schema `4.0.0` harmonized missingness (`sequence_scope=not_applicable`, undetermined blanks). **Caveats:** Captured incidentally by broad poliovirus/EV-C search; coverage outside EV-C is incomplete and cannot estimate genus-wide prevalence. |
| **`M6`** | **Interactive Read-Only Visual Explorer (`site/`)** | `T13` | `S4` | Static read-only browser explorer linking six views over `final/`: uncorrected per-codon synonymous/non-synonymous divergence, masked Hamming nucleotide & protein square-root classical MDS, deterministic 2,500-tip neighbor-joining trees, and sampled alignment raster + complete column track, with URL-hash sharing. **Caveats:** Exploratory/QC instrument only (never repairs data); divergence is **not `dN/dS`**; NPEV union-coverage consensus inflates apparent indels on fragments. |
| **`M7`** | **Human–AI Collaborative Curation, Engineering & Governance Workflow** | `C07`, `C08` | `S2` | Standalone 1-paragraph summary (~120–160 words) tracing the 2015–2026 human-led origin (2015 manual poliovirus GenBank curation motivated by `iVDPV` vs. `cVDPV` `dN/dS` separation; 2017 IDM/GPEI CRTT presentation; 2026 agentic-AI revival generalizing the template across 11 years of deposits), epistemic authority split (human: definitions, GPLN priors, precedence, visual falsification, sign-off; LLM agents: pipeline code, corpus-scale diagnostics, literature triage, contract tests), zero build-time LLM execution, and adversarial multi-agent / mutation-tested verification. **Caveats:** Historical pre-2026 claims strictly bounded to verified attribution in `sources/origin.md`; all build outputs are deterministic over committed `raw/` + `registry/`. |

### 4.3 Scale 2A: Technical / Computational Specification Nodes (`T01`–`T13`)

Every `T*` node must specify exact inputs, algorithms, parameters/thresholds, tie-breaking rules, failure guards, and output schemas sufficient for independent reimplementation without reading code.

| Node | Title | `requires` | `references` | Code / Artifact Anchors | Re-Implementability Specification Checklist |
|---|---|---|---|---|---|
| **`T01`** | **GenBank Acquisition, Archive Authentication & Relational Normalization** | `—` | `—` | `raw/genbank_query.md`, `raw/raw_manifest.json`, `genbank/parse.py`, `export/source.py` | Full NCBI Nucleotide query & `"Enterovirus C"[Organism]` expansion (`2026-05-07`, `25,727` records); two-layer SHA-256 archive verification (outer `.zip` + inner flat-file member name, byte length, uncompressed hash); streaming flat-file parse into 12 normalized relational tables (`records`, `record_accessions`, `record_keywords`, `record_taxonomy`, `record_xrefs`, `features`, `feature_location_parts`, `feature_qualifiers`, `references`, `reference_authors`, `comments`, `structured_comment_fields`); `version` (`accession.version`) primary key, `sequence_sha256 = SHA-256(seq.upper())`, deterministic `mtime=0` TSV.gz + Parquet + convenience DuckDB; exact Biopython structured-comment parse loss on 5 records (`MH484164–66.1`, `MN918613.1`, `PP461545.1`) and 9 pinned `BiopythonParserWarning`s. |
| **`T02`** | **Sabin Reference Coordinate Frame & Ungapped k-mer Sequence Evidence Engine** | `T01` | `—` | `derive/regions.py`, `derive/evidence.py` | Derivation of 39 reference region coordinates (`5UTR`, 12 mature peptides `VP4..3D` with `3D` extended to `CDS_end` to absorb the stop codon, `3UTR`) from GenBank `CDS`/`mat_peptide` features on `AY184219` (PV1, 7,441 nt; CDS start 743; VP1 2480–3385), `AY184220` (PV2, 7,439 nt; CDS start 748; VP1 2482–3384), `AY184221` (PV3, 7,432 nt; CDS start 743; VP1 2477–3376); bidirectional (forward + reverse-complement) 12-mer diagonal-voting offset search (`mode(ref_pos - query_pos)`); exact definitions of `compare_capsid_aa` (`R-MEMBERSHIP-AA-1`: Sabin P1 frame translation, unambiguous codon p-distance, `min_codons_compared = 50`, `<8.0%` poliovirus, `≥15.0%` non-polio, `[8.0%, 15.0%)` undecided), `compare_vp1` (unambiguous nucleotide p-distance, `MIN_VP1_NT = 50`), and `compare_capsid_nt` (P1 fallback, `MIN_CAPSID_NT = 50`); chunked-homogeneity bad-base/indel guard (`_capsid_homogeneous`: 150-nt chunks with `≥30` compared positions, `≥2` chunks required, max chunk deviation from window divergence threshold; applied always on `compare_capsid_nt` and below 300 nt on `compare_vp1`). |
| **`T03`** | **Canonical Inclusion ("Carve"), Partitioning & 12 Transported Columns** | `T01`, `T02`, `C01` | `—` | `derive/metadata.py`, `derive/partition.py`, `export/audit.py` | `R-EXCLUDE-1` inclusion predicate (exclude active `membership_excluded`/`carve_excluded` ledger rows; include if NCBI taxonomy contains `Enterovirus`, OR exact `sequence_sha256` twin of an included record, OR `R-MEMBERSHIP-AA-1` `<8.0%` capsid-AA rescue; 2 undecided patent records `E00765.1`, `E01571.1`); `R-PARTITION-1` (`virus_group` precedence: active `is_poliovirus` decision → active poliovirus-classification entailment → type-level `organism_name` → `R-MEMBERSHIP-AA-1` band → decline on uninformative names); exact mapping of all 12 transported canonical columns (`accession`, `version`, `sequence_sha256`, `sequence_length_nt`, `ncbi_taxid`, `organism_name`, `isolate_name`, `strain_name`, `host_name`, `country`, `admin1`, `biosample_accession`) and exhaustive `record_disposition.tsv.gz` accounting (`25,727` = `24,305` + `1,246` + `176`). |
| **`T04`** | **Enterovirus Typing, Poliovirus Classification, Isolate Linkage & Construct Rules** | `T02`, `T03`, `C01` | `—` | `derive/typing.py`, `derive/classification.py`, `derive/isolate_linkage.py`, `derive/engineered.py` | `R-TYPE-2` 1.1.0 precedence (active ledger `corrected_type` → `confirmed_serotype` → `serotype`; `organism_name` normalization excluding bare species `Enterovirus A/B/C`; abbreviated definition tokens; `R-MEMBERSHIP-AA-1` poliovirus capsid-AA serotype `<8.0%` over `≥50` codons without overriding stated names; else decline). `R-CLASS-2` 1.1.0 precedence over the 17-label vocabulary: active ledger → named wild reference strains (`mahoney`, `brunhilde`, `lansing`, `saukett`, `leon`) → VP1-first / P1-fallback divergence bands (`<1.0%` PV1/PV3 & `<0.6%` PV2 `Sabin-like`, `[threshold, 15.0%)` `VDPV`, `≥15.0%` `wild`) → record-level text refinements (`cVDPV`/`iVDPV`) and depositor attestations → reference-title fallback (only when unmeasured, for `wild`/`VDPV`/`Sabin-like` only) → whole-corpus **isolate-linked sibling inference** (`(serotype, isolate_or_strain)` grouping; short-key `≤3` alnum same-batch guard `[same prefix, same digit width, |Δnum| ≤ 200]`; inheriting only unanimous firm measured/record-attested bases, never ledger overrides or title fallbacks) → decline. `R-CONSTRUCT-2` precedence: active ledger → open-adjudication decline → `division == SYN` or `organism_name == "synthetic construct"` → byte-identical `sequence_sha256` group promotion → `FALSE`. |
| **`T05`** | **Temporal, Geographic, Epidemiologic & Sequence-Scope Derivation Rules** | `T03`, `C01` | `—` | `derive/dates.py`, `derive/date_identifiers.py`, `derive/geo.py`, `derive/epi.py`, `derive/scope.py` | `R-DATE-2` 1.2.0 / `R-DATE-PRECISION-2` 1.3.0 / `R-DATE-RANGE-2` 1.1.0: mutually exclusive `collection_date_curated`/`collection_year_curated` ledger overrides (Gregorian-validated, precision-preserving, never inheriting finer parts from deposited value) → deposited `/collection_date` ISO normalization (`day`, `month`, `year`, `range` floor-of-mean midpoint year + exact `collection_year_earliest`/`latest` bounds) → 21 GPEI poliovirus identifier patterns (header fields only, excluding `/note`; plausibility `[1930, 2026]`, two-digit pivot `50`, `city_case_year`, lab-code & numeric-range rejection, earliest `Direct Submission` year ceiling) → blank + `NA`. `R-GEO-LOCALITY-2` colon/comma parsing + admin1 duplicate suppression and 4-state basis. `R-SPECIMEN-2`, `R-ORIGIN-2`, `R-SURVEILLANCE-2`: exact declared regexes from `registry/rules.json`, multi-match specimen decline, rejection of `default_stool`, `healthy/community` tested before `AFP/clinical`, valueless `/environmental_sample` guard against individual specimens, and Schema `4.0.0` blanks outside poliovirus. `R-SCOPE-2` 7-branch annotation + length-floor precedence (`not_applicable` outside poliovirus; `≥7,000` nt genome; `≥2,400` capsid / `≥6,000` polyprotein; serotype VP1 floors `906`/`903`/`900` nt; `vp1_partial`; `other_fragment`). |
| **`T06`** | **VDPV Lineage Projection, Offline 12-Tree Phylogenetic Audit & Replicate Grouping** | `T02`, `T04`, `T05`, `C01` | `T09` | `derive/lineage.py`, `scripts/reconcile_vdpv_lineages.py`, `scripts/audit_note_claims.py` | **Online post-pass (`R-LINEAGE-1`, `R-LINEAGE-STATUS-1`):** Scope (`virus_group == poliovirus`, `engineered_or_construct == FALSE`, `poliovirus_classification ∈ {cVDPV, cVDPV-n, iVDPV, VDPV, VDPV-n}`); active `vdpv_lineage_group` ledger decision → unanimous same-isolate non-VP1 sibling propagation from curated VP1 donor (`≥250` compared VP1 nt, generic-token exclusion, short-key same-batch guard) → `unresolved`; corpus cardinality projection (`grouped ≥2`, `singleton == 1`, `unresolved`, `not_applicable`). **Offline 12-tree ML reconciliation:** Per serotype (PV1/PV2/PV3), 4 alignments from Sabin-anchored `PV{1,2,3}_unified` rooted on Sabin (`AY184219`–`AY184221`): primary VP1 (`≥250` unambiguous nt; 30-nt primer-end masks on 4 untrimmed CODEHOP partial VP1s), gatekeeper-masked VP1 (codons PV1 `99, 106, 134`; PV2 `143`; PV3 `6, 54`), 3rd-codon-position VP1, P1 capsid (`≥1,500` unambiguous nt); `IQ-TREE2` (`GTR+G4`, 1,000 SH-aLRT, seed `42`; +1,000 UFBoot on PV1 primary VP1 and all PV3 trees); deterministic Newick MRCA extra-tip and support verification + reconciliation action vocabulary. **Replicate/clone hygiene (`specimen_replicate_group`):** `TECH-*`/`REP-*`, `CLONE-*`, `ISO-*` deterministic rules (generic-token exclusion, Pass 1.5 sibling absorption, non-conflicting `isolate_name`, disjoint-year guard, complete-linkage `≤2` nt VP1 distance over `≥50` nt overlap). **Mechanical note-claim audit:** `scripts/audit_note_claims.py` checking all 109 quoted support/monophyly claims against shipped numerical columns. |
| **`T07`** | **Alignment Population Derivation & Homology-Guided Sequence Segmentation** | `T01`, `T03`, `T04` | `—` | `align/contract.py`, `align/population.py`, `align/segment.py` | Deterministic membership filters for all 6 alignments (`EV`, `NPEV`, `POLIO`, `PV1`, `PV2`, `PV3`), row ordering `(type_sort_key, accession)` with group-specific blank sentinels (`PV?` vs. `unknown`), and family mapping; single-pass segmentation: annotated CDS acceptance (`≤1` internal stop, `≥20` aa) vs. 6-frame homology-guided ORF selection (`6`-mer containment against corpus annotated proteins `≥600` aa, `infer_min_homology = 0.15`, `infer_max_x_fraction = 0.4`, `infer_min_aa = 20`); non-coding 5'NCR routing (`12`-mer 5'NCR pool, `noncoding_min_ncr_homology = 0.4`, `noncoding_homology_margin = 0.3`); 5'UTR/capsid boundary-crossing amplicon splitting (`_boundary_cut`); removal of `≥30`-codon wholly-ambiguous assembly padding runs (`unsequenced_nt`); trailing-partial-codon trimming guaranteeing `3 × aa_len == nt_len`. |
| **`T08`** | **Structural Non-Coding Region (5'NCR & 3'NCR) Covariance-Model Alignment** | `T07` | `—` | `align/structural.py`, `align/seeds.py`, `registry/alignment_seeds/`, `registry/toolchain.json` | Infernal `cmalign` v1.1.5 (`--cpu 8`) against 10 hash-pinned covariance models (4 genus/polio models + 6 per-serotype Sabin `cmbuild --hand` models; offline `mafft-xinsi`/`RNAalifold`/`cmbuild` seed construction); population length filters (5'NCR `[50, 1000]` nt; 3'NCR `[20, 150]` nt anchored / `[20, 350]` nt unified) and closed absence-reason vocabulary; retention of `#=GC RF` match columns only (insert columns dropped); 5'-only routing for non-coding/inferred fragments. |
| **`T09`** | **Sabin-Anchored Pairwise Codon-Aware Alignment Stack (`PV1`/`PV2`/`PV3_unified`)** | `T02`, `T07`, `T08` | `—` | `align/anchored.py`, `align/stitch.py`, `export/alignment.py`, `validation/alignment.py` | Pairwise projection onto fixed Sabin 1–3 coordinate frames (`7,441` / `7,439` / `7,432` nt; `length_cap = 7,700` nt): nucleotide anchor + translate–align–backtranslate (TAB) protein alignment of CDS onto Sabin protein; frameshift splitting and independent segment re-phasing on internal stops; dual do-no-harm guards (`pdist_guard_increase_pp = 2.0` pp nucleotide revert; `aa_guard_increase_pp = 30.0` pp broken-`codon_start` rescue; single documented bypass `OR538733`); exact insertion clipping relative to Sabin (`7,245` nt across `118` full-length PV1 rows); 3-block stitching (`5'NCR + CDS + 3'NCR`) with `#=GC RF` = Sabin genome, Stockholm + FASTA projection, `.coverage.tsv.gz`, `.provenance.json`, and pure-Python `evgc alignment-verify` (239 checks). |
| **`T10`** | **Unified Insertion-Preserving Codon-Aware Alignment Stack (`POLIO`/`NPEV`/`EV_unified`)** | `T07`, `T08` | `—` | `align/codon.py`, `align/exemplars.py`, `align/build.py`, `align/stitch.py`, `align/shape.py` | Strictly serial per-artifact `MAFFT` v7.526 (`--thread 8`) CDS pipeline: deterministic seed selection (`seed_per_type = 2`, `seed_min_aa = 2,000`, tie-break `(-length, accession)`) augmented by 4 temporary RefSeq rhinovirus clade exemplars (`NC_001490.1`, `NC_001617.1`, `NC_038311.1`, `NC_038312.1`) aligned with `mafft-linsi` and stripped before backtranslation; profile addition (`--add --op 4.5 --ep 0.5`); exact distinction between carried 5.5.0 files (built with historical `--addfragments --op 6.0 --ep 0.5 --lop -24.0` addon pass) and Release 6.0.0's retired `backbone`/`addon` split (future builds route all CDS rows through unified `--add`); exact codon backtranslation (`nongap * 3 == len(nt)`); removal of all-ambiguity codon columns (`drop_unsequenced_codon_columns`); distal low-homology flung-cluster gapping (`fling_split_codons = 200`, `fling_max_share = 0.1`, `fling_min_identity = 0.5`, recorded per row in `unplaced_nt` and provenance); 3-block stitching with majority `#=GC RF`; run-to-run aligner variation and `--addfragments` placement caveats. |
| **`T11`** | **Typed Provenance, Cross-Column Invariants, Dictionaries & Schema 4.0.0 Contract** | `T03`, `T04`, `T05`, `T06`, `C01`, `C02` | `—` | `derive/outcome.py`, `validation/invariants.py`, `export/dictionaries.py`, `docs/data.md` | Typed `projection_provenance.tsv.gz` contract (`388,880` rows; 8 `source_field` prefix classes: `qualifier:`, `record:`, `ledger:`, `evidence:`, `derived:`, `identifier:`, `review_register`, blank; non-blank `evidence_basis`; `manual_override == source_field.startswith("ledger:")`); all enforced cross-column invariants (`collection_date` blank iff `NA`; `range` iff `collection_year_earliest`/`latest` populated; 4-part `locality`–`admin1`–`country`–`basis` closure; `review_outcomes` closure; `vdpv_lineage_group` blank iff `unresolved`/`not_applicable`); live dictionary generation (`export/dictionaries.py`) computing `nonempty_count`, `row_count`, and build-measured `input_dependencies` across all 4 dictionaries; worked row-to-source provenance trace (`OR537385.1`) and downstream provenance-filtering recipe. |
| **`T12`** | **Deterministic Build Execution, Input Sandboxing & External-Anchor Verification** | `T01`, `T11`, `C02` | `—` | `build.py`, `sandbox.py`, `sandbox_exec.py`, `export/release.py`, `inventory.py`, `scripts/stage_release.py`, `scripts/install_release.py` | Deterministic file writers (`mtime=0` gzip, UTF-8 LF, atomic rename); `sys.addaudithook` undeclared-input sandbox (`sandbox.py`: blocking `final/`, `releases/2.4.1/canonical/`, `registry/legacy/`, host paths, writes to `raw/`, network sockets, and subprocess escapes, plus documented `stat`/`exists`/`listdir` and hardlink limits); `code_sha256` (`src/**/*.py`), `schema_sha256`, `build_manifest.json`, and 70-file `release_file_manifest.tsv` (45 rebuilt + 24 carried alignments + 1 carried DuckDB); dual independent scratch staging (`scripts/stage_release.py` + `diff -rq`) and atomic rollback swap (`scripts/install_release.py`); external-anchor `evgc verify-release --approved-rev / --approved-digest` preventing self-certification. |
| **`T13`** | **Browser Explorer Analytical Algorithms & Binary Raster Format (`site/`)** | `T11` | `T09`, `T10` | `site/pipeline/{frame,reference,divergence,distances,embed,trees,alignment,summary}.py`, `site/src/` | Exact specification of all six read-only views over `final/`: Set 1 uncorrected per-codon synonymous/non-synonymous fractions over comparable + indel-touched codons ($x, y \ge 0$, $x + y \le 1$; Sabin reference for poliovirus; per-type union-coverage consensus for NPEV types with `≥5` sequences + measured consensus-inflation count); Sets 2 & 4 masked pairwise Hamming distance (nucleotide & protein alphabets), overlap-degree-ordered landmarks (`≤1,500`), exact classical MDS on $D$ and $\sqrt{D}$ + Nyström out-of-sample placement, confident-mark default axis framing; Sets 3 & 5 greedy overlap-degree-ordered mutually comparable tip set (`≤2,500`), deterministic tie-broken neighbor joining (negative branches clamped to zero and counted; Sabin-rooted vs. midpoint-rooted); Set 6 nibble-packed `[first, last]` 4-byte-aligned binary gzip container, deterministic single-record row sampling + exact unsampled column track, Hardened Option C OKLCH/SplitMix32 palette, and TypeScript↔Python cross-verification test. |

### 4.4 Scale 2B: Curation-Process & Governance Nodes (`C01`–`C08`)

Every `C*` node specifies the human and institutional decision protocol completely enough to audit or replicate the curation workflow on a new viral corpus.

| Node | Title | `requires` | `references` | Repo / Policy Anchors | Re-Implementable Curation Protocol Checklist |
|---|---|---|---|---|---|
| **`C01`** | **Decision Ledger Contract, Rule Catalog Governance & Queue Triage** | `—` | `—` | `registry/README.md`, `registry/decisions.tsv`, `registry/rules.json`, `curate/{apply,queue}.py`, `export/review.py` | Rules-vs.-ledger boundary (`17` active rules in `rules.json` with enforced bidirectional parameter–description coherence vs. record-specific human assertions in `decisions.tsv`); 14-column UTF-8 TSV without ASCII double quotes; content-hashed `decision_id` (`D-<hex>` over `(decision_type, subject_key, field_name, new_value)`); append-only status lifecycle (`active`, `superseded`, `retired`); fail-closed conflict & cross-field mutual-exclusion checks; mandatory per-decision outcome accounting (`decision_applications.tsv.gz`; missing outcome = build failure); live citation & attribution indexing (`decision_index.tsv.gz`, `decision_sources.tsv.gz`); decline-to-queue aggregation (`curation_queue.tsv` keyed by `(field, input)` with content-stable `queue_id`, `registry_field` routing, `decision` vs. `rule_parameter` triage, and suppression of consequential declines). |
| **`C02`** | **Review Register & Batch-to-Record Sign-Off Governance (`review_register.tsv.gz`)** | `C01` | `—` | `registry/review_register.tsv.gz`, `export/review.py`, `registry/README.md`, `docs/data.md` | Operational semantics of `curation_status` (`vouched` = within documented batch review scope, not guaranteed per-field individual sign-off; `provisional` = unreviewed); version-agnostic register schema (`version`, `curation_status`, `inputs_sha256`, `reviewed_release`); exact deterministic `inputs_sha256` fingerprint over `(transport, provenance sources, linked decisions, non-status canonical values)`; four `review_basis` transitions (`unchanged`, `new`, `version_changed`, `inputs_changed`); fail-closed `vouched → provisional` downgrade guard (`--allow-review-downgrade`) and explicit curator re-vouching procedure (`evgc refresh-review-register --dry-run` → `--vouch` / `--vouch-changed` / `--allow-removals`). |
| **`C03`** | **Corpus Scope Definition, EV-C Ascertainment Audit & Membership Curation** | `T01`, `T02`, `C01` | `—` | `docs/data.md`, `docs/history.md`, `README.md`, Issue `#13` | Domain prior that poliovirus membership follows GenBank organism calls first (decades of mandatory notifiable-disease reporting), with sequence banding (`R-MEMBERSHIP-AA-1`) adjudicating only uninformative organism names (`Enterovirus C`, `Enterovirus coxsackiepol`, `Enterovirus sp.`, `unidentified`, `synthetic construct`, `Homo sapiens`); retrospective EV-C completeness benchmark (`16,838` explicit EV-C vs. `16,847` NCBI Nucleotide search through `2026-05-07`); explicit exclusion criteria (`membership_exclusion` / `carve_exclusion`: bisulfite-converted strings `FV537075–77`, non-enterovirus/parechovirus artifacts); retention of non-polio records as unvouched comparators rather than filtering for downstream utility. |
| **`C04`** | **Poliovirus Classification, Literature Triage & Construct Adjudication Protocol** | `T04`, `C01` | `—` | `docs/history.md`, `docs/engineered-readjudication.md`, `docs/engineered-full-population-readjudication.md`, `docs/classification-migration-gap.md` | Split-authority curation rule (sequence divergence owns `Sabin-like`/`VDPV`/`wild`; peer-reviewed literature and deposit context own `cVDPV`, `iVDPV`, `Sabin`, `nOPV`, `defective-interfering particle`, `chimera`, `reference/lab`); `Sabin` (vaccine provenance) vs. `Sabin-like` (field/sewage) distinction; particle-type-beats-lineage convention (`M29182`/`M29183`); rejection of coarsening as lost judgment; operational definition of `engineered_or_construct` ("assembled or directed-selection non-natural genotype or infectious clone construct", retiring legacy `\bPAT\b` division matching across ~500 natural patent re-deposits while adjudicating `DQ205099` and `E00768`); refusal to shift published thresholds or deploy over-firing heuristics (chimera rule reverted to 4 accession-level rows; 90-nt low-power boundary handled at panel level); explorer-based visual outlier falsification (catching 6-nt VP1 BC-loop deletion artifacts `AF065158`/`AB467472` and mislabeled reference panels). |
| **`C05`** | **Temporal & Epidemiologic Metadata Curation Policy** | `T05`, `C01` | `—` | `docs/data.md`, `docs/history.md`, `tests/test_curated_date_precision.py` | Conservative decline-over-imputation policy (rejecting `default_stool` and high-cardinality `definition`-keyed memorization); strict curation-vs.-science boundary (refusing to encode strong epidemiological inferences absent from deposit or publication text); precision-preserving date override rules (Gregorian validation, never inheriting deposited month/day components onto a corrected year; 6.0.0 worked cases `KU198435.1` `2014-01`, `ON604878.1` `2020-12-24`, `OR537385/86/92.1` `2022-08-02`); honest `NA` retention on undated longitudinal series (13 SCID infant isolates left blank while 4 Amish 2005 contacts are dated). |
| **`C06`** | **VDPV Emergence & Longitudinal Patient Lineage Curation & Note-Claim Auditing** | `T06`, `C01` | `—` | `registry/vdpv_lineage_groups.tsv`, `registry/vdpv_lineage_reconciliation.tsv`, `docs/data.md`, `docs/v6-note-claim-audit.tsv` | Hybrid literature + 12-tree phylogenetic workflow (Stage 1 confirmed `cVDPV`/`cVDPV-n`/`iVDPV` + Stage 2 unclassified `VDPV`/`VDPV-n`); classification-neutral immutable identifier grammar (verbatim GPLN emergence codes where published, ISO 3166-1 alpha-3 otherwise, blank event years with accession-keyed IDs for 9 undated detections); preserving cross-class spillover lineages (`USA 2005 Amish` 13 `iVDPV` + 4 `cVDPV` in one group); upstream hygiene exclusions (`81` Gavrilin 2000 wild non-VP1, `29` non-VP1/relabeled Sabin-likes, `26` untrimmed CODEHOP/Sanger primer-end artifacts under uniform 30-nt trim, `2` `UNVERIFIED` reads, `1` ungapped-indel artifact `KU598889`, `1` plasmid `E00768`); explicit withholding rules for the `9` `unresolved` records (5 non-VP1 3D recombination-risk, 3 unlinked non-VP1, 1 deposit anomaly `KX162715`); verbatim preservation of historical curator notes with model-signed, curator-directed reconciliation annotations (`PV1-ISR-2024-1`, `masked_tree_extra_tips=1`) audited mechanically via `scripts/audit_note_claims.py`. |
| **`C07`** | **Historical Lineage (2015–2026) & Human–AI Collaborative Engineering Protocol** | `T12`, `C01`, `C02` | `—` | `docs/history.md`, `docs/methods/sources/origin.md` | **2015–2025 human-led origin** (sourced strictly from `sources/origin.md`, distinguishing maintainer recollection from contemporaneous artifacts and omitting unconfirmed claims): 2015 manual GenBank poliovirus curation motivated by convergent-evolution / directional `dN/dS` separation of `iVDPV` vs. `cVDPV`, 2017 presentation to the GPEI Cessation Risk Task Team (CRTT; Mike Famulare, Institute for Disease Modeling [IDM]), hiatus due to GenBank metadata sparsity, and 2026 revival via agentic AI extending the 2015 template across 11 additional years of deposits. **2026 human–LLM authority matrix** (from `docs/history.md` and git commits; Anthropic Claude Opus/Sonnet/Haiku plus cross-provider review): human owns definitions, domain priors, evidence precedence, membership/scope, curation-vs.-science boundary, visual falsification, and final sign-off; agents own pipeline code, corpus-scale measurement, bulk paper triage, and contract tests. **Epistemic containment & observed failure modes:** Zero build-time LLM execution; disk-persisted state; independent multi-agent adversarial review ("nothing an agent writes is certified by that agent"); mutation-tested checks; sandboxed oracle isolation; documented non-arithmetic AI failure modes (`sequence_scope` wrong-model fit at 86.7%, `R-MEMBERSHIP-AA-1` proposed as wrong object, coarsening framed as conservative, self-certifying checks, threshold overfitting) and how each was defeated. |
| **`C08`** | **Legacy Provenance Retirement & Cross-Release Transition Accounting** | `C01`, `T12` | `—` | `registry/legacy/README.md`, `RELEASES.md`, `CHANGELOG.md`, `docs/reproducibility.md` | Clean-room migration from private upstream pipeline (`2.1.5` → `2.4.1`) to pipeline-native releases (`3.0.0` → `6.0.0`): retirement of the two frozen legacy stages (`extract_genbank_metadata.py` reduced to 30 migrated ledger rows; `reconstruct_archival_wpv1_dates.py` verified dead code); read-only hash-pinned preservation of `registry/legacy/` and `releases/2.4.1/` (refused by build sandbox); explicit labeling of inherited `2.4.1` partition rows (`upstream_partition_projection_2026-08-01`) in `decision_sources.tsv.gz`; semantic versioning (`release_version` vs. `schema_version`), commit-pinning in `RELEASES.md`/`CITATION.cff`, and Schema `4.0.0` retirement of `sequence_evidence.tsv.gz` and redundant canonical tables. |

### 4.5 Presets, Handoff, Disclosures, and Generated Reference Tables

- **`presets/total-poliovirus.md` & `presets/total-poliovirus-supplement.md`:** Single-paragraph Main Methods fusing `M0 + M1 + M2 + M3 + M4a` (with inline `[or M4b]` swap note) + condensed `M7` hook + bracketed analytic-subset handoff; paired with the topologically assembled Scale 2 supplement (`--closure standard` over `M0, M1, M2, M3, M4a, M7`) + Tables `S1`–`S4`.
- **`presets/total-enterovirus.md` & `presets/total-enterovirus-supplement.md`:** Single-paragraph Main Methods fusing `M0 + M1 (brief) + M2 (brief) + M4b + M5` + condensed `M7` hook + handoff; paired with the topologically assembled Scale 2 supplement (`M0, M1, M2, M4b, M5, M7`) + Tables `S1`–`S4`.
- **`presets/total-full-stack-supplement.md`:** Complete topological assembly of all 21 Scale 2 nodes (`T01`–`T13`, `C01`–`C08`) + Tables `S1`–`S4` (the full technical-paper / consortium reference packet).
- **`main/handoff-template.md`:** Standardized 1–2 sentence analytic subsetting slot (`virus_group`, `engineered_or_construct`, `sequence_scope`, date/coverage bounds, replicate deduplication, provenance filtering via `projection_provenance.tsv.gz`, resulting $n$).
- **`main/data-availability-and-ai-disclosure.md`:**
  1. **Data Availability & Attribution:** Commit permalink (`{{dataset_commit}}`), pinned `v{{release_version}}` (Schema `{{schema_version}}`, `{{release_date}}`), external-anchor verification digest, CC0-1.0 data / MIT-0 code, NCBI GenBank attribution, and cohort-scoped primary literature extraction (`--subset-bib`).
  2. **Journal Boilerplate AI Disclosure:** Publisher-ready 2–4 sentence block cleanly separating upstream dataset curation (human-directed AI collaboration, zero build-time LLM execution, citing `C07`/`docs/history.md`) from `[placeholder: manuscript-specific AI disclosure]`.
- **`supplement/tables.md` (100% programmatically generated):**
  - **Table S1 (Corpus Disposition, EV-C Scope & Schema 4.0.0 Coverage):** Snapshot disposition (`25,727` → `24,305`), explicit EV-C breakdown (`10,052`/`37` poliovirus; `6,782`/`7,434` NPEV), and all 28 canonical columns (`transported`/`projected`, `filled`/`blank`/`declined`, build-measured `input_dependencies`).
  - **Table S2 (Active Rule Catalog, Decision Ledger & Review Register):** All `17` active rules (`registry/rules.json`), active ledger counts by `decision_type` / `field_name`, `decision_applications` outcomes (`10,414`), `decision_index` / `decision_sources` summary, and `review_outcomes` breakdown.
  - **Table S3 (Poliovirus Classification, VDPV 12-Tree Reconciliation & Replicate Hygiene):** Observed class counts (`sequence_metadata.tsv.gz`), GPLN divergence thresholds, 4-tree `IQ-TREE2` parameters & gatekeeper codons, reconciliation action breakdown (`2,752` rows), and replicate-group counts (`581` rows / `213` groups).
  - **Table S4 (Reference Alignments & Pinned Toolchain):** All 6 artifacts (`PV1/2/3`, `POLIO`, `NPEV`, `EV`), stack, rows, total & block widths (`5ncr`/`cds`/`3ncr`), `unsequenced_nt`/`unplaced_nt`, clipping/carried-5.5.0 note, and pinned `MAFFT` / `Infernal` versions.

---

## 5. Target Directory Layout

Strictly separates **authored/locked inputs (`sources/`)** from **deterministically generated outputs**:

```text
scripts/
└── build_methods_docs.py                 # Offline deterministic builder + --fetch-literature + --assemble + --subset-bib + --check

tests/
└── test_methods_docs.py                  # Byte-parity, manifest, DAG acyclicity/closure, BibTeX, CLI, and mutation-tested gates

docs/methods/
├── sources/                              # INPUTS (authored or fetch-locked, version-controlled)
│   ├── snapshot.json                     # Dataset commit, inventory digest, and release input hashes verified at Stage 0
│   ├── graph.json                        # Machine-readable two-scale DAG manifest (Scale 1 blocks, Scale 2 nodes, edges, presets)
│   ├── origin.md                         # Maintainer attribution, dates, and sources for pre-2026 historical claims
│   ├── citation_aliases.tsv              # Audited map of non-PMID references, URLs, dissertations, reports, & non-bib exclusions
│   ├── literature_metadata.json          # Committed offline scholarly metadata lockfile (populated by --fetch-literature)
│   └── templates/                        # Authored Landau & Lifshitz templates with {{token}} bindings (no hardcoded counts)
│       ├── README.md.tmpl
│       ├── presets/
│       │   ├── total-poliovirus.md.tmpl
│       │   └── total-enterovirus.md.tmpl
│       ├── main/                         # Scale 1 one-paragraph abstracts + handoff + disclosures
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
│       └── supplement/                   # Scale 2 DAG nodes (13 computational + 8 curation-process)
│           ├── T01-genbank-acquisition-normalization.md.tmpl
│           ├── T02-sabin-frame-sequence-evidence.md.tmpl
│           ├── T03-carve-partition-transport.md.tmpl
│           ├── T04-typing-classification-linkage-construct.md.tmpl
│           ├── T05-dates-geo-epi-scope.md.tmpl
│           ├── T06-vdpv-lineage-phylo-replicates.md.tmpl
│           ├── T07-alignment-population-segmentation.md.tmpl
│           ├── T08-structural-ncr-cmalign.md.tmpl
│           ├── T09-sabin-anchored-alignments.md.tmpl
│           ├── T10-unified-codon-alignments.md.tmpl
│           ├── T11-provenance-invariants-dictionaries.md.tmpl
│           ├── T12-build-sandbox-release-verification.md.tmpl
│           ├── T13-browser-explorer-algorithms.md.tmpl
│           ├── C01-ledger-rules-queue-governance.md.tmpl
│           ├── C02-review-register-signoff.md.tmpl
│           ├── C03-scope-evc-ascertainment-membership.md.tmpl
│           ├── C04-classification-literature-construct-curation.md.tmpl
│           ├── C05-temporal-epi-curation-policy.md.tmpl
│           ├── C06-vdpv-lineage-curation-note-audit.md.tmpl
│           ├── C07-historical-lineage-human-ai-workflow.md.tmpl
│           └── C08-legacy-retirement-release-transitions.md.tmpl
│
├── README.md                             # GENERATED: Two-scale packet guide, DAG map, journal pairing, CC0/COPE note, CLI recipes
├── methods_manifest.json                 # GENERATED: Provenance lock (release_version, dataset_commit, all input & output SHA-256s)
├── references.bib                        # GENERATED: Formal, sorted, deduplicated BibTeX (PMID/PMC/DOI articles + dissertations + reports)
├── reference_map.tsv                     # GENERATED: Citekey <-> canonical ID <-> PMID/PMCID/DOI <-> active decision & lineage counts
├── presets/                              # GENERATED: Single-paragraph Main presets & topologically assembled Supplemental packets
│   ├── total-poliovirus.md
│   ├── total-poliovirus-supplement.md
│   ├── total-enterovirus.md
│   ├── total-enterovirus-supplement.md
│   └── total-full-stack-supplement.md
├── main/                                 # GENERATED: Rendered Scale 1 abstracts (`M0`–`M7`) + handoff + disclosures
└── supplement/                           # GENERATED: Rendered Scale 2 DAG nodes (`T01`–`T13`, `C01`–`C08`) + `tables.md` (Tables S1–S4)
```

---

## 6. Formal BibTeX (`references.bib`) and Citation Resolution Specification

### 6.1 Audited Citation Inventory (Release `6.0.0` Baseline)

A live audit of active rows in `registry/decisions.tsv` (`7,650` active rows; `7,141` non-empty; `422` distinct non-empty `evidence_reference` strings) and `registry/vdpv_lineage_groups.tsv` (`357` active groups; `221` distinct `key_evidence_references` strings) establishes the exact corpus to resolve (cross-checked against `final/audit/decision_sources.tsv.gz`):

1. **Explicit numeric PMIDs:** `140` unique `PMID:` identifiers in `evidence_reference` / `key_evidence_references`, plus `1` PubMed URL (`http://www.ncbi.nlm.nih.gov/pubmed/11991962`). *(Stage 1 also inspects the `4` PMIDs appearing only inside `decisions.tsv`'s `reason` column to confirm whether each belongs in `citation_aliases.tsv` or is contextual.)*
2. **PMCIDs (deduplicated to PMID):** `48` unique `PMC` identifiers, including `4` PMC-only cells without a co-occurring PMID (`PMC2284416`, `PMC2655595`, `PMC8659190`, `PMC10078846`). During `--fetch-literature`, every PMCID maps via the NCBI PMC ID Converter API so papers cited by PMCID and PMID merge into **one** canonical BibTeX entry.
3. **Explicit DOIs:** `3` DOIs (`10.1056/NEJMoa1008677`, `10.1128/mbio.00669-26`, and `10.3201/eid2810.220847` added on `ON604878` in `6.0.0`). Any DOI resolving to an indexed PMID merges into that PMID's canonical entry (preserving both `pmid` and `doi`); DOIs without a PMID remain DOI-keyed `@article` entries via Crossref metadata.
4. **Dissertations (`@phdthesis`):** `Vollnberg 2008 dissertation (RKI)` (`16` active decisions) — recorded with full bibliographic metadata in `literature_metadata.json` and mapped in `citation_aliases.tsv`.
5. **Named published works cited without numeric IDs (enumerated in `citation_aliases.tsv`):**
   - `MMWR:mm6025a3` (resolve to PMID / MMWR `@article`)
   - *"Twenty-eight years of poliovirus replication in an immunodeficient individual: impact on the global polio eradication initiative"* (Dunn et al. 2015, *PLOS Pathogens*; resolve PMID)
   - *"Detection of unidentified polio sequences isolated from stool specimens of patients of acute flaccid paralysis (AFP) from 2019 to 2022 in Uganda"* (verify publication status via `final/source/normalized_tsv/references.tsv.gz` + PubMed)
   - `Siqueira et al. (2017)` (`MG571844–46`; verify via GenBank `references.tsv.gz` / PubMed)
   - `Cameroon EV-C 5'UTR-VP4 surveillance (PMID Sadeuh-Mba)` & sibling Cameroon rows (verify exact PMID via GenBank `references.tsv.gz`)
   - *"A Sabin 3-derived poliovirus recombinant … homologous with indigenous human enterovirus"* (`CAM2083`; verify via GenBank `references.tsv.gz`)
   - `WHO 43rd Polio IHR Emergency Committee statement (Nov 2025)` (`@techreport` / `@misc`).
6. **Non-bibliography source classes (explicitly classified in `citation_aliases.tsv` / pattern rules so zero strings go unaccounted for):**
   - `genbank_record` (GenBank accessions, source notes, unpublished RKI Berlin / China CDC submissions)
   - `patent` (patent filings such as `KR1020170012566-A`, `JP2017519506-A`, `WO2013095119`, `JP2005224237-A`, `JP2018514566-A`, `JP 1986074585-A`, `WO2009114693` — excluded from scholarly `references.bib` by default unless promoted, while retained in `registry/decisions.tsv`)
   - `internal_audit` (`releases/2.4.1/...`, `c1_construct_reference_resolution.md`, `docs/engineered-full-population-readjudication.md`, `legacy WPV1 reconciliation (D4)`, `origin_unknown review pass`, direct alignment checks, curator notes).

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

# 3. Byte-for-byte staleness and DAG verification against committed docs/methods/
python scripts/build_methods_docs.py --check

# 4. Two-scale consortium packet assembler
#    Scale 1 (Main-Text): concatenates selected 1-paragraph abstracts + handoff (always once)
python scripts/build_methods_docs.py --assemble M0 M1 M3 M4a --tier main [--out FILE]
#    Scale 2 (Supplement): computes topological DAG closure of Scale 2 nodes reachable from Scale 1 blocks
python scripts/build_methods_docs.py --assemble M0 M1 M3 M4a --tier supplement [--closure standard|full] [--with-tables] [--out FILE]
#    Or target explicit Scale 2 node IDs directly:
python scripts/build_methods_docs.py --assemble T04 T06 C04 C06 --tier supplement [--closure standard|full] [--out FILE]

# 5. Cohort-scoped BibTeX extractor (returns only papers informing a study's filtered accessions)
python scripts/build_methods_docs.py --subset-bib accessions.txt --out subset.bib [--summary-tsv subset_refs.tsv]
```

### 7.2 Authoritative Data Bindings

Every template token resolves deterministically from committed repository files:

| Authoritative Source File | Bound Metrics / Values |
|---|---|
| `CITATION.cff` | `release_version`, `release_date`, citation title, author, `commit`, license (`CC0-1.0`) |
| `raw/genbank_query.md` | `query_date` from the unique `Date run` line, normalized to ISO 8601. Fail on missing, malformed, or ambiguous dates. |
| `docs/methods/sources/snapshot.json` | `dataset_commit` (full SHA of the data snapshot), pinned `release_file_manifest.tsv` inventory SHA-256, and verified release input hashes offline; require matching versions in `CITATION.cff` and `build_manifest.json`. Never derive the pin from the builder's current `HEAD`. |
| `docs/methods/sources/graph.json` | Scale 1 block registry, Scale 2 DAG (`requires`/`references`), canonical topological tie-break order, preset definitions, and automatic graph-navigation headers (`Supports`, `Requires`, `References`) injected into rendered nodes. |
| `docs/history.md` & `docs/methods/sources/origin.md` | Evidence for `M7`/`C07` and condensed history in presets. Record sources and attribution for every historical claim. |
| `final/audit/build_manifest.json` | `schema_version`, `schema_sha256`, `code_sha256`, `source_records`, `canonical_rows`, `vouched_records`, `provisional_records`, `excluded_as_non_enterovirus`, `excluded_by_ledger`, `included_by_membership_rescue`, `provenance_rows`, `rules_published`, `decision_applications`, `indexed_decisions`, `decision_source_links`, `decision_citation_pairs`, `review_outcomes`, `curation_queue_records`, `curation_queue_groups`, `missing_collection_dates`, `vdpv_lineage_*` counts, per-column `filled`/`blank`/`declined`, input hashes |
| `final/canonical/sequence_metadata.tsv.gz` & `final/dictionaries/canonical_data_dictionary.tsv` | `engineered_true_rows`, per-class `poliovirus_classification` counts, `polio_untyped_rows`, `npev_untyped_rows`, `collection_date_precision` distribution including `dates_range`, build-measured `input_dependencies` per column |
| `final/alignments/*.provenance.json` | Per-artifact `rows`, `width_nt`, `block_widths` (`5ncr`/`cds`/`3ncr`), `blocks_present`, `stack`, `threads`, `unsequenced_nt_dropped`, `flung_clusters_gapped.codons`, `tool_identity`, artifact SHA-256s |
| `registry/decisions.tsv`, `registry/rules.json`, `registry/toolchain.json`, `registry/review_register.tsv.gz`, `registry/vdpv_lineage_{groups,reconciliation}.tsv` | Active/retired/superseded decision counts, `17` active rule parameters/versions, pinned `mafft`/`infernal` versions, `vdpv_groups`, `vdpv_reconciled_rows`, `reconciliation_action` breakdown, `replicate_rows`, `replicate_groups`, citation links |
| `docs/methods/sources/literature_metadata.json` & `citation_aliases.tsv` | `bib_entry_count`, `bib_article_count`, `bib_dissertation_count`, `bib_report_count`, `active_decisions_with_bib_ref`, rendered `references.bib` and `reference_map.tsv` |

### 7.3 Provenance Stamp (`docs/methods/methods_manifest.json`)

Contains zero timestamps. Records:
- `release_version`, `release_date`, `schema_version`, `dataset_commit`, `inventory_sha256`, `query_date`
- `builder_sha256` (`scripts/build_methods_docs.py`)
- `graph_summary` (`scale1_blocks`, `scale2_computational_nodes`, `scale2_curation_nodes`, `topological_order`)
- `inputs`: SHA-256 of `snapshot.json`, `graph.json`, `raw/genbank_query.md`, `docs/history.md`, `origin.md`, `CITATION.cff`, `build_manifest.json`, `sequence_metadata.tsv.gz`, `canonical_data_dictionary.tsv`, all 6 alignment `.provenance.json` files, `decisions.tsv`, `rules.json`, `toolchain.json`, `review_register.tsv.gz`, `vdpv_lineage_groups.tsv`, `vdpv_lineage_reconciliation.tsv`, `citation_aliases.tsv`, `literature_metadata.json`, and every template file under `docs/methods/sources/templates/`
- `outputs`: SHA-256 of every generated file under `docs/methods/` (excluding `methods_manifest.json` itself).

### 7.4 `--subset-bib` Join Semantics

Accept one accession or `accession.version` per line, TSV/CSV with an `accession` or `version` column, or FASTA headers (first token after `>`). Resolve each input against the pinned canonical table. Validate any supplied version before reducing to the base accession. Reject unknown accessions, version mismatches, and conflicting columns with the offending input locations. Deduplicate valid records.

For each canonical record, take the union of two independent paths:

1. Match `registry/decisions.tsv` on `accession` and `status == active`. Report decisions without an accession separately in the inventory. Never infer a cohort match from free text or `subject_key`.
2. For every assigned canonical `vdpv_lineage_group`, look up exactly one active `registry/vdpv_lineage_groups.tsv` row by `lineage_group_id` and include its `key_evidence_references`, even when there is no direct decision. Fail on missing or ambiguous assigned groups. Unresolved and inapplicable records retain any direct citations.

Deduplicate by canonical work, sort by locked citekey, and count distinct accessions per work. The optional summary TSV distinguishes direct, inherited, and overlapping support. A known record with no scholarly evidence returns an empty bibliography successfully.

---

## 8. Verification and Mutation-Testing Plan (`tests/test_methods_docs.py`)

All tests run offline via `pixi run -e align pytest`:

1. **Byte-for-byte reproducibility:** Run `build_methods_docs.build_all()` into `tmp_path` and assert the exact generated file set and byte-for-byte equality with committed outputs under `docs/methods/`, excluding authored `sources/`.
2. **Manifest hash closure:** Recompute every declared input and output SHA-256 in `docs/methods/methods_manifest.json` and confirm exact bidirectional file coverage under `docs/methods/`.
3. **DAG structural & reachability invariants:** Verify `graph.json` is strictly acyclic (Kahn's topological sort succeeds), every Scale 2 node is reachable from at least one Scale 1 block (zero orphans), every template under `sources/templates/` is registered, every preset's topological closure is deterministic, and `--closure standard` vs. `--closure full` behave as declared on `M3` (`T06 --references--> T09`) and `M6` (`T13 --references--> T09, T10`).
4. **Complete scholarly citation closure:** Scan live active `registry/decisions.tsv` and `registry/vdpv_lineage_groups.tsv`; assert zero unclassified `evidence_reference` strings, cross-check PMID/PMC/DOI extraction against `final/audit/decision_sources.tsv.gz`, and verify 100% presence of every mapped scholarly identifier in `references.bib` and `reference_map.tsv`.
5. **BibTeX structural & citekey invariants:** Verify every citekey matches `^[A-Za-z][A-Za-z0-9_-]*$`, uniqueness, lexicographic sort, balanced braces, mandatory fields per entry type (`@article`, `@phdthesis`, `@techreport`/`@misc`), and zero duplicate PMIDs or DOIs.
6. **Template hygiene:** Scan every rendered markdown file for residual `{{`, `}}`, `TODO`, or `TBD` tokens.
7. **CLI functional tests:** Exercise `--assemble` (`main` and `supplement` tiers, `--closure standard` vs. `--closure full`, `--with-tables`), `--subset-bib` (VDPV accession, `Vollnberg 2008` dissertation accession, multi-PMID accession, zero-literature accession), and `--check`.
   - **Inheritance regression:** Verified on `6.0.0` at Stage 0 (`2,743` resolved records include `249` without direct lineage assignments). Assert that `AJ783722.1` alone returns PMID `15996707` through `PV1-ZAF-2001-2` despite having no direct decision. Test duplicate input and a work reached through both paths for single counting.
8. **Mutation tests (proving every gate fails loudly):**
   - Introduce a cycle or orphan node into `graph.json` → builder fails closed.
   - Inject an unmapped PMID or unclassified free-text string into `evidence_reference` → builder fails closed.
   - Inject an unknown `{{bogus_token}}` into a template → builder fails closed.
   - Mutate one rendered file, delete an expected file, or drop an obsolete extra file in `tmp_path` → `--check` exits non-zero.
   - Remove a required provenance key, alter a pinned input in `snapshot.json`, or supply a conflicting release version → build fails even after regenerating output hashes.
   - Duplicate a PMID, PMCID, or normalized DOI across works → reject the lockfile. Simulate a DOI gaining a PMID and a new key collision → existing citekeys remain unchanged.
   - Remove the inherited citation from the fixture result or misroute its group → independent expected PMID assertion fails.
   - Supply an unknown accession or stale version to `--subset-bib` → extraction fails before writing a partial bibliography.
9. **Repository regression suite:** Run full `pixi run -e align pytest` and `pixi run -e align evgc validate-contracts` to verify `src/`, `final/`, `test_release_integrity.py`, and `test_module_boundaries.py` are unaffected.

---

## 9. Staged Implementation Roadmap

| Stage | Deliverable | Exit Gate |
|---|---|---|
| **Stage 0 — Evidence, Graph & Interface Contracts** | Verify Release `6.0.0` (`47e1e92` / `v6.0.0`) and record its release input hashes and inventory digest in `sources/snapshot.json`; author `sources/graph.json` (locking all 9 Scale 1 blocks, 21 Scale 2 nodes, `requires`/`references` edges, and presets); map every dynamic token to its source field; verify the §7.4 join and §8 `AJ783722.1` inheritance fixture on `6.0.0`; record verified vs. recalled historical claims in `sources/origin.md`. | Reconcile release/query dates, reproduce baseline inheritance counts, validate DAG acyclicity/reachability on `graph.json`, and confirm every planned historical claim has evidence, explicit maintainer attribution, or recorded omission. |
| **Stage 1 — Citation Audit & Literature Lockfile** | Audit all `422` `decisions.tsv` + `221` `vdpv_lineage_groups.tsv` reference strings (plus the `4` `reason`-only PMIDs and cross-check against `decision_sources.tsv.gz`); author `citation_aliases.tsv`; implement `--fetch-literature` in `scripts/build_methods_docs.py`; fetch, deduplicate, and verify `literature_metadata.json` (`140+` PMIDs, `48` PMCs, `3` DOIs, `Vollnberg 2008` dissertation, MMWR, named papers, WHO report). | 100% of active reference strings classified; zero duplicate PMID/PMC/DOI entries; all citekeys valid, persistent, and collision-free. |
| **Stage 2 — Deterministic Builder, DAG Assembler & Tables** | Implement `--build`, `--check`, `--assemble` (with `--closure standard|full` topological sort and auto-generated graph navigation headers), `--subset-bib`, dynamic token extraction, `references.bib` & `reference_map.tsv` renderers, Tables `S1`–`S4` generator, and `methods_manifest.json`. | Offline rebuild into `tmp_path` is byte-identical across repeated runs with zero network access; DAG tests pass on stub templates. |
| **Stage 3 — Landau & Lifshitz Two-Scale Templates** | Author Scale 1 abstract templates (`M0`–`M7`, `presets/total-{poliovirus,enterovirus}`, `handoff-template`, `data-availability-and-ai-disclosure`), Scale 2 re-implementable technical (`T01`–`T13`) and curation (`C01`–`C08`) templates, and `README.md.tmpl`. Audit Scale 1 prototypes against provisional word budgets & traveling caveats, and audit every Scale 2 node against the **re-implementability without code** bar. | Both rendered Total presets and full-stack supplement pass claim-accuracy, conciseness, and re-implementability audits; zero hardcoded counts. |
| **Stage 4 — Full Build, Verification & Root Pointer** | Run `--build` to generate `docs/methods/`; implement `tests/test_methods_docs.py` (including DAG & mutation tests); add a concise 2-line pointer in root `README.md` to `docs/methods/README.md`. | Full `pixi run -e align pytest` and `pixi run -e align evgc validate-contracts` pass cleanly. |
| **Stage 5 — Maintainer Review & Merge** | Review rendered Scale 1 presets, DAG closure outputs (`--assemble` standard vs. full), sample Scale 2 re-implementability nodes, `M7`/`C07` 2015–2026 attribution, and `--subset-bib` output with Mike; merge into `main`. | Maintainer sign-off; clean PR merge. |

---

## 10. Minor Edge Cases to Settle During Stage 0 / Stage 1

1. **Patent citations (`KR1020170012566-A`, `WO2013095119`, etc.):** Planned default is to classify them explicitly as `patent` in `citation_aliases.tsv` and exclude them from scholarly `references.bib` (since GenBank `PAT` deposits carry them natively), while keeping them queryable in `registry/decisions.tsv`. Easy to switch to `@misc` BibTeX entries in Stage 1 if preferred.
2. **Four PMIDs appearing only in `decisions.tsv`'s `reason` text:** Stage 1 inspects all four (and compares against `final/audit/decision_sources.tsv.gz`, which scans `evidence_reference`, `reason`, and `notes`) to determine whether each is load-bearing or incidental context.
3. **Root `README.md` pointer:** Planned default in Stage 4 is to add a 2-line *"Describing this dataset in manuscripts"* link to `docs/methods/README.md` under Licensing and citation.
