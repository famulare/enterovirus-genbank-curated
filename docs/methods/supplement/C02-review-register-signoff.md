## C02. Review Register and Batch-to-Record Sign-Off Governance

> **Node:** `C02` (`curation`) | **Supports:** `M0` | **Requires:** `C01` | **References:** none

### Batch-to-Record Sign-Off Contract

`registry/review_register.tsv.gz` tracks curation coverage across releases (`export/review.py` -> `final/audit/review_outcomes.tsv.gz`). Lookup keys on `accession` and checks both `version` and an input digest against the committed register, emitting four outcomes: `unchanged`, `new`, `version_changed`, and `inputs_changed` (record removals are handled during register refresh). In Release 6.0.0, all `24,305` canonical rows carry `reviewed_release = 6.0.0` and outcome `unchanged` against the committed register—confirming agreement with the committed register rather than proving unchanged values since `5.5.0` or individual human inspection of every cell.

`vouched` (`10,089` poliovirus rows) indicates **batch-level curation coverage**: the record belongs to the poliovirus partition whose rules, conflict queues, and targeted audits were signed off by the maintainer, not a guarantee that every individual metadata cell of that record was manually verified against primary literature. `provisional` (`14,216` non-polio rows) indicates that the comparator partition has not had the systematic batch review applied to poliovirus, even though targeted overrides exist (`1,378` partition decisions, `25` typing outcomes including `21` declines, plus single overrides on origin, stream, and construct status).

### Operational Review-Register Instructions

Follow the curator workflow in `registry/README.md` when refreshing review status before a release (all intermediate inspection uses candidate outputs in `<scratch>`, distinct from shipped `final/`):

1. **Acquire candidate diffs:** Run `evgc build-metadata --output <scratch> --guard-inputs --allow-review-downgrade` (without `--allow-review-downgrade`, a build that changes previously vouched inputs fails closed before writing the review report) and inspect `<scratch>/audit/review_outcomes.tsv.gz` for `new`, `version_changed`, or `inputs_changed` rows.
2. **Link causes:** Join changed accessions against `<scratch>/audit/projection_provenance.tsv.gz` (`winning_rule_id`, `evidence_basis`) and `<scratch>/audit/decision_applications.tsv.gz` to identify the triggering rule or ledger edit.
3. **Adjudicate batches:** Review every `new` or changed poliovirus batch and any cross-partition movement between `poliovirus` and `non_polio_enterovirus`; open corrective rule or ledger entries for unintended drift.
4. **Record sign-off:** Preview with `evgc refresh-review-register --outcomes <scratch>/audit/review_outcomes.tsv.gz --dry-run`, then update `registry/review_register.tsv.gz` using `--vouch`, `--vouch-file`, or `--vouch-changed` (and `--allow-removals` only when exclusions were intentional).
5. **Validate candidate and release:** Confirm an unflagged `evgc build-metadata --output <scratch> --guard-inputs` passes without `--allow-review-downgrade`, then stage and install via `scripts/stage_release.py` and `scripts/install_release.py` (`T12`); `evgc validate-contracts` verifies the installed `final/` tree against Git and current input hashes.
6. **Commit register:** Commit the refreshed `registry/review_register.tsv.gz` alongside release metadata.
