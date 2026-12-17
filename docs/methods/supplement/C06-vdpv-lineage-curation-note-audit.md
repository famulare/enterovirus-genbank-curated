## C06. VDPV Emergence and Longitudinal Patient Lineage Curation and Note-Claim Auditing

> **Node:** `C06` (`curation`) | **Supports:** `M3` | **Requires:** `T06`, `C01` | **References:** none

### VDPV Lineage Catalog and Note-Claim Audit

Every active VDPV emergence or longitudinal immunodeficient-patient lineage is cataloged in `registry/vdpv_lineage_groups.tsv` (`357` active groups: `239` `unclassified_vdpv_cluster`, `68` `cVDPV_emergence`, `45` `iVDPV_patient`, `4` `cVDPV_n_emergence`, and `1` `mixed_iVDPV_cVDPV`). The catalog header is `lineage_group_id`, `serotype`, `status`, `superseded_by`, `event_type`, `gpln_emergence_group`, `primary_country`, `countries_spanned`, `event_first_year`, `event_last_year`, `display_label`, `key_evidence_references`, `phylogenetic_basis`, and `notes` (distinguishing group-level `event_type` from per-record `poliovirus_classification`). Per-record membership combines `2,494` direct `vdpv_lineage_assignment` rows in `registry/decisions.tsv` with `249` same-isolate inferences (`240` with zero unambiguous VP1, `9` with unambiguous VP1), resolving `2,743`/`2,752` eligible records (`99.67%`; `9` `unresolved`).

### Operational VDPV Lineage Curation Instructions

Follow these six steps when curating VDPV lineage assignments:

1. **Acquire evidence:** Identify in-scope non-engineered VDPV records (`T06`), compile published outbreak/patient-series reports (PubMed/PMC, dissertations such as `Vollnberg2008_Charite`, WHO IHR statements such as `WHO2025_IHR43`), and run the offline 12-tree `IQ-TREE2` sensitivity audit (`scripts/reconcile_vdpv_lineages.py`, `scripts/vdpv_study_partitions.json`).
2. **Link records:** Link each accession to its literature lineage and four-tree phylogenetic placement, keeping replicate/clone flags (`ISO-*`, `TECH-*`/`REP-*`, `CLONE-*`; guarded by `_vp1_and_year_compatible`, `T06`) separate from lineage grouping.
3. **Adjudicate:** Record each accession's reconciliation action in `registry/vdpv_lineage_reconciliation.tsv` (exported to `final/audit/vdpv_lineage_reconciliation.tsv.gz`; exact shipped action labels in `Table S3`, including `221` `epidemiology_overrides_vp1_topology` rows), editorially confirming, splitting, or merging groups as warranted, or leaving ambiguous records `unresolved` (`9` rows).
4. **Record fields:** Update `registry/vdpv_lineage_groups.tsv`, `registry/decisions.tsv` (`vdpv_lineage_assignment`), and `registry/vdpv_lineage_reconciliation.tsv`.
5. **Validate:** Run `scripts/audit_note_claims.py --check` (which mechanically compares selected quoted tree statistics and monophyly claims in lineage notes against shipped registry tables—not a full verification of every note claim against primary literature—and passes when all recorded exceptions in `docs/v6-note-claim-audit.tsv` match: 16 findings in Release 6.0.0, comprising 8 stale, 3 contradicted, 3 rounded, and 2 unscoped), then run `evgc build-metadata` and `evgc validate-contracts`.
6. **Refresh review register:** Reconcile updated VDPV records in `registry/review_register.tsv.gz` (`C02`).

### Historical Case Studies

Release 6.0.0 completed the 12-tree sensitivity audit across all `2,752` eligible VDPV records (`Table S3`), recorded the 16 note-claim audit findings in `docs/v6-note-claim-audit.tsv` (retaining historical notes with annotated discrepancies where membership was unaffected, as illustrated in `docs/data.md`), and exported `specimen_replicate_group` flags (`581` records across `213` groups) in `final/audit/vdpv_lineage_reconciliation.tsv.gz`.
