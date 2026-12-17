# M3. VDPV Emergence and Longitudinal Patient Lineage Grouping and Replicate Flags

> *Snapshot:* `enterovirus-genbank-curated` v6.0.0 (Schema 4.0.0, commit `47e1e92`, GenBank query `2026-05-07`).

Of 2,752 eligible non-engineered VDPV records, 2,743 were assigned to 357 active lineage groups and 9 remained unresolved; the remaining 21,553 canonical records lie outside lineage scope, including one engineered VDPV. Assignments combine 2,494 direct ledger entries with 249 same-isolate inferences. Each of 220 groups was represented by a single retained record in this release, which says nothing about how many infections occurred. Curated lineages were audited offline against a 12-tree `IQ-TREE2` sensitivity analysis comprising four trees per serotype, where epidemiology superseded VP1 topology on 221 records. In `final/audit/vdpv_lineage_reconciliation.tsv.gz`, 581 records carry replicate flags across 461 automatic same-isolate matches, 72 technical replicates, and 48 intrahost clones; whether to exclude flagged records depends on the study's unit of analysis.

**Telescopes to (Scale 2 roots):** [`T06`](../supplement/T06-vdpv-lineage-phylo-replicates.md), [`C06`](../supplement/C06-vdpv-lineage-curation-note-audit.md)
