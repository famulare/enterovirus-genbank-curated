## T09. Sabin-Anchored Pairwise Codon-Aware Alignment Stack (PV1, PV2, PV3)

> **Node:** `T09` (`computational`) | **Supports:** `M4a` | **Requires:** `T02`, `T07`, `T08` | **References:** none

### Fixed Sabin Reference Coordinate Projection

`align/anchored.py` constructs the three per-serotype poliovirus alignments (`PV1_unified`: 4,425 × 7,441 nt anchored on Sabin 1 `AY184219.1`; `PV2_unified`: 3,936 × 7,439 nt on Sabin 2 `AY184220.1`; `PV3_unified`: 1,684 × 7,432 nt on Sabin 3 `AY184221.1`) so every alignment column maps 1-to-1 to a Sabin reference nucleotide and mature-peptide coordinate (`T02`, `final/alignments/reference_region_coordinates.tsv`).

### Pairwise Dynamic-Programming Scoring and Projection

Each segmented record (`T07`) is aligned independently to its homologous Sabin reference:

| Block | Alphabet | Match / Substitution Scoring | Internal Gap Open / Extend | End Gaps | Tie-Break |
|---|---|---|---|---|---|
| Coding (`CDS`) | Protein (back-translated to codons) | `BLOSUM62` | `-11.0` / `-1.0` | `0.0` (free) | Forward deterministic order |
| Nucleotide fallback / NCR projection | Nucleotide | `+2.0` match / `-1.0` mismatch | `-50.0` / `-10.0` | `0.0` (free) | Forward deterministic order |

- **Insertion clipping:** Columns corresponding to insertions relative to the Sabin reference are clipped during projection to preserve fixed Sabin width (`7,441`, `7,439`, `7,432` nt). Clipped nucleotide counts are audited per row (e.g., 7,245 nt clipped across 118 full-length PV1 rows out of 6,207,875 placed residues) and reported in `*.coverage.tsv.gz` and `*.provenance.json`.
- **Documented exception:** `OR538733` carries an explicit p-distance guard bypass preserved from upstream adjudication (`align/contract.py`).
- **NCR projection and stitching:** Structural 5' and 3' NCR blocks (`T08`) are projected onto Sabin 5'UTR and 3'UTR reference columns and concatenated with the projected CDS block by `align/stitch.py` (`block_widths`: `PV1` 742/6,630/69 nt; `PV2` 747/6,621/71 nt; `PV3` 742/6,618/72 nt).

### Export and Validation

`export/alignment.py` emits four files per artifact (`*_aln.fasta.gz`, `*.sto.gz` with Stockholm `#=GC RF` reference mask, `*.coverage.tsv.gz`, and `*.provenance.json`), verified by `validation/alignment.py` for exact Sabin width, 1-to-1 canonical row parity, codon-frame integrity, and SHA-256 manifest consistency. Note that `flung_clusters_gapped` applies only to the unified stack (`T10`) and is intentionally absent from anchored provenance files (`Table S4`).
