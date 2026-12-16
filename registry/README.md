# Curation registry contract

The `registry/` directory holds every human-maintained curation input, deterministic rule specification, review register, dictionary prose table, and JSON Schema consumed by the pipeline. Generated files under `final/audit/` and `final/dictionaries/` are release outputs and must never be edited by hand.

See the [data guide](../docs/data.md#field-definitions) for the four published dictionaries in `final/dictionaries/`.

## Registry files

| File or directory | Role | Schema / validator |
|---|---|---|
| [`decisions.tsv`](decisions.tsv) | Sole authoritative ledger of human curation assertions (uncompressed UTF-8 TSV) | [`schemas/decisions.schema.json`](schemas/decisions.schema.json) (`evgc validate-ledger`) |
| [`rules.json`](rules.json) | 17 active deterministic derivation and threshold rules with declared parameters | [`schemas/rules.schema.json`](schemas/rules.schema.json) (`evgc validate-contracts`) |
| [`review_register.tsv.gz`](review_register.tsv.gz) | Version-agnostic review status register (`version`, `curation_status`, `inputs_sha256`, `reviewed_release`; accession is derived from `version`) | Loaded fail-closed by `export/review.py` |
| [`vdpv_lineage_groups.tsv`](vdpv_lineage_groups.tsv) | Immutable, classification-neutral VDPV emergence and longitudinal patient lineage catalog | [`schemas/vdpv_lineage_groups.schema.json`](schemas/vdpv_lineage_groups.schema.json) |
| [`vdpv_lineage_reconciliation.tsv`](vdpv_lineage_reconciliation.tsv) | Per-tree phylogenetic reconciliation records for VDPV lineage groups | [`schemas/vdpv_lineage_reconciliation.schema.json`](schemas/vdpv_lineage_reconciliation.schema.json) |
| [`dictionaries/`](dictionaries/) | Declared prose definitions (`canonical_fields.tsv`, `audit_fields.tsv`, `controlled_vocabularies.tsv`, `source_fields.tsv`) merged with build-measured counts and `input_dependencies` | `tests/test_dictionary_coverage.py` |
| [`alignment_seeds/`](alignment_seeds/) | Hash-pinned NCR covariance models and clade exemplars | `evgc alignment-verify-seeds` |
| [`toolchain.json`](toolchain.json) | Pinned native aligner versions (`mafft`, Infernal) | `evgc alignment-toolchain` |
| [`legacy/`](legacy/) | Hash-pinned historical CSVs preserved as read-only provenance (refused by the build input guard) | [`legacy/README.md`](legacy/README.md) |

## Decision ledger (`decisions.tsv`)

`decisions.tsv` is an uncompressed UTF-8 TSV with 14 required columns in fixed order:

```text
decision_id  decision_type  subject_key  accession  field_name  new_value  reason
evidence_reference  confirmed_by  source_artifact  status  effective_from  effective_through  notes
```

### Contract rules

- **Stable IDs:** `decision_id` (`D-<lowercase hex>`) is derived from `(decision_type, subject_key, field_name, new_value)` and does not hash `source_artifact`, so file reorganizations never rehash decision IDs.
- **No ASCII double quotes:** Curator text uses typographic quotes (`“ ”`) rather than ASCII `"` so naive tab-splitting (`cut -f`, `awk -F'\t'`) and RFC 4180 CSV readers agree identically. Enforced on every read.
- **Status vocabulary:**
  - `active` — governing assertion applied by the build.
  - `superseded` — prior assertion contradicted and overturned by a newer decision.
  - `retired` — withdrawn from force without contradiction (e.g., redundant duplicate).
- **Ordering and conflicts:** Rows are sorted by `(decision_type, subject_key, field_name, decision_id)`. Row order never controls precedence. Two `active` assertions for the same `(subject_key, field_name)` fail closed. Mutually exclusive cross-field assertions (such as simultaneous active `collection_year_curated` and `collection_date_curated` on the same subject) also fail closed.
- **Date override validation:** `collection_year_curated` requires a four-digit year; `collection_date_curated` requires a Gregorian-valid ISO year (`YYYY`), month (`YYYY-MM`), or day (`YYYY-MM-DD`). Both constraints are enforced directly from [`schemas/decisions.schema.json`](schemas/decisions.schema.json).
- **Verbatim provenance:** `reason`, `evidence_reference`, and `confirmed_by` preserve recorded text; missing historical attribution stays blank rather than being fabricated.

## Deterministic rule catalog (`rules.json`)

Deterministic logic belongs in versioned rules and code; record-specific human judgments belong in `decisions.tsv`. `rules.json` holds the **17 active rules** executed by the pipeline and published to `final/audit/rules.tsv.gz`.

Parameters are stored as typed JSON values (decimal strings for thresholds, parsed at point of use). Bidirectional coherence between `parameters` and `description` is enforced automatically: every declared scalar parameter must appear verbatim in its rule's `description`, and every numeric threshold in a `description` must correspond to a declared parameter.

## Review register (`review_register.tsv.gz`)

`review_register.tsv.gz` records the latest reviewed `(version, curation_status, inputs_sha256, reviewed_release)` for every record (keyed by accession derived from `version`). During a build, `export/review.py` assigns each record one of four `review_basis` outcomes:

- `unchanged` — `version` and `inputs_sha256` match the register; prior `curation_status` carries forward.
- `new` — accession is absent from the register; defaults to `provisional`.
- `version_changed` — GenBank `version` changed; downgrades to `provisional`.
- `inputs_changed` — canonical values, transported metadata, or linked ledger decisions changed; downgrades to `provisional`.

Any downgrade from `vouched` to `provisional` (`version_changed` or `inputs_changed`) fails closed unless `evgc build-metadata` is explicitly invoked with `--allow-review-downgrade`, preventing silent loss of curator sign-off.

## Curator workflow for updates and new GenBank snapshots

1. **Inspect unresolved items** in `final/curation/curation_queue.tsv`. Always file ledger overrides under the `registry_field` named in the queue (e.g., `origin_class`, `sampling_frame`, `collection_date_curated`), never under a canonical column alias that no rule reads.
2. **Add or update ledger rows** in `registry/decisions.tsv` (retiring or superseding any replaced active row) and validate immediately:
   ```bash
   pixi run -e align evgc validate-ledger registry/decisions.tsv
   pixi run -e align evgc validate-contracts --skip-baseline-verification
   ```
3. **Update rule parameters** in `registry/rules.json` (bumping `rule_version` and updating `description` to match) when a change generalizes across records rather than adjudicating one subject.
4. **Refresh `registry/review_register.tsv.gz` when vouched records changed:** run a scratch build under `$TMPDIR` with `--allow-review-downgrade`, inspect `version_changed` and `inputs_changed` rows in `audit/review_outcomes.tsv.gz`, and update the register with `evgc refresh-review-register`:
   ```bash
   pixi run -e align evgc build-metadata --output "${TMPDIR:-/tmp}/evgc-review" --guard-inputs --allow-review-downgrade
   # Preview changes without writing:
   pixi run -e align evgc refresh-review-register --outcomes "${TMPDIR:-/tmp}/evgc-review/audit/review_outcomes.tsv.gz" --dry-run
   # After human review, promote reviewed accessions (--vouch / --vouch-file / --vouch-changed):
   pixi run -e align evgc refresh-review-register --outcomes "${TMPDIR:-/tmp}/evgc-review/audit/review_outcomes.tsv.gz" --vouch-changed
   ```
   Subsequent unflagged `evgc build-metadata` runs will then pass without `--allow-review-downgrade`. Pass `--allow-removals` only when records were intentionally excluded from the new snapshot (otherwise `refresh-review-register` refuses to drop existing register entries).
5. **Rebuild, verify, and install** via [`scripts/stage_release.py`](../scripts/stage_release.py) and [`scripts/install_release.py`](../scripts/install_release.py) as documented in [`docs/reproducibility.md`](../docs/reproducibility.md).
