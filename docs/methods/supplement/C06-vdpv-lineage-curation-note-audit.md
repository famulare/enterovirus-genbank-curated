## C06. VDPV Emergence and Longitudinal Patient Lineage Curation and Note-Claim Auditing

> **Node:** `C06` (`curation`) | **Supports:** `M3` | **Requires:** `T06`, `C01` | **References:** none

### VDPV Lineage Catalog and Note-Claim Audit

Every active VDPV emergence or longitudinal immunodeficient-patient lineage is cataloged in `registry/vdpv_lineage_groups.tsv` (`357` active groups: `239` `unclassified_vdpv_cluster`, `68` `cVDPV_emergence`, `45` `iVDPV_patient`, `4` `cVDPV_n_emergence`, and `1` `mixed_iVDPV_cVDPV`). The catalog header is `lineage_group_id`, `serotype`, `status`, `superseded_by`, `event_type`, `gpln_emergence_group`, `primary_country`, `countries_spanned`, `event_first_year`, `event_last_year`, `display_label`, `key_evidence_references`, `phylogenetic_basis`, and `notes` (distinguishing group-level `event_type` from per-record `poliovirus_classification`). Per-record membership combines `2,494` direct `vdpv_lineage_assignment` rows in `registry/decisions.tsv` with `249` same-isolate inferences (`240` with zero unambiguous VP1, `9` with unambiguous VP1), resolving `2,743`/`2,752` eligible records (`99.67%`; `9` `unresolved`).

### Operational VDPV Lineage Curation Instructions

Follow these six steps when curating VDPV lineage assignments:

1. **Acquire evidence:** Identify in-scope non-engineered VDPV records (`T06`), compile published outbreak/patient-series reports (PubMed/PMC, dissertations such as `Vollnberg2008_Charite`, WHO IHR statements such as `WHO2025_IHR43`), and run the offline 12-tree `IQ-TREE2` sensitivity audit (`scripts/reconcile_vdpv_lineages.py`, `scripts/vdpv_study_partitions.json`).
2. **Link records:** Compare each assignment with the phylogenetic evidence available for that record or its group (`T06`; `351` of the `2,752` reconciled records meet neither the VP1 nor P1 tree coverage minimum), keeping replicate/clone flags (`ISO-*`, `TECH-*`/`REP-*`, `CLONE-*`; guarded by `_vp1_and_year_compatible`) separate from lineage grouping.
3. **Adjudicate:** Record each accession's reconciliation action in `registry/vdpv_lineage_reconciliation.tsv` (exported to `final/audit/vdpv_lineage_reconciliation.tsv.gz`; exact shipped action labels in `Table S3`, including `221` `epidemiology_overrides_vp1_topology` rows), editorially confirming, splitting, or merging groups as warranted, or leaving ambiguous records `unresolved` (`9` rows).
4. **Record fields:** Update `registry/vdpv_lineage_groups.tsv`, `registry/decisions.tsv` (`vdpv_lineage_assignment`), and `registry/vdpv_lineage_reconciliation.tsv`.
5. **Validate candidate:** Run `scripts/audit_note_claims.py --check` to compare selected quoted tree statistics and monophyly claims in lineage notes against shipped registry tables, then follow the scratch-build sequence in `C02` (`registry/README.md`, using `--allow-review-downgrade` when previously vouched inputs changed).
6. **Refresh review register and stage:** Complete explicit sign-off, commit `registry/`, and stage per `C02`.

### Historical Case Studies

Release 6.0.0 completed the reconciliation audit across all `2,752` eligible VDPV records (`Table S3`), where `1,050` met both VP1 and P1 coverage minima, `1,342` met VP1 alone, `9` met P1 alone, and `351` met neither. `scripts/audit_note_claims.py` is a mechanical check of quoted tree statistics against registry tables rather than a full verification of every note claim against primary literature; its Release 6.0.0 check passed because all 16 findings in `docs/v6-note-claim-audit.tsv` (8 stale, 3 contradicted, 3 rounded, and 2 unscoped) were explicitly recorded, retaining historical notes with annotated discrepancies where membership was unaffected (see `docs/data.md`). Replicate flags (`581` records across `213` groups) were exported in `final/audit/vdpv_lineage_reconciliation.tsv.gz`.
