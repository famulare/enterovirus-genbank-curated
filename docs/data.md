# Data guide (Release 6.0.0, Schema 4.0.0)

Release **6.0.0** uses schema **4.0.0** and the May 7, 2026 GenBank snapshot. Every included sequence has one row in [`final/canonical/sequence_metadata.tsv.gz`](../final/canonical/sequence_metadata.tsv.gz) keyed by `version` (`accession.version`), paired with its nucleotide sequence in [`final/canonical/sequences.fasta.gz`](../final/canonical/sequences.fasta.gz).

## Coverage and interpretation

The GenBank search was deliberately broad to recover potentially misclassified polioviruses. The archive contains 16,838 records explicitly labeled EV-C, compared with 16,847 in a [retrospective NCBI Nucleotide search through May 7, 2026](https://github.com/famulare/enterovirus-genbank-curated/issues/13) (exact accession overlap unverified). Coverage outside EV-C is incomplete: absence from this collection cannot establish absence from GenBank, and frequencies in this selected sample cannot estimate genus-wide prevalence.

Poliovirus records (10,089 rows) received intensive human curation (`curation_status=vouched`); non-polio records (14,216 rows) carry `curation_status=provisional`. Because the initial batch designation applied at group level, `vouched` indicates batch-level curation coverage rather than guaranteed individual sign-off on every field; consult the provenance and decision audit tables for field-level evidence.

## Schema 4.0.0: 28 canonical columns

The canonical table contains **28 columns** cleanly partitioned into two disjoint sets:

- **12 transported columns** (carried directly from GenBank source records, with closed-form parsing for `country` and `admin1`): `accession`, `version`, `sequence_sha256`, `sequence_length_nt`, `ncbi_taxid`, `organism_name`, `isolate_name`, `strain_name`, `host_name`, `country`, `admin1`, `biosample_accession`.
- **16 projected columns** (computed by bound rules in [`registry/rules.json`](../registry/rules.json), each emitting one row per record in [`final/audit/projection_provenance.tsv.gz`](../final/audit/projection_provenance.tsv.gz)): `locality`, `collection_date`, `collection_date_precision`, `collection_year_earliest`, `collection_year_latest`, `virus_group`, `virus_type`, `poliovirus_classification`, `engineered_or_construct`, `sample_origin`, `surveillance_stream`, `specimen_type`, `sequence_scope`, `curation_status`, `vdpv_lineage_group`, `vdpv_lineage_group_status`.

### Harmonized missingness

Schema 4.0.0 applies one consistent missingness contract across all columns:

- **`""` (blank)** means missing, undetermined, declined, or not populated for that row (e.g. `locality` without sub-admin1 detail, `collection_year_earliest`/`collection_year_latest` on non-range dates, `poliovirus_classification` and `vdpv_lineage_group` outside their scopes, and `sample_origin`/`surveillance_stream`/`specimen_type` when undetermined).
- **`not_applicable`** is used only in controlled enum columns that explicitly distinguish out-of-scope records from unresolved ones: `sequence_scope` (all 14,216 non-polio records) and `vdpv_lineage_group_status` (non-VDPV or engineered records).
- **`NA`** (literal string) is used only in `collection_date_precision` when `collection_date` is blank. Preserve the literal string `"NA"` on import (e.g., pass `na_values=[]` / `keep_default_na=False` in pandas or `na = ""` in R) so it is not coerced to a null value.

## Non-independence and provenance filtering

Normalized columns in a curated database are not statistically independent of each other or of the nucleotide sequence. For example, `poliovirus_classification` uses VP1/capsid nucleotide divergence against Sabin references, `virus_group` can use capsid amino-acid membership, and `vdpv_lineage_group` can propagate across same-isolate siblings. Analysts training models or testing hypotheses must decide which upstream inputs are admissible for their analysis.

Schema 4.0.0 documents this dependency structure directly in two places:

1. **Column-level `input_dependencies`:** [`final/dictionaries/canonical_data_dictionary.tsv`](../final/dictionaries/canonical_data_dictionary.tsv) includes an `input_dependencies` column listing the semicolon-separated upstream input classes (`record`, `qualifier`, `sequence`, `sequence_evidence`, `ledger`, `derived`, `identifier`, `review_register`) that contributed to each column. For the 16 projected columns this is measured directly from each build's `projection_provenance.tsv.gz`; for the 12 transported columns it reflects their declared source provenance (`record`, `sequence`, or `qualifier`).
2. **Row-level filtering via `projection_provenance.tsv.gz`:** Every projected cell carries a machine-readable `source_field` prefix identifying its exact upstream origin on that row:
   - `qualifier:<name>` — GenBank source feature qualifier (e.g., `qualifier:collection_date`, `qualifier:geo_loc_name`).
   - `record:<field>` — GenBank record-level field (e.g., `record:organism_name`, `record:definition`, `record:division`).
   - `ledger:<field>` — active human curation decision in [`registry/decisions.tsv`](../registry/decisions.tsv) (always accompanied by `manual_override=TRUE`).
   - `evidence:<field>` — sequence-derived evidence measured from the nucleotide payload (e.g., `evidence:divergence_pct`, `evidence:capsid_aa_distance_pct`).
   - `derived:<field>` — another canonical/derived field (e.g., `derived:virus_group`, `derived:poliovirus_classification`, `derived:vdpv_lineage_group`).
   - `identifier:<convention>` — date extracted from a surveillance isolate/strain identifier.
   - `review_register` — review status carried forward from [`registry/review_register.tsv.gz`](../registry/review_register.tsv.gz).
   - `""` (blank) — no decisive input existed (`unresolved_reason` is non-blank and `evidence_basis=unresolved`, or an out-of-scope determined blank).

To exclude sequence-derived or ledger-curated values for a field, filter `final/audit/projection_provenance.tsv.gz` to the desired `canonical_field`, join to `sequence_metadata.tsv.gz` on `version` (or reshape canonical metadata into long form first), and filter on `source_field`, `evidence_basis`, and `manual_override`.

## Records and dates

Use `version` to identify a specific GenBank record; `accession` alone can refer to a different revision. Multiple rows can represent the same specimen or patient; consult `isolate_name`, `biosample_accession`, and provenance before treating rows as independent observations.

`collection_date_precision` is `day`, `month`, `year`, `range`, or `NA` according to what the evidence supports, and `collection_date` matches that precision (`2020-12-24`, `2014-01`, `2014`, or blank for `NA`). For `range`, `collection_date` holds the floor-of-mean midpoint year and `collection_year_earliest` / `collection_year_latest` hold the interval endpoints. Curated dates never inherit month or day components from the deposited value they replace; the deposited GenBank string remains unmodified in `final/source/`.

Five records have precision-preserving curated collection dates in 6.0.0:

- **Senegal, `ON604878.1`** (`ENV-SEN-DAK-PIK-KHO-20-215`): GenBank deposits `2021`; curated as `2020-12-24` (`day`) from [Faye et al. (2022)](https://doi.org/10.3201/eid2810.220847) via isolate-name matching (`KHO` site, sole 2020 sewage record in `ON604861`–`ON604950`).
- **Brazil, `KU198435.1`**: GenBank deposits `Jan-2015`; curated as `2014-01` (`month`) from [Cassemiro et al. (2016)](https://pmc.ncbi.nlm.nih.gov/articles/PMC4809597/).
- **Israel, `OR537385.1`, `OR537386.1`, `OR537392.1`**: GenBank deposits `02-Aug-2002` while their isolate names encode `2AUG22` within the 2022–2023 Israel MoH submission block; curated as `2022-08-02` (`day`).

### Worked provenance trace (`OR537385.1`)

To trace a curated field from canonical output back to its source evidence:

1. **Canonical row** (`final/canonical/sequence_metadata.tsv.gz`): `version=OR537385.1` reports `collection_date=2022-08-02` and `collection_date_precision=day`.
2. **Projection provenance** (`final/audit/projection_provenance.tsv.gz`): both `(OR537385.1, collection_date)` and `(OR537385.1, collection_date_precision)` record `source_field=ledger:collection_date_curated`, `source_value=2022-08-02`, `manual_override=TRUE`, and winning rules `R-DATE-2` / `R-DATE-PRECISION-2` (defined in `final/audit/rules.tsv.gz`).
3. **Decision application** (`final/audit/decision_applications.tsv.gz`): `accession=OR537385` links to `decision_id=D-205929d7f004` (`registry_field=collection_date_curated`) with `application_status=applied_changed` on `collection_date` (`value_without_decision=2002-08-02`, `final_value=2022-08-02`) and `application_status=applied_unchanged` on `collection_date_precision` (`day` → `day`).
4. **Ledger and citation index** (`registry/decisions.tsv` and `final/audit/decision_index.tsv.gz`): the `D-205929d7f004` row gives the curator rationale, evidence basis, and confirmation metadata.
5. **Unmodified source** (`final/source/normalized_tsv/feature_qualifiers.tsv.gz`): preserves the deposited `/collection_date` (`02-Aug-2002`) and `/isolate` (`12500LB_2AUG22_MatashMeiShemesh`).

## Annotation to the historical record

**`PV1-ISR-2024-1`** — the original curator note asserts monophyly across all four phylogenetic trees, whereas the shipped reconciliation evidence records `masked_tree_extra_tips=1` (moving the reconciliation action to the low-support caveat). The original note is preserved verbatim and followed by a model-signed annotation (directed by the curator) in [`registry/vdpv_lineage_groups.tsv`](../registry/vdpv_lineage_groups.tsv), [`registry/vdpv_lineage_reconciliation.tsv`](../registry/vdpv_lineage_reconciliation.tsv), and the corresponding `final/audit/` tables. Group membership is unaffected.

[`scripts/audit_note_claims.py`](../scripts/audit_note_claims.py) audits all 109 quoted support figures and monophyly claims across both lineage registry tables against the shipped numerical values and records 16 findings in [`docs/v6-note-claim-audit.tsv`](v6-note-claim-audit.tsv), enforced by `tests/test_note_claims.py`. Always use the numerical columns in the shipped audit tables rather than prose notes for quantitative values.

## Field definitions

Every table in `final/` is documented in one of the four authoritative dictionaries:

| Question | Authoritative dictionary |
|---|---|
| Canonical column meanings, types, missingness, and measured `input_dependencies` | [`final/dictionaries/canonical_data_dictionary.tsv`](../final/dictionaries/canonical_data_dictionary.tsv) |
| Controlled vocabulary labels and definitions | [`final/dictionaries/controlled_vocabularies.tsv`](../final/dictionaries/controlled_vocabularies.tsv) |
| Audit, provenance, alignment, manifest, and curation-queue columns | [`final/dictionaries/audit_data_dictionary.tsv`](../final/dictionaries/audit_data_dictionary.tsv) |
| Normalized GenBank source tables and columns | [`final/dictionaries/source_schema_dictionary.tsv`](../final/dictionaries/source_schema_dictionary.tsv) |
