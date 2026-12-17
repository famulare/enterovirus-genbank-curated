## C01. Decision Ledger Contract, Rule Catalog Governance, and Queue Triage

> **Node:** `C01` (`curation`) | **Supports:** `M0` | **Requires:** none | **References:** none

### Decision Ledger Contract and Rule Catalog

All human-adjudicated overrides and exclusions live in a single append-audited table, `registry/decisions.tsv` (`7,904` total rows: `7,650` active, `210` retired, `44` superseded), governed alongside `17` deterministic rules declared in `registry/rules.json` (`Table S2`). Every ledger row carries a unique `decision_id`, `accession`, `field_name`, `decision_type` (11 controlled types in `controlled_vocabularies.tsv`), `value`, `status` (`active`/`retired`/`superseded`), `reason`, `evidence_reference`, and `curator_date`.

`curate/apply.py` applies active ledger rows during build, producing `final/audit/decision_applications.tsv.gz` (`10,414` applications), `final/audit/decision_index.tsv.gz`, and `final/audit/decision_sources.tsv.gz` (`17,056` source links; `11,399` citation pairs). Crucially, `value_without_decision` is computed as a **whole-ledger-withheld counterfactual** (running all rules with the entire decision ledger withheld, not a per-row leave-one-out), allowing curators to audit aggregate rule-vs-ledger divergence cleanly.

### Six-Step Operational Curation Protocol

1. **Evidence acquisition:** `curate/queue.py` flags records with declined fields, rule-vs-metadata conflicts, or unreviewed changes into deterministic triage queues (`273` queue groups covering `24,736` record-field items). Curators inspect raw GenBank features, linked publications (`references.tsv.gz`), and external primary literature (PubMed/PMC/WHO reports).
2. **Record linkage:** Candidate external evidence is matched to exact `accession` / `version` identifiers via isolate name, strain designation, collection date, country, and nucleotide/VP1 corroboration (`T02`); unverified name collisions are rejected.
3. **Adjudication:** Curators decide whether a recurring pattern warrants a general deterministic rule update (`registry/rules.json`) or a record-specific entry in `registry/decisions.tsv`. Ambiguous cases with insufficient primary evidence are left declined rather than forced.
4. **Recorded fields:** Accepted overrides append a new `active` row to `registry/decisions.tsv` with explicit `decision_type`, concise `reason`, and verifiable `evidence_reference` (PMID, PMCID, DOI, dissertation, report, or internal audit note); replaced entries transition to `superseded` or `retired` without deletion.
5. **Validation:** Rebuild offline (`evgc build`), verify `decision_applications.tsv.gz` confirms every active row fired as expected (zero orphan/unapplied active rows), and run `evgc validate-contracts`.
6. **Review-register refresh:** `export/review.py` reconciles ledger updates against `registry/review_register.tsv.gz` (`C02`) so affected records reflect current curation coverage.
