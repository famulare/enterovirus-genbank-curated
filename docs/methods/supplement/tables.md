# Reference Audit Tables (`Tables S1-S4`)

> Generated deterministically from `enterovirus-genbank-curated` v6.0.0 (Schema 4.0.0, commit `47e1e92`).

### Table S1. Corpus Disposition, Enterovirus C Ascertainment, and Schema 4.0.0 Column Coverage

Snapshot: Release `6.0.0` (Schema `4.0.0`, commit `47e1e92`, NCBI GenBank query `2026-05-07`). Archive records: `25,727` (`16,838` explicitly labeled EV-C vs. `16,847` in retrospective NCBI search; count comparison only, exact record-level overlap unverified). Canonical records: `24,305` (`10,089` `vouched` poliovirus [`10,052` explicit EV-C, `37` without]; `14,216` `provisional` non-polio EV [`6,782` explicit EV-C, `7,434` outside EV-C/genus-only]; `16,834` canonical EV-C). Excluded: `1,422` (`1,246` non-Enterovirus, `172` `membership_exclusion`, `4` `carve_exclusion`); rescued within retained set: `23` (`14` byte-identical, `9` capsid-AA distance).

| Column | Class | Filled | Blank | Declined | Measured Immediate `input_dependencies` |
|---|---|---:|---:|---:|---|
| `accession` | `transported` | 24,305 | 0 | 0 | `record` |
| `version` | `transported` | 24,305 | 0 | 0 | `record` |
| `sequence_sha256` | `transported` | 24,305 | 0 | 0 | `sequence` |
| `sequence_length_nt` | `transported` | 24,305 | 0 | 0 | `sequence` |
| `sequence_scope` | `projected` | 24,305 | 0 | 0 | `derived;record` |
| `ncbi_taxid` | `transported` | 24,305 | 0 | 0 | `record` |
| `organism_name` | `transported` | 24,305 | 0 | 0 | `record` |
| `virus_group` | `projected` | 24,305 | 0 | 0 | `derived;ledger;record;sequence_evidence` |
| `virus_type` | `projected` | 22,840 | 1,465 | 1,465 | `ledger;record;sequence_evidence` |
| `poliovirus_classification` | `projected` | 9,628 | 14,677 | 461 | `derived;ledger;qualifier;record;sequence_evidence` |
| `curation_status` | `projected` | 24,305 | 0 | 0 | `review_register` |
| `isolate_name` | `transported` | 17,222 | 7,083 | 0 | `qualifier` |
| `strain_name` | `transported` | 7,944 | 16,361 | 0 | `qualifier` |
| `host_name` | `transported` | 17,460 | 6,845 | 0 | `qualifier` |
| `sample_origin` | `projected` | 19,336 | 4,969 | 4,969 | `derived;ledger;qualifier;record` |
| `surveillance_stream` | `projected` | 5,949 | 18,356 | 18,356 | `derived;ledger;qualifier` |
| `specimen_type` | `projected` | 11,688 | 12,617 | 12,617 | `ledger;qualifier` |
| `collection_date` | `projected` | 21,411 | 2,894 | 0 | `identifier;ledger;qualifier` |
| `collection_date_precision` | `projected` | 24,305 | 0 | 0 | `identifier;ledger;qualifier` |
| `collection_year_earliest` | `projected` | 121 | 24,184 | 0 | `ledger;qualifier` |
| `collection_year_latest` | `projected` | 121 | 24,184 | 0 | `ledger;qualifier` |
| `country` | `transported` | 22,253 | 2,052 | 0 | `qualifier` |
| `admin1` | `transported` | 5,266 | 19,039 | 0 | `qualifier` |
| `locality` | `projected` | 1,033 | 23,272 | 0 | `qualifier` |
| `engineered_or_construct` | `projected` | 24,305 | 0 | 0 | `ledger;record` |
| `biosample_accession` | `transported` | 88 | 24,217 | 0 | `record` |
| `vdpv_lineage_group` | `projected` | 2,743 | 21,562 | 9 | `derived;ledger;qualifier` |
| `vdpv_lineage_group_status` | `projected` | 24,305 | 0 | 0 | `derived` |

