## T10. Unified Insertion-Preserving Codon-Aware Alignment Stack (POLIO, NPEV, EV)

> **Node:** `T10` (`computational`) | **Supports:** `M4b` | **Requires:** `T07`, `T08` | **References:** none

### Insertion-Preserving Codon-Aware CDS Alignment

`align/codon.py`, `align/exemplars.py`, and `align/build.py` build the three insertion-preserving alignments (`POLIO_unified`: 10,089 × 7,530 nt; `NPEV_unified`: 14,216 × 8,643 nt; `EV_unified`: 24,305 × 8,214 nt) using `MAFFT 7.526` (`registry/toolchain.json`):

1. **Seed selection and clade exemplars:** Up to `2` long polyproteins (`seed_min_aa = 2,000` aa, `seed_per_type = 2`) per represented virus type seed the initial amino-acid alignment. For species/clades whose carved deposits are exclusively short amplicons (e.g., Rhinovirus A/B in a poliovirus-derived carve), `align/exemplars.py` injects curated full-length clade exemplars into the seed so short fragments anchor to homologous columns rather than distant species.
2. **MAFFT alignment passes:** The seed is aligned with default MAFFT parameters (`--anysymbol`), and all remaining coding rows are added via `--add` with `--op 4.5` (`pass1_gap_open = 4.5`) and `--ep 0.5` (`gap_extend = 0.5`; `--keeplength` is statically forbidden by `keeplength: Literal[False] = False` so insertions are never deleted). (Release 6.0.0 carries forward the verified `5.5.0` alignment bytes across all 24 files; future from-scratch `evgc alignment-build` runs route all CDS rows through the single unified `--add` pass.)
3. **Exemplar removal and codon back-translation:** Clade exemplars are stripped from the amino-acid alignment and exemplar-only columns are dropped (`drop_exemplar_only_columns`) before 1-to-3 back-translation to the original nucleotide codons (`orf_nt`), preserving whole-codon column boundaries (`cds_width_is_whole_codons == True`).
4. **Displaced ("flung") outlier-cluster masking:** Short terminal/internal residue clusters separated from a row's main aligned block by `>=200` gap codons (`fling_split_codons = 200`), representing `<=10%` of the row (`fling_max_share = 0.10`), and showing `<50%` amino-acid identity to column consensus (`fling_min_identity = 0.50`) are replaced with gaps (`119` codons gapped across `EV_unified`) and recorded per accession in `flung_clusters_gapped` (`*.provenance.json`); any newly emptied columns are dropped.

### Stitching and Artifact Outputs

`align/stitch.py` concatenates the `cmalign` 5'NCR block (`T08`), the codon-aligned CDS block, and the `cmalign` 3'NCR block (`block_widths` in `Table S4`), gap-padding any record lacking a coding or NCR span. `align/shape.py` audits column occupancy, gap distributions, and row parity before `export/alignment.py` writes `*_aln.fasta.gz`, `*.sto.gz`, `*.coverage.tsv.gz`, and `*.provenance.json`.
