## T06. VDPV Lineage Projection, Offline 12-Tree Phylogenetic Audit, and Replicate Grouping

> **Node:** `T06` (`computational`) | **Supports:** `M3` | **Requires:** `T02`, `T04`, `T05`, `C01` | **References:** `T09` | **Companion curation:** `C06`

### Lineage Scope and Projection (`vdpv_lineage_group`, `vdpv_lineage_group_status`)

`derive/lineage.py` projects `vdpv_lineage_group` and `vdpv_lineage_group_status` across canonical records:

- **In-scope population (`2,752` rows):** `virus_group == "poliovirus"`, `engineered_or_construct == FALSE`, and `poliovirus_classification` in the VDPV tiers (`cVDPV`, `iVDPV`, `VDPV`, `cVDPV-n`, `VDPV-n`). All other `21,553` canonical records receive `vdpv_lineage_group = ""` and `vdpv_lineage_group_status = "not_applicable"`.
- **Assignment paths:** (1) Direct active `vdpv_lineage_assignment` rows in `registry/decisions.tsv` (`2,494` records); (2) deterministic same-isolate sibling inheritance (`249` non-VP1 records sharing an unambiguous isolate with a directly assigned VP1/capsid record).
- **Status calculation:** After projecting all `2,743` assigned records (`99.67%`) against the `357` active groups in `registry/vdpv_lineage_groups.tsv`, each in-scope record receives `grouped` (`>=2` carved records in the group across all eligible classifications jointly; `2,523` rows), `singleton` (exactly `1` carved record in the group; `220` rows), or `unresolved` (blank `vdpv_lineage_group`; `9` rows).

### Offline 12-Tree Phylogenetic Reconciliation Audit

`scripts/reconcile_vdpv_lineages.py` validates lineage groupings offline against `scripts/vdpv_study_partitions.json` using Sabin-anchored alignments (`T09`) across 12 `IQ-TREE2` maximum-likelihood trees (4 genomic partitions per serotype: primary VP1, capsid/P1, near-complete/non-capsid, and full-genome/study-partitioned views):

| Parameter | Value / Rule |
|---|---|
| Substitution model & seed | `GTR+G4`; `DEFAULT_THREADS = 1` (binds `--seed 42` for deterministic single-thread search) |
| Search & support flags | `1,000` SH-aLRT replicates on all 12 trees; `--fast` on non-UFBoot trees; `-B 1000 -nstop 50` on PV1 primary VP1 and all PV3 trees |
| High-support clade criterion | `SH-aLRT >= 80` OR `UFBoot >= 90` |
| Reversion-gatekeeper masking | Mask known OPV attenuation-reversion VP1 codons prior to tree inference: PV1 `99, 106, 134`; PV2 `143`; PV3 `6, 54` |
| VP1/year compatibility veto | `_vp1_and_year_compatible` vetoes linkage only when pairwise VP1 overlap `>=50` nt AND pairwise nucleotide differences `>2` (incompatible isolates are never merged) |

Reconciliation verdicts (`registry/vdpv_lineage_reconciliation.tsv`, exported to `final/audit/vdpv_lineage_reconciliation.tsv.gz`, `Table S3`) record per-record `reconciliation_action` and flag technical replicates or plaque-purified clones via `specimen_replicate_group` (`581` records across `213` groups). Replicate flags ship exclusively in the audit reconciliation table so downstream studies can deduplicate without altering canonical row counts. `scripts/audit_note_claims.py` cross-checks curated lineage notes against primary-source claims (`C06`).