---

### Table S2. Active Rule Catalog, Decision Ledger, and Review Register Summary

Active deterministic rules: `17`. Decision ledger (`registry/decisions.tsv`): `7,904` rows (`7,650` active, `210` retired, `44` superseded; `10,414` decision applications; `17,056` source links; `11,399` citation pairs). The bibliography links `152` works to `4,647` of `7,650` active decisions and `253` of `357` active lineage groups; 86 erroneous citation links were excluded from the export (GitHub #18), and a release-wide audit of the remaining links is pending. Review register (`registry/review_register.tsv.gz`): `10,089` `vouched`, `14,216` `provisional` (all `unchanged` against the `6.0.0` committed register).

| Rule ID | Version | Target Field | Implementation |
|---|---|---|---|
| `R-PARTITION-1` | `2.4.1` | `virus_group` | `derive.partition.virus_group` |
| `R-REVIEW-1` | `1.0.0` | `curation_status` | `derive.partition.curation_status` |
| `R-EXCLUDE-1` | `2.4.1` | `canonical inclusion` | `derive.carve.canonical_inclusion` |
| `R-MEMBERSHIP-AA-1` | `2.4.1` | `poliovirus_membership_aa_band` | `derive.evidence.poliovirus_membership` |
| `R-DATE-PRECISION-2` | `1.3.0` | `collection_date_precision` | `derive.dates.collection_date_precision` |
| `R-DATE-2` | `1.2.0` | `collection_date` | `derive.dates.collection_date` |
| `R-GEO-LOCALITY-2` | `1.0.0` | `locality` | `derive.geo.locality` |
| `R-SPECIMEN-2` | `1.0.0` | `specimen_type` | `derive.epi.specimen_type` |
| `R-ORIGIN-2` | `1.0.0` | `sample_origin` | `derive.epi.sample_origin` |
| `R-SURVEILLANCE-2` | `1.0.0` | `surveillance_stream` | `derive.epi.surveillance_stream` |
| `R-DATE-RANGE-2` | `1.1.0` | `collection_year_earliest` | `derive.dates.collection_year_bounds` |
| `R-CONSTRUCT-2` | `1.0.0` | `engineered_or_construct` | `derive.engineered.engineered_or_construct` |
| `R-TYPE-2` | `1.1.0` | `virus_type` | `derive.typing.virus_type` |
| `R-CLASS-2` | `1.1.0` | `poliovirus_classification` | `derive.classification.poliovirus_classification` |
| `R-SCOPE-2` | `1.0.0` | `sequence_scope` | `derive.scope.sequence_scope_v2` |
| `R-LINEAGE-1` | `1.0.0` | `vdpv_lineage_group` | `derive.lineage.vdpv_lineage_group` |
| `R-LINEAGE-STATUS-1` | `1.0.0` | `vdpv_lineage_group_status` | `derive.lineage.vdpv_lineage_group_status` |

| Decision Application Outcome | Count |
|---|---:|
| `applied_changed` | 4,679 |
| `applied_exclusion` | 176 |
| `applied_filled_unresolved` | 4,548 |
| `applied_unchanged` | 620 |
| `no_canonical_field` | 123 |
| `not_in_force_retired` | 210 |
| `not_in_force_superseded` | 46 |
| `subject_outside_carve` | 12 |

---

### Table S3. Poliovirus Classification, VDPV 12-Tree Reconciliation, and Replicate Flags

Divergence thresholds vs. Sabin 1-3 (`AY184219.1`, `AY184220.1`, `AY184221.1`): Sabin-like `<1.0%` for PV1/PV3 and `<0.6%` for PV2; wild `>=15.0%`; unattested intermediate divergence emits `VDPV` (`395` of `465` total `VDPV` rows). Across `2,752` eligible VDPV records, `2,743` (`99.67%`) resolve to `357` active groups and `9` remain unresolved (tree settings and coverage eligibility in `T06`). Readers counting singletons should use `vdpv_lineage_group_status = singleton` (`220` rows: `219` `singleton_vp1` + `1` `literature_only_non_vp1`), whereas the `219` + `55` = `274` `singleton_vp1` reconciliation actions also include grouped records.

| Poliovirus Classification (`virus_group=poliovirus`) | Rows |
|---|---:|
| `Sabin-like` | 3,822 |
| `wild` | 2,926 |
| `cVDPV` | 1,972 |
| `VDPV` | 465 |
| `(blank / declined)` | 461 |
| `iVDPV` | 289 |
| `engineered/lab` | 35 |
| `Sabin` | 30 |
| `nOPV-L` | 28 |
| `cVDPV-n` | 25 |
| `defective-interfering particle` | 14 |
| `vaccine` | 10 |
| `chimera` | 4 |
| `nOPV` | 4 |
| `VDPV-n` | 2 |
| `recombinant/lab` | 1 |
| `reference/lab` | 1 |

| Assignment source | Grouped | Singleton | Unresolved | Records |
|---|---:|---:|---:|---:|
| Direct ledger decision | 2,274 | 220 | 0 | 2,494 |
| Same-isolate inference | 249 | 0 | 0 | 249 |
| No assignment | 0 | 0 | 9 | 9 |
| **Total** | **2,523** | **220** | **9** | **2,752** |

| VDPV Reconciliation Action | Rows |
|---|---:|
| `concordant_monophyletic` | 1,042 |
| `concordant_via_p1_recombination` | 546 |
| `concordant_low_support_or_sensitivity_caveat` | 402 |
| `singleton_vp1` | 274 |
| `concordant_gpln_split` | 248 |
| `epidemiology_overrides_vp1_topology` | 221 |
| `merged_intrahost_multilineage` | 9 |
| `unresolved_non_vp1_3d_recombination_risk` | 5 |
| `unresolved_non_vp1_unlinked` | 3 |
| `literature_only_non_vp1` | 1 |
| `unresolved_deposit_anomaly` | 1 |

| Replicate Flag Category (`vdpv_lineage_reconciliation.tsv.gz`) | Rows | Groups |
|---|---:|---:|
| `ISO-*` (automatic same-isolate match) | 461 | 174 |
| `TECH-*` / `REP-*` (technical replicate) | 72 | 26 |
| `CLONE-*` (intrahost clone) | 48 | 13 |
| Total flagged | 581 | 213 |

---

### Table S4. Reference Multiple-Sequence Alignments, NCR Acceptance Windows, and Pinned Toolchain

Pinned native tools (`registry/toolchain.json`): `MAFFT 7.526` and `Infernal 1.1.5` (`cmalign`, `--cpu` pinned to build worker count, `8` in carried provenance). Unified alignments preserve insertions in the coding block only; structural NCR `cmalign` retains model match columns and drops inserts. Release `6.0.0` carries forward the verified `5.5.0` alignment bytes (24 files, retaining `5,152` historical `addon` rows in `EV_unified`); future from-scratch `evgc alignment-build` runs route all CDS rows through the unified `--add` pass.

| Artifact | Stack | Rows | Width (nt) | Blocks (5'NCR / CDS / 3'NCR) | 5'NCR Window | 3'NCR Window | `unsequenced_nt` | `flung_codons` |
|---|---|---:|---:|---|---|---|---:|---|
| `PV1_unified` | `anchored` | 4,425 | 7,441 | 742 / 6,630 / 69 | 50-1000 | 20-150 | 0 | not_applicable |
| `PV2_unified` | `anchored` | 3,936 | 7,439 | 747 / 6,624 / 68 | 50-1000 | 20-150 | 159 | not_applicable |
| `PV3_unified` | `anchored` | 1,684 | 7,432 | 742 / 6,621 / 69 | 50-1000 | 20-150 | 0 | not_applicable |
| `POLIO_unified` | `unified` | 10,089 | 7,530 | 746 / 6,714 / 70 | 50-1000 | 20-150 | 159 | 7 |
| `NPEV_unified` | `unified` | 14,216 | 8,643 | 738 / 7,818 / 87 | >=50 (no cap) | >=20 (no cap) | 39,369 | 96 |
| `EV_unified` | `unified` | 24,305 | 8,214 | 738 / 7,389 / 87 | 50-1000 | 20-350 | 39,528 | 119 |
