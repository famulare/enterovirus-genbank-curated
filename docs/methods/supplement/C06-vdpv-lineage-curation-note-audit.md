## C06. VDPV Emergence and Longitudinal Patient Lineage Curation and Note-Claim Auditing

> **Node:** `C06` (`curation`) | **Supports:** `M3` | **Requires:** `T06`, `C01` | **References:** none

### VDPV Lineage Catalog and Note-Claim Governance

Every active VDPV emergence or longitudinal immunodeficient-patient shedding lineage is cataloged in `registry/vdpv_lineage_groups.tsv` (`357` active groups) with canonical `lineage_group_id`, `serotype`, `lineage_class` (`cVDPV`, `iVDPV`, `aVDPV`/ambiguous), `country_iso3`, `first_year`, `last_year`, `key_evidence_references`, and curator notes. Per-record membership is recorded via `vdpv_lineage_assignment` rows in `registry/decisions.tsv` (`2,494` direct rows, plus `249` same-isolate non-VP1 siblings inherited by `T06`, yielding `2,743`/`2,752` [`99.67%`] resolved and `9` `unresolved`).

### Six-Step Operational VDPV Lineage Curation Protocol

1. **Evidence acquisition:** Identify all in-scope non-engineered VDPV records (`T06`), compile published outbreak/patient-series reports (PubMed/PMC, dissertations such as `Vollnberg2008_RKI`, WHO IHR reports such as `WHO2025_IHR43`), and run the offline 12-tree `IQ-TREE2` phylogenetic audit (`scripts/reconcile_vdpv_lineages.py`, `scripts/vdpv_study_partitions.json`).
2. **Record linkage:** Link each accession to its literature lineage and phylogenetic clade, enforcing the VP1/year compatibility veto (`>=50` nt overlap with `>2` nt differences vetoes merge) and distinguishing distinct patients/emergences from technical replicates or plaque-purified clones of the same specimen.
3. **Adjudication:** Confirm group membership (`confirm`), split polyphyletic groups (`split`), merge corroborated clades (`merge`), flag technical replicates/clones in `specimen_replicate_group` (`581` records across `213` groups), or leave ambiguous records `unresolved` (`9` rows) when neither literature nor high-support phylogeny (`SH-aLRT >= 80` or `UFBoot >= 90`) resolves placement.
4. **Recorded fields:** Update `registry/vdpv_lineage_groups.tsv` (catalog), `registry/decisions.tsv` (`vdpv_lineage_assignment`), and `registry/vdpv_lineage_reconciliation.tsv` (exported to `final/audit/vdpv_lineage_reconciliation.tsv.gz`).
5. **Validation:** Run `scripts/audit_note_claims.py` (archived in `docs/v6-note-claim-audit.tsv`) to verify every factual claim in lineage notes against primary sources and sequence data, then run `evgc build` and `evgc validate-contracts`.
6. **Review-register refresh:** Reconcile updated VDPV records in `registry/review_register.tsv.gz` (`C02`).

### Historical Case Studies

Release 6.0.0 completed the 12-tree phylogenetic reconciliation across all `2,752` eligible VDPV records (`Table S3`), audited every lineage note in `docs/v6-note-claim-audit.tsv`, and separated technical replicate/clone tracking (`specimen_replicate_group`) into `final/audit/vdpv_lineage_reconciliation.tsv.gz` so downstream phylodynamic analyses can deduplicate cleanly without mutating canonical counts.
