## C01. Decision Ledger Contract, Rule Catalog Governance, and Queue Triage

> **Node:** `C01` (`curation`) | **Supports:** `M0` | **Requires:** none | **References:** none

### Decision Ledger Contract and Rule Catalog

All human-adjudicated overrides and exclusions live in a single append-audited table, `registry/decisions.tsv` (`7,904` rows: `7,650` active, `210` retired, `44` superseded), governed alongside `17` deterministic rules in `registry/rules.json` (`Table S2`). The ledger header is `decision_id`, `decision_type` (11 controlled types in `controlled_vocabularies.tsv`), `subject_key`, `accession`, `field_name`, `new_value`, `reason`, `evidence_reference`, `confirmed_by`, `source_artifact`, `status`, `effective_from`, `effective_through`, and `notes`.

`curate/apply.py` applies active ledger rows during `evgc build-metadata`, producing `final/audit/decision_applications.tsv.gz` (`10,414` application rows, including `no_canonical_field` and `subject_outside_carve` outcomes where a decision does not alter a canonical cell), `final/audit/decision_index.tsv.gz`, and `final/audit/decision_sources.tsv.gz` (`17,056` source links; `11,399` citation pairs). Separate decision counts from application counts: `value_without_decision` is computed as a **whole-ledger-withheld counterfactual** (running all rules with the entire decision ledger withheld, not a per-row leave-one-out), allowing curators to audit aggregate rule-vs-ledger divergence.

### Operational Curation Instructions

Follow these six steps when adding or updating a curation decision:

1. **Acquire evidence:** Inspect deterministic triage queues from `curate/queue.py` (`273` queue groups covering `24,736` selected declined cells; review drift is tracked separately via `C02`), along with raw GenBank features, linked publications (`references.tsv.gz`), and external primary literature.
2. **Link records:** Match external evidence to exact `accession` and `version` rows by isolate name, strain designation, collection date, country, and nucleotide/VP1 corroboration (`T02`); reject unverified name collisions.
3. **Adjudicate:** Decide whether a recurring pattern belongs in a general deterministic rule (`registry/rules.json`) or a record-specific row in `registry/decisions.tsv`. Leave ambiguous cases declined when primary evidence is insufficient.
4. **Record fields:** Append an `active` row to `registry/decisions.tsv` with explicit `decision_type`, `new_value`, concise `reason`, and verifiable `evidence_reference`; transition replaced entries to `superseded` or `retired` without deleting them.
5. **Validate candidate build:** Run `evgc validate-ledger registry/decisions.tsv`, `evgc validate-contracts --skip-baseline-verification`, and a scratch build (`evgc build-metadata --output <scratch> --guard-inputs`, adding `--allow-review-downgrade` if previously vouched inputs changed); inspect `<scratch>/audit/decision_applications.tsv.gz` to verify every active row has an explained outcome (`evgc validate-contracts` alone verifies shipped `final/`, not scratch files).
6. **Refresh review register and stage release:** Follow the curator workflow in `registry/README.md` (`C02`): refresh `registry/review_register.tsv.gz` via `evgc refresh-review-register --outcomes <scratch>/audit/review_outcomes.tsv.gz`, then stage and install via `scripts/stage_release.py` and `scripts/install_release.py` (`T12`).
