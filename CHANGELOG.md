# Dataset changelog

The [release index](RELEASES.md) links to exact snapshots. All versions through
5.5.0 use the same May 2026 GenBank download. Changes in record counts reflect
changes in inclusion criteria or curation. The non-polio records came from a
poliovirus search, so their frequencies cannot describe the genus as a whole.

## 6.0.0

Release **6.0.0** introduces **schema 4.0.0** over the May 7, 2026 GenBank snapshot (24,305 canonical records, 28 columns), tightening scope documentation, provenance semantics, missingness conventions, and release verification:

- **Enterovirus C (EV-C) scope clarity (Issue #13):** Repository documentation, citation metadata, and the browser explorer now state explicitly that the dataset covers EV-C nearly comprehensively by count (with intensive human review of poliovirus records) and that coverage outside EV-C is incomplete.
- **Clean provenance contract & schema 4.0.0 (Issue #16):** Every projected cell in `final/audit/projection_provenance.tsv.gz` now carries a typed `source_field` prefix (`qualifier:`, `record:`, `ledger:`, `evidence:`, `derived:`, `identifier:`, `review_register`, or blank), a non-blank `evidence_basis`, and an accurate `manual_override` flag reflecting whether a ledger decision governed the value. `locality` is strictly projected (12 transported + 16 projected = 28 canonical columns).
- **Harmonized missingness:** Non-poliovirus records emit `sequence_scope=not_applicable` (14,216 rows; previously `unknown`), blank `sample_origin` when undetermined outside poliovirus (2,241 rows; previously `unknown`), and blank `surveillance_stream` when undetermined outside poliovirus (10,900 rows; previously `not_applicable`).
- **Measured `input_dependencies`:** `final/dictionaries/canonical_data_dictionary.tsv` drops `ml_utility` and `ml_leakage_risk` and adds `input_dependencies`, showing which upstream input classes contribute to each canonical column. All published tables now have complete dictionary coverage.
- **Precision-preserving date corrections:** Five collection dates are corrected at the precision their sources support: `KU198435.1` (`2014-01`, `month`), `ON604878.1` (`2020-12-24`, `day`), and `OR537385.1`, `OR537386.1`, `OR537392.1` (`2022-08-02`, `day`). `PV2-NIE-JIS-1`'s measured `represented_first_year` updates from 2021 to 2020. `collection_date_curated` is validated against the Gregorian calendar, and curated dates never inherit finer parts from the deposited value they replace.
- **PV1-ISR-2024-1 note annotation & claim audit:** Preserves the historical curator note verbatim with a model-signed annotation reconciling it against `masked_tree_extra_tips=1`, accompanied by `scripts/audit_note_claims.py` and `docs/v6-note-claim-audit.tsv`.
- **Slim `final/` layout, 17 live rules & external-anchor verification:** Consolidates `decision_index.tsv.gz`, `decision_sources.tsv.gz`, and `review_outcomes.tsv.gz` into `final/audit/` (retiring `final/provenance/` and redundant transport/vouched tables), retires the legacy 2.4.1 `audit/sequence_evidence.tsv.gz` table and backbone/addon alignment heuristic (leaving 70 files in `final/`), moves the review register to `registry/review_register.tsv.gz` with `evgc refresh-review-register`, trims `registry/rules.json` to the 17 rules actually executed by the pipeline, authenticates `raw/` directly from `raw/raw_manifest.json`, and adds `evgc verify-release`, `scripts/stage_release.py`, and `scripts/install_release.py`.
- **Browser explorer cleanup (`site/`):** Simplifies the landing header and methods section, aligns `Vouched` wording with `docs/data.md`, and removes the obsolete client-side data-quality error-log block.
- **Alignments carried forward:** Preserves the verified 5.5.0 alignment files (24 files); retiring the legacy `backbone`/`addon` heuristic means future `evgc alignment-build` runs route all coding sequences through the unified backbone pass rather than reproducing the carried 5.5.0 tier split. See [`docs/reproducibility.md#carried-alignments-and-retired-backboneaddon-split`](docs/reproducibility.md#carried-alignments-and-retired-backboneaddon-split).

## 5.5.0

Two new columns identify a curated lineage group and its status in this
release. A singleton has one record in this dataset. The label says nothing
about how many infections occurred. A blank group identifier can mean either
an unresolved assignment or a record outside the scope of grouping. Check
`vdpv_lineage_group_status` to distinguish them.

Compared with 5.4.0, 459 classification values, 131 collection dates,
111 date precision values and one construct flag changed. These counts are
per field and can overlap. The sequence files and alignments are unchanged.
[Group and record audit tables](final/audit/) document the assignments.

## 5.4.0

The type column gained values for 324 previously untyped poliovirus records.
The corresponding records entered the per-serotype alignments. The total
number of records stayed the same.

## 5.3.0

Two records moved from the non-polio to the poliovirus group. Their review
status, scope, classification, sample origin and surveillance stream also
changed. The pooled alignments changed with the group assignments.

## 5.2.0

Two records previously labeled `Sabin` now carry the classification
`defective-interfering particle`. For these records the classification
describes particle type, even though their lineage is known.

## 5.1.0

Ten previously blank classifications gained the value
`defective-interfering particle`.

## 5.0.0

The initial snapshot restored `sequence_scope` from submitted annotations,
recovered missing collection years and types, and removed three records that
represented laboratory conversions. Scope describes the submitted annotation.
It cannot establish how much sequence a record covers.

Further revisions under the same version changed 19 classifications, two
sample origins and one construct flag relative to the initial snapshot.
They also changed alignments. Cite the commit when referring to 5.0.0.

## 4.1.0

A review of individual records changed 11 classifications. Two other
classifications confirmed during this review were subsequently reversed in
the revisions to 5.0.0.

## 4.0.0

The public pipeline's results became the contents of `final/`. The project
also replaced the original alignments. Group assignments for 1,379 records
came from the 2.4.1 table. The ledger identifies these decisions with
`upstream_partition_projection_2026-08-01`. Two were later superseded.

## 3.x metadata releases

These intermediate results were published alongside the original dataset.
The [release index](RELEASES.md#intermediate-metadata-releases) identifies the
correct directory for each one.

- **3.3.0** extended classification and group assignments to records that
  earlier rules left unresolved. The recorded evidence distinguishes values
  inferred from related records from values supported by the record itself.
- **3.2.0** applied existing classification decisions to group membership
  for 259 records and added audit tables for rules and classification evidence.
- **3.1.0** added 23 records that the previous inclusion criteria missed.
- **3.0.0** introduced metadata generated from the public archive and curation
  registries. Some previously assigned values became blank where the available
  evidence was insufficient. The construct flag changed substantially.
  `sequence_scope` was empty through 4.1.0.

## 2.x imported releases

- **2.4.1** corrected classifications and sampling metadata, including
  inconsistencies between identical deposits. This is the historical
  comparison dataset for the public rewrite.
- **2.3.0** added the earliest and latest possible collection years. For
  interval dates the reported year is a derived midpoint. The update removed
  245 non-polio records and improved type and date metadata.
- **2.1.5** was the first dataset in this repository. Its data and alignments
  came from the earlier private pipeline.
