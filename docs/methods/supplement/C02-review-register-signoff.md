## C02. Review Register and Batch-to-Record Sign-Off Governance

> **Node:** `C02` (`curation`) | **Supports:** `M0` | **Requires:** `C01` | **References:** none

### Batch-to-Record Sign-Off Contract

`registry/review_register.tsv.gz` tracks curation coverage across releases (`export/review.py` -> `final/audit/review_outcomes.tsv.gz`). Lookup keys on `accession` and checks both `version` and an input digest against the committed register, emitting four outcomes: `unchanged`, `new`, `version_changed`, and `inputs_changed` (record removals are handled during register refresh). In Release 6.0.0, all `24,305` canonical rows carry `reviewed_release = 6.0.0` and outcome `unchanged` against the committed register—confirming agreement with the committed register rather than proving unchanged values since `5.5.0` or individual human inspection of every cell.

`vouched` (`10,089` poliovirus rows) indicates **batch-level curation coverage**: the record belongs to the poliovirus partition whose rules, conflict queues, and targeted audits were signed off by the maintainer, not a guarantee that every individual metadata cell of that record was manually verified against primary literature. `provisional` (`14,216` non-polio rows) indicates that the comparator partition has not had the systematic batch review applied to poliovirus, even though targeted overrides exist (`1,378` partition decisions, `25` typing outcomes including `21` declines, plus single overrides on origin, stream, and construct status).

### Operational Review-Register Instructions

Follow these six steps when refreshing review status before a release:

1. **Acquire diffs:** Run `evgc build-metadata` and inspect `review_outcomes.tsv.gz` for any `new`, `version_changed`, or `inputs_changed` records relative to the committed `registry/review_register.tsv.gz`.
2. **Link causes:** Join changed accessions to `final/audit/projection_provenance.tsv.gz` (`winning_rule_id`, `evidence_basis`) and `final/audit/decision_applications.tsv.gz` to identify the triggering rule or ledger edit.
3. **Adjudicate batches:** Review every `new` or changed poliovirus batch and any cross-partition movement between `poliovirus` and `non_polio_enterovirus`; open corrective rule or ledger entries for unintended drift.
4. **Record sign-off:** Refresh `registry/review_register.tsv.gz` with `reviewed_release`, `curation_status` (`vouched` or `provisional`), and updated input digests; drop removed accessions during refresh.
5. **Validate:** Run `evgc validate-contracts` (`validation/invariants.py`, `T11`) to confirm exact row parity across `sequence_metadata.tsv.gz`, `registry/review_register.tsv.gz`, and `final/audit/review_outcomes.tsv.gz`.
6. **Commit before staging:** Commit the refreshed `registry/review_register.tsv.gz` prior to `scripts/stage_release.py` (`T12`).
