## T07. Alignment Population Derivation and Homology-Guided Sequence Segmentation

> **Node:** `T07` (`computational`) | **Supports:** transitive prerequisite | **Requires:** `T01`, `T03`, `T04` | **References:** none

### Alignment Population Derivation

`align/population.py` and `align/contract.py` derive the exact member list of each alignment artifact directly from curated canonical metadata (`final/canonical/sequence_metadata.tsv.gz`, `T03`, `T04`) rather than from sequence-evidence confidence gates, guaranteeing a 1-to-1 row correspondence with canonical metadata:

- **Per-serotype anchored artifacts:** `PV1_unified` (`virus_group == "poliovirus"`, `virus_type == "PV1"`, `4,425` rows), `PV2_unified` (`PV2`, `3,936` rows), `PV3_unified` (`PV3`, `1,684` rows). The `44` poliovirus records with blank `virus_type` are assigned sentinel `PV?` and included in `POLIO_unified` and `EV_unified` only.
- **Unified artifacts:** `POLIO_unified` (`10,089` rows), `NPEV_unified` (`14,216` rows, blank `virus_type` sentinel `unknown`), and `EV_unified` (`24,305` rows).
- **Tier unification:** Legacy 2.4.1 backbone/addon heuristics were retired in Release 6.0.0; all coding rows enter the unified backbone tier.

### Homology-Guided Sequence Segmentation

`align/segment.py` partitions every record into `(ncr5, orf_nt, aa, ncr3)` with full IUPAC reverse-complement handling (`ACGTNRYWSKMBDHV` <-> `TGCANYRWSMKVHDB`) and whole-codon translation (any non-ACGT or partial codon translates to `X`):

1. **Annotated CDS path (`method = "annotated"`):** Extracts the primary `CDS` feature (`_primary_cds`, splicing multi-part joins via `_splice`, applying `/codon_start` phase offset, stripping terminal stop codons, and masking internal stops). Accepted if `n_internal_stops <= 1` (`accept_annotated_max_internal_stops = 1`) and `len(aa) >= 20` (`accept_annotated_min_aa = 20`). Leading and trailing flanks become `ncr5` and `ncr3`.
2. **Corpus homology pool:** Built once from accepted annotated records: protein 6-mer set (`infer_kmer_size = 6`) from annotated polyproteins `>=600` aa (`infer_pool_min_aa = 600`; `5,356` proteins), and 5'NCR 12-mer set (`noncoding_orient_kmer = 12`) from annotated `ncr5` spans.
3. **Six-frame inference path (`method = "inferred"`):** For records lacking an accepted annotated CDS, enumerates all stop-free ORFs across 6 frames (`len(aa) >= 20`, `X`-fraction `<= 0.40`), scoring each candidate by 6-mer containment against the protein pool. **Two-regime ranking switch (`infer_confident_homology = 0.30`):** if one or more candidates achieve containment `>= 0.30`, the **longest** such candidate wins (ties broken by containment, then deterministic coordinate order); only when no candidate clears `0.30` does the highest-containment candidate win. The winner is accepted as coding if containment `>= 0.15` (`infer_min_homology = 0.15`) and does not lose to the 5'NCR pool by `> 0.30` (`noncoding_homology_margin = 0.30`). If a 5' head of an inferred ORF reads as 5'NCR rather than protein, `_boundary_cut` splits that head into `ncr5` (`ncr3` remains empty).
4. **Non-coding and unplaceable paths:** Records failing coding acceptance are oriented against the 5'NCR 12-mer pool; if 5'NCR containment `>= 0.40` (`noncoding_min_ncr_homology = 0.40`), `method = "noncoding"` routes the whole oriented sequence to `ncr5`; otherwise `method = "none"` (`absence_reason` logged in provenance) yields an all-gap row.
5. **Padded assembly-gap removal (`_drop_ambiguous_runs`):** Any run of `>=30` wholly-ambiguous codons (`drop_ambiguous_run_aa = 30`, e.g., `NNN` assembly-gap padding) is removed from `orf_nt`/`aa` prior to alignment (`39,528` nt across `EV_unified`) and recorded per row as `unsequenced_nt` in the coverage sidecar so unsequenced gaps remain distinguishable from true deletions.
