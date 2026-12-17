## C02. Review Register and Batch-to-Record Sign-Off Governance

> **Node:** `C02` (`curation`) | **Supports:** `M0` | **Requires:** `C01` | **References:** none

### Batch-to-Record Sign-Off Contract

`registry/review_register.tsv.gz` tracks curation coverage for every canonical record across releases (`export/review.py` -> `final/audit/review_outcomes.tsv.gz`). In Release 6.0.0, the register partitions the `24,305` canonical records into `10,089` `vouched` poliovirus records and `14,216` `provisional` NPEV records (all `unchanged` relative to the prior signed-off baseline).

**Scope caveat:** `vouched` indicates **batch-level curation coverage**—the record sits within the reviewed poliovirus partition whose rules, conflict queues, and targeted audits were signed off by the maintainer—**not** a guarantee that every individual metadata cell of that record was manually verified against primary literature. `provisional` denotes records receiving deterministic rule derivation without per-record manual review.

### Six-Step Operational Review-Register Protocol

1. **Evidence acquisition:** After any rule change (`registry/rules.json`), ledger edit (`C01`), or GenBank refresh, `export/review.py` compares newly derived canonical rows against the prior signed-off `registry/review_register.tsv.gz` snapshot to classify each record as `unchanged`, `new`, `changed`, or `removed`.
2. **Record linkage:** Diffs are joined 1-to-1 on `accession` and `version`, cross-linked to the triggering `rule_id` or `decision_id` in `final/audit/projection_provenance.tsv.gz` and `final/audit/decision_applications.tsv.gz`.
3. **Adjudication:** The maintainer reviews every `new` or `changed` poliovirus batch (and any cross-partition movement between `poliovirus` and `non_polio_enterovirus`), confirming intended scientific behavior or opening corrective ledger/rule tickets.
4. **Recorded fields:** Approved batches update `registry/review_register.tsv.gz` with release version, `curation_status` (`vouched` or `provisional`), and sign-off provenance; unreviewed comparator additions remain `provisional`.
5. **Validation:** `validation/invariants.py` (`T11`) verifies exact row parity between `sequence_metadata.tsv.gz`, `registry/review_register.tsv.gz`, and `final/audit/review_outcomes.tsv.gz`, failing the build if any `poliovirus` row lacks a valid review status or if unexplained drift remains unsigned.
6. **Review-register refresh:** The refreshed `registry/review_register.tsv.gz` is committed alongside release metadata prior to `scripts/stage_release.py` promotion (`T12`).
