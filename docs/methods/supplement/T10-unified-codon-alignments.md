## T10. Unified Insertion-Preserving Codon-Aware Alignment Stack (POLIO, NPEV, EV)

> **Node:** `T10` (`computational`) | **Supports:** `M4b` | **Requires:** `T07`, `T08` | **References:** none

### Coding-Block Insertion-Preserving Alignment

`align/codon.py`, `align/exemplars.py`, and `align/build.py` construct the three unified alignments (`POLIO_unified`: 10,089 × 7,530 nt; `NPEV_unified`: 14,216 × 8,643 nt; `EV_unified`: 24,305 × 8,214 nt) using `MAFFT 7.526` (`registry/toolchain.json`). Insertion preservation applies specifically to the **coding block** (structural NCR `cmalign` blocks drop insert columns, `T08`, and outlier codon clusters can be gapped below):

1. **Seed selection and clade exemplars:** Up to `2` long polyproteins (`seed_min_aa = 2,000` aa, `seed_per_type = 2`) per represented virus type seed the amino-acid alignment. For clades whose carved deposits are exclusively short amplicons (e.g., Rhinovirus A/B), `align/exemplars.py` injects curated full-length clade exemplars into the seed so short fragments anchor to homologous columns.
2. **MAFFT passes (carried-forward 5.5.0 bytes vs. future rebuilds):** Release 6.0.0 carries forward the verified `5.5.0` alignment bytes across all 24 files, which were produced under the historical backbone/addon split (`5,152` `addon` rows recorded in `EV_unified.provenance.json`). In current `align/build.py`, the legacy addon heuristic is retired so future from-scratch `evgc alignment-build` runs align the seed with default MAFFT parameters (`--anysymbol`) and add all remaining coding rows via a single `--add` pass (`--op 4.5`, `--ep 0.5`; `--keeplength` is forbidden by `keeplength: Literal[False] = False`). As documented in `docs/reproducibility.md`, fresh `MAFFT` rebuilds of `EV_unified` and `NPEV_unified` exhibit run-to-run variation.
3. **Exemplar removal and codon back-translation:** Clade exemplars and exemplar-only columns are dropped (`drop_exemplar_only_columns`) before 1-to-3 back-translation to `orf_nt`, preserving whole-codon boundaries (`cds_width_is_whole_codons == True`).
4. **Displaced ("flung") outlier-cluster masking:** Short residue clusters separated from a row's main aligned block by `>=200` gap codons (`fling_split_codons = 200`), representing `<=10%` of the row (`fling_max_share = 0.10`), and showing `<50%` amino-acid identity to column consensus (`fling_min_identity = 0.50`) are replaced with gaps (`119` codons gapped across `EV_unified`) and logged per accession in `flung_clusters_gapped`; newly emptied columns are dropped.

### Stitching and Gap Interpretation

`align/stitch.py` concatenates the `cmalign` 5'NCR block (`T08`), the codon-aligned CDS block, and the `cmalign` 3'NCR block (`Table S4`), gap-padding missing or out-of-window spans. For each block, `*.coverage.tsv.gz` records `absence_reason`, `unsequenced_nt`, and `unplaced_nt` per record, while `*.provenance.json` aggregates `absence_reasons`. Because a block total cannot locate or explain an individual gap, a gap in the alignment alone does not establish a deletion.
