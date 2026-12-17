## T11. Typed Provenance, Cross-Column Invariants, Dictionaries, and Schema 4.0.0 Contract

> **Node:** `T11` (`computational`) | **Supports:** `M0` | **Requires:** `T03`, `C01`, `C02` | **References:** none

### Typed Field-Level Provenance (`projection_provenance.tsv.gz`)

Every projected column (`16` columns × `24,305` rows = `388,880` provenance records) is emitted via `derive/outcome.py` as a typed outcome rather than an untracked string:

- **Outcome states:** `assigned` (rule or ledger produced a value), `declined` (evidence ambiguous, malformed, or insufficient; value forced blank), or `not_applicable` (out of partition/scope; e.g., `poliovirus_classification` on NPEV).
- **Recorded provenance fields:** `accession`, `field_name`, `rule_id`, `rule_version`, `decision_id` (populated when an active ledger override applied), `outcome_status`, `source_field` (GenBank/canonical inputs consulted), and `evidence_basis` (rule branch identifier). Downstream analysts auditing circularity or data leakage filter on `source_field` and `evidence_basis` directly.

### Cross-Column Invariants (`validation/invariants.py`)

Before any release is written, `validation/invariants.py` enforces deterministic relational and semantic invariants across all canonical and audit tables:

1. **Key & row integrity:** Exact 1-to-1 accession/version parity across `sequence_metadata.tsv.gz`, `sequences.fasta.gz`, `record_disposition.tsv.gz` (carved subset), and `review_outcomes.tsv.gz`; zero duplicate keys; sorted lexicographic order.
2. **Partition & vocabulary closure:** Every non-blank value in a controlled column belongs to `final/dictionaries/controlled_vocabularies.tsv`; `poliovirus_classification` is blank for all `non_polio_enterovirus` rows; `sequence_scope == "not_applicable"` iff `virus_group == "non_polio_enterovirus"`; `vdpv_lineage_group` is non-blank only when `vdpv_lineage_group_status` is `grouped` or `singleton` and `engineered_or_construct == FALSE`.
3. **Date & provenance consistency:** `collection_date_precision == "NA"` iff `collection_date` is blank; `collection_date_range` is non-blank iff `collection_date_precision == "range"`; every `(accession, field_name)` cell in the 16 projected columns has exactly one row in `final/audit/projection_provenance.tsv.gz`.

### Dictionaries and Schema 4.0.0 Contract (`export/dictionaries.py`)

Four machine-readable dictionaries ship under `final/dictionaries/`:
- `canonical_data_dictionary.tsv`: all 28 columns with `nonempty_count` and build-measured `input_dependencies` (the immediate union of observed `source_field` values across all rows—measuring direct computational inputs rather than transitive scientific independence).
- `source_schema_dictionary.tsv` and `audit_data_dictionary.tsv`: normalized source and audit table schemas with `row_count`.
- `controlled_vocabularies.tsv`: closed enums and open-vocabulary definitions (neither `nonempty_count` nor `row_count`).

Schema compatibility is locked via `schema_sha256` (`509c0e1e5416d865eecec3620091afe1dd85580a5ed6cb7a7df0ec2f7b847904`).
