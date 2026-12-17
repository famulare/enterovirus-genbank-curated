## T11. Typed Provenance, Cross-Column Invariants, Dictionaries, and Schema 4.0.0 Contract

> **Node:** `T11` (`computational`) | **Supports:** `M0` | **Requires:** `T03`, `C01`, `C02` | **References:** none

### Field-Level Provenance (`final/audit/projection_provenance.tsv.gz`)

Every projected cell (`16` projected columns × `24,305` canonical rows = `388,880` rows) is emitted via `derive/outcome.py` with the exact 10-column header:

`accession`, `version`, `canonical_field`, `final_value`, `source_field`, `source_value`, `winning_rule_id`, `evidence_basis`, `manual_override`, `unresolved_reason`.

- **Cell identity and companion audit tables:** Each cell is keyed by `(version, canonical_field)`. Rule versions ship in `final/audit/rules.tsv.gz` (joined on `winning_rule_id`); ledger `decision_id` links ship in `final/audit/decision_applications.tsv.gz` and `final/audit/decision_index.tsv.gz`.
- **Blanks vs. refusals:** The file carries no `outcome_status` column; distinguish an assigned value, a refusal/decline, and an out-of-scope blank by inspecting `final_value`, `evidence_basis`, and `unresolved_reason`.
- **Analytical independence warning:** Neither `manual_override=FALSE` nor immediate `source_field` alone establishes independence of a classification from sequence. In Release 6.0.0, `247` text-refined VDPV calls (`vdpv_refinement_in_record_text`) and `22` attested low-divergence calls (`transmission_or_host_attestation_over_sabin_like`) record `source_field = record:definition` even though a Sabin divergence measurement entered the branch, and `188` automatic sibling calls (`isolate_linked_inference`) record `qualifier:isolate` or `qualifier:strain`—all with `manual_override=FALSE`. Analysts testing sequence-based hypotheses must inspect `evidence_basis` alongside `source_field`.

### Cross-Column Invariants (`validation/invariants.py`)

`validation/invariants.py` enforces relational and semantic invariants before release:

1. **Key and row parity:** 1-to-1 accession/version parity across `sequence_metadata.tsv.gz`, `sequences.fasta.gz`, `record_disposition.tsv.gz` (carved subset), and `review_outcomes.tsv.gz`; zero duplicate keys; sorted lexicographic order.
2. **Partition and vocabulary closure:** Every non-blank controlled value belongs to `final/dictionaries/controlled_vocabularies.tsv`; `poliovirus_classification` is blank for all non-polio rows; `sequence_scope == "not_applicable"` iff `virus_group == "non_polio_enterovirus"`; `vdpv_lineage_group` is non-blank only when `vdpv_lineage_group_status` is `grouped` or `singleton` and `engineered_or_construct == FALSE`.
3. **Temporal and provenance coupling:** `collection_date_precision == "NA"` iff `collection_date` is blank; `collection_year_earliest` and `collection_year_latest` are populated for interval records (`collection_date_precision == "range"`); every `(version, canonical_field)` cell across the 16 projected columns has exactly one row in `projection_provenance.tsv.gz`.

### Dictionaries and Schema 4.0.0 Contract (`export/dictionaries.py`)

Four dictionaries ship under `final/dictionaries/`:
- `canonical_data_dictionary.tsv`: all 28 columns with `nonempty_count`, `row_count`, and build-measured `input_dependencies` (the immediate union of observed `source_field` values across all rows—measuring direct computational inputs rather than transitive scientific independence).
- `source_schema_dictionary.tsv` and `audit_data_dictionary.tsv`: normalized source and audit schemas with `row_count`.
- `controlled_vocabularies.tsv`: closed enums and open-vocabulary definitions.

Schema compatibility is locked via `schema_sha256` (`509c0e1e5416d865eecec3620091afe1dd85580a5ed6cb7a7df0ec2f7b847904`).
