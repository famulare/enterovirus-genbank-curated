## T11. Typed Provenance, Cross-Column Invariants, Dictionaries, and Schema 4.0.0 Contract

> **Node:** `T11` (`computational`) | **Supports:** `M0` | **Requires:** `T03`, `C01`, `C02` | **References:** none

### Field-Level Provenance (`final/audit/projection_provenance.tsv.gz`)

Every projected cell (`16` projected columns × `24,305` canonical rows = `388,880` rows) is emitted via `derive/outcome.py` with the exact 10-column header:

`accession`, `version`, `canonical_field`, `final_value`, `source_field`, `source_value`, `winning_rule_id`, `evidence_basis`, `manual_override`, `unresolved_reason`.

- **Cell identity and companion joins:** Each cell is keyed by `(version, canonical_field)`. Rule versions ship in `final/audit/rules.tsv.gz`, joined on `projection_provenance.winning_rule_id = rules.rule_id`. Ledger applications ship in `final/audit/decision_applications.tsv.gz` (joined on `accession` and `canonical_field`) and `final/audit/decision_index.tsv.gz`. Because `decision_applications.tsv.gz` retains historical outcomes—`59` canonical `(accession, canonical_field)` pairs carry multiple application rows (e.g., `CS406483` has two superseded classification decisions and one value-changing decision)—analysts must filter on `application_status` before treating a decision as current. A current decision need not be unique for a given cell: even after removing retired and superseded outcomes, two current `applied_unchanged` entries can share one `(accession, canonical_field)` pair (e.g., `KP793687` carries both `serotype` and `confirmed_serotype` entries for type 1), so joins must deduplicate before counting observations.
- **Blanks vs. refusals:** The file carries no `outcome_status` column; distinguish an assigned value, a refusal/decline, and an out-of-scope blank by inspecting `final_value`, `evidence_basis`, and `unresolved_reason`.
- **Analytical independence warnings:** Neither `manual_override=FALSE` nor immediate `source_field` alone establishes independence of a label from sequence or from another curated field. First, in Release 6.0.0, `247` text-refined VDPV calls (`vdpv_refinement_in_record_text`) and `22` attested low-divergence calls (`transmission_or_host_attestation_over_sabin_like`) record `source_field = record:definition` even though a Sabin divergence measurement entered the branch, and `188` automatic sibling calls (`isolate_linked_inference`) record `qualifier:isolate` or `qualifier:strain`—all with `manual_override=FALSE`. Second, as documented in `T03`, for `2,662` records the curators' classification decision also established poliovirus membership (`entailed_by_classification_decision`), so membership provides no independent corroboration of those classifications.

### Mechanical Invariants vs. Release Checks

Separate row-level mechanical checks in `validation/invariants.py` from cross-file release parity checks:

- **Provenance contract invariants (`validation/invariants.py::assert_provenance_contract_invariants`):** Enforces five row-level checks across every provenance row: (1) `evidence_basis` is non-blank; (2) `(unresolved_reason != "") == (evidence_basis == "unresolved")` with `final_value == ""`; (3) `(manual_override == "TRUE") == source_field.startswith("ledger:")`; (4) every non-blank `source_field` equals `"review_register"` or starts with an allowed typed prefix (`qualifier:`, `record:`, `ledger:`, `evidence:`, `derived:`, `identifier:`) and never equals `canonical_field`; (5) every non-unresolved `evidence_basis` is declared by its winning rule.
- **Cross-table and release checks (`validation/invariants.py`, `oracle/release.py`, `build.py`):** Enforce controlled-vocabulary membership, partition and date-precision coupling (`collection_date_precision == "NA"` iff `collection_date == ""`; `collection_year_earliest` and `collection_year_latest` populated for interval records), and cross-file ordering. In release 6.0.0, the 24,305 versions marked `canonical_included = TRUE` in `final/audit/record_disposition.tsv.gz` occur in the same order in `sequence_metadata.tsv.gz`, `sequences.fasta.gz`, and `review_outcomes.tsv.gz`. The disposition table also records the 1,422 exclusions (25,727 rows total).

### Dictionaries and Schema 4.0.0 Contract (`export/dictionaries.py`)

Four dictionaries ship under `final/dictionaries/`:
- `canonical_data_dictionary.tsv`: all 28 columns with `nonempty_count`, `row_count`, and `input_dependencies`. The `input_dependencies` column reports grouped **source classes** computed by `_dependency_class` from immediate `source_field` prefixes for projected fields and from a declared mapping for transported fields; these classes are coarser than raw `source_field` and measure direct computational inputs rather than transitive scientific independence.
- `source_schema_dictionary.tsv` and `audit_data_dictionary.tsv`: normalized source and audit schemas with `row_count`.
- `controlled_vocabularies.tsv`: closed enums and open-vocabulary definitions.

Schema compatibility is locked via `schema_sha256` (`509c0e1e5416d865eecec3620091afe1dd85580a5ed6cb7a7df0ec2f7b847904`).
