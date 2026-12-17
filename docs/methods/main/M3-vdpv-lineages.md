# M3. VDPV Emergence and Longitudinal Patient Lineage Grouping and Replicate Hygiene

> *Snapshot:* `enterovirus-genbank-curated` v6.0.0 (Schema 4.0.0, commit `47e1e92`, GenBank query `2026-05-07`).

Vaccine-derived poliovirus (VDPV) emergence lineages and longitudinal immunodeficient-patient shedding series were reconciled across 2,752 eligible VDPV records (21,553 non-VDPV records marked `not_applicable`) by combining literature-curated lineage assignments (`registry/vdpv_lineage_groups.tsv`, 357 active groups) with an offline 12-tree `IQ-TREE2` phylogenetic audit (`GTR+G4`, 4 serotype-stratified genomic partitions per serotype, `SH-aLRT >= 80` or `UFBoot >= 90` high-support criterion, and reversion-gatekeeper VP1 codon masking). In Release 6.0.0, 2,743/2,752 records (99.67%) resolve to an active lineage (`2,523` `grouped`, `220` `singleton`, `9` `unresolved`), comprising 2,494 direct ledger assignments and 249 same-isolate non-VP1 siblings inherited deterministically. Technical replicates and plaque-purified clones (581 records across 213 groups) are flagged in `final/audit/vdpv_lineage_reconciliation.tsv.gz` (`specimen_replicate_group`) for downstream deduplication without dropping canonical rows.

**Telescopes to (Scale 2 roots):** `T06` (`../supplement/T06-vdpv-lineage-phylo-replicates.md`), `C06` (`../supplement/C06-vdpv-lineage-curation-note-audit.md`)
