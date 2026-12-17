## T06. VDPV Lineage Projection, Offline 12-Tree Phylogenetic Audit, and Replicate Grouping

> **Node:** `T06` (`computational`) | **Supports:** `M3` | **Requires:** `T02`, `T04`, `T05`, `C01` | **References:** `T09` | **Companion curation:** `C06`

### Lineage Scope and Projection (`vdpv_lineage_group`, `vdpv_lineage_group_status`)

`derive/lineage.py` projects `vdpv_lineage_group` and `vdpv_lineage_group_status` across canonical records:

- **In-scope population (`2,752` rows):** `virus_group == "poliovirus"`, `engineered_or_construct == FALSE`, and `poliovirus_classification` in `{cVDPV, iVDPV, VDPV, cVDPV-n, VDPV-n}`. The remaining `21,553` canonical records lie outside lineage scope (including one engineered VDPV) and receive `vdpv_lineage_group = ""` and `vdpv_lineage_group_status = "not_applicable"`.
- **Assignment paths:** (1) Direct active `vdpv_lineage_assignment` rows in `registry/decisions.tsv` (`2,494` records); (2) deterministic same-isolate inferences (`249` records sharing an unambiguous isolate with a directly assigned record: `240` with zero unambiguous VP1 bases and `9` with unambiguous VP1 material in the reconciliation table).
- **Status calculation:** Across `357` active groups in `registry/vdpv_lineage_groups.tsv`, `2,743`/`2,752` records (`99.67%`) resolve to `grouped` (`>=2` carved records in the group across eligible classifications jointly; `2,523` rows) or `singleton` (exactly `1` retained record in this release, which says nothing about infection count; `220` rows); `9` remain `unresolved`.

### Offline 12-Tree Phylogenetic Sensitivity Audit

`scripts/reconcile_vdpv_lineages.py` audits lineage groupings offline against `scripts/vdpv_study_partitions.json` using Sabin-anchored alignments (`T09`) across 12 `IQ-TREE2` maximum-likelihood trees—**four views per serotype**: (1) `primary` VP1 (`>=250` unambiguous nt), (2) gatekeeper-`masked` VP1 (the single masked view, removing reversion codons PV1 `99, 106, 134`; PV2 `143`; PV3 `6, 54`), (3) 3rd-codon-position VP1 (`pos3`), and (4) `p1` capsid (`>=1,500` unambiguous nt):

| Parameter | Value / Rule |
|---|---|
| Substitution model & seed | `GTR+G4`; `DEFAULT_THREADS = 1` (single-threaded execution binds `--seed 42` deterministically) |
| Search & support flags | `1,000` SH-aLRT replicates on all 12 trees; `--fast` on non-UFBoot trees; `-B 1000 -nstop 50` on PV1 primary VP1 and all PV3 trees |
| High-support clade criterion | `SH-aLRT >= 80` OR `UFBoot >= 90` |
| Audit vs. curator ruling | Phylogenetic observations inform rather than dictate grouping; epidemiology superseded VP1 topology on `221` records (`Table S3`) |

Coverage eligibility varies across the `2,752` records in `final/audit/vdpv_lineage_reconciliation.tsv.gz`: `1,050` meet both the VP1 (`>=250` nt) and P1 (`>=1,500` nt) minima, `1,342` meet the VP1 minimum alone, `9` meet the P1 minimum alone, and `351` meet neither (eligibility counts from the reconciliation table without assuming actual tree inclusion).

### Replicate and Clone Flags (`specimen_replicate_group`)

`compute_specimen_replicate_groups()` assigns deterministic flags exported in `final/audit/vdpv_lineage_reconciliation.tsv.gz` (`581` records across `213` groups) in four ordered tiers: (1) curated cross-submission technical replicates (`TECH-*`/`REP-*`: `72` records in `26` groups, absorbing compatible unassigned same-isolate siblings); (2) curated multi-clone intrahost co-variants (`CLONE-*`) and (3) regex-matched same-day clone sets (`CLONE-*` combined: `48` records in `13` groups); (4) automatic `ISO-*` matching (`461` records in `174` groups) for same-lineage-group records sharing a normalized non-generic isolate/strain token. Within replicate grouping (not lineage merging), `_vp1_and_year_compatible` vetoes grouping whenever canonical collection years are disjoint OR pairwise VP1 overlap is `>=50` nt with `>2` nt differences. Because `ISO-*` can include complementary fragments of one isolate and `CLONE-*` can include distinct within-host variants, deduplication depends on the downstream unit of analysis.
