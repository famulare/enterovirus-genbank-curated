## C02. Review Register and Batch-to-Record Sign-Off Governance

> **Node:** `C02` (`curation`) | **Supports:** `M0` | **Requires:** `C01` | **References:** none

### Batch-to-Record Sign-Off Contract

`registry/review_register.tsv.gz` tracks curation coverage across releases (`export/review.py` -> `final/audit/review_outcomes.tsv.gz`). Lookup keys on `accession` and checks both `version` and an input digest against the committed register, emitting four outcomes: `unchanged`, `new`, `version_changed`, and `inputs_changed` (record removals are handled during register refresh). In Release 6.0.0, all `24,305` canonical rows carry `reviewed_release = 6.0.0` and outcome `unchanged` against the committed register—confirming agreement with the committed register rather than proving unchanged values since `5.5.0` or individual human inspection of every cell.

`vouched` (`10,089` poliovirus rows) indicates **batch-level curation coverage**: the record belongs to the poliovirus partition whose rules, conflict queues, and targeted audits were signed off by the maintainer, not a guarantee that every individual metadata cell of that record was manually verified against primary literature. `provisional` (`14,216` non-polio rows) indicates that the comparator partition has not had the systematic batch review applied to poliovirus, even though targeted overrides exist (`1,378` partition decisions, `25` typing outcomes including `21` declines, plus single overrides on origin, stream, and construct status).

### Operational Review-Register Instructions

Follow the authoritative curator workflow in `registry/README.md` when refreshing review status before a release (all intermediate inspection uses candidate outputs in `<scratch>`, distinct from shipped `final/`):

1. **Acquire candidate diffs:** Run `evgc build-metadata --output <scratch> --guard-inputs --allow-review-downgrade` whenever previously vouched inputs may have changed (without `--allow-review-downgrade`, a build stops before writing `review_outcomes.tsv.gz`), then inspect `<scratch>/audit/review_outcomes.tsv.gz` for `new`, `version_changed`, or `inputs_changed` rows.
2. **Link causes:** Join changed accessions against `<scratch>/audit/projection_provenance.tsv.gz` (`winning_rule_id`, `evidence_basis`) and `<scratch>/audit/decision_applications.tsv.gz` to identify the triggering rule or ledger edit.
3. **Adjudicate batches:** Review every `new` or changed poliovirus batch and any cross-partition movement between `poliovirus` and `non_polio_enterovirus`; open corrective rule or ledger entries for unintended drift.
4. **Preview and record sign-off:** Preview the **intended** sign-off selections with `evgc refresh-review-register --outcomes <scratch>/audit/review_outcomes.tsv.gz --dry-run` together with explicit vouch flags (`--vouch`, `--vouch-file`, or `--vouch-changed`; running without a vouch flag registers changed vouched records as `provisional`, and an ordinary build will then pass with those records provisional). Pass `--allow-removals` only for intentional exclusions, then rerun without `--dry-run` to update `registry/review_register.tsv.gz`.
5. **Confirm unflagged build and commit `registry/` before staging:** Verify an unflagged `evgc build-metadata --output <scratch> --guard-inputs` succeeds without `--allow-review-downgrade`, then commit the updated `registry/` files (`decisions.tsv`, `rules.json`, `review_register.tsv.gz`) **before** staging (`scripts/stage_release.py` rejects a dirty `registry/`).
6. **Stage, install, and validate release:** Stage and install via `scripts/stage_release.py` and `scripts/install_release.py` (`T12`); run `evgc validate-contracts` once the installed `final/` release and updated manifest are committed to `HEAD`.
