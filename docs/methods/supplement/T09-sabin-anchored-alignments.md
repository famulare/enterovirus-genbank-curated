## T09. Sabin-Anchored Pairwise Codon-Aware Alignment Stack (PV1, PV2, PV3)

> **Node:** `T09` (`computational`) | **Supports:** `M4a` | **Requires:** `T02`, `T07`, `T08` | **References:** none

### Fixed Sabin Reference Coordinate Projection

`align/anchored.py` constructs the three per-serotype poliovirus alignments covering the `10,045` typed poliovirus records (`PV1_unified`: 4,425 × 7,441 nt on Sabin 1 `AY184219.1`; `PV2_unified`: 3,936 × 7,439 nt on Sabin 2 `AY184220.1`; `PV3_unified`: 1,684 × 7,432 nt on Sabin 3 `AY184221.1`). Every column maps 1-to-1 to a Sabin reference nucleotide coordinate; mature-peptide coordinates apply across the coding block, with `5UTR` and `3UTR` outside (`T02`, `final/alignments/reference_region_coordinates.tsv`).

### Coding-Block Assignment Routes and Scoring

Coding spans (`T07`) are aligned pairwise to the homologous Sabin polyprotein using codon-aware protein dynamic programming (`BLOSUM62`, internal gap open `-11.0` / extend `-1.0`, free end gaps `0.0`, forward deterministic tie-break) with nucleotide dynamic programming (`+2.0` match / `-1.0` mismatch, internal gap open `-50.0` / extend `-10.0`, free end gaps `0.0`) as fallback or frameshift recovery. Shipped `*.provenance.json` (`anchored_audit.methods`) records six distinct coding assignment routes: `codon`, `codon_ref_inferred`, `recovered` (frameshift-recovered), `nt_fallback`, `nt_cds_fallback`, and `nt_better`. Separately, 5' and 3' NCR blocks aligned by structural `cmalign` (`T08`) are projected onto Sabin `5UTR` and `3UTR` coordinates and concatenated with the projected CDS block by `align/stitch.py`:

- **Measured block widths (5'NCR / CDS / 3'NCR):** `PV1` `742` / `6,630` / `69` nt; `PV2` `747` / `6,624` / `68` nt; `PV3` `742` / `6,621` / `69` nt (`Table S4`).
- **Insertion clipping:** Columns representing insertions relative to Sabin are clipped to preserve fixed reference width. A historical audit benchmark (`align/anchored.py`, `docs/methods/sources/external_benchmarks.json`) measured `7,245` clipped nucleotides across `118` full-length PV1 rows out of `6,207,875` artifact-wide placed residues; shipped per-row coverage tables do not carry a separate clipped-insertion column.
- **Documented exception:** `OR538733` retains an explicit p-distance guard bypass preserved from upstream adjudication (`align/contract.py`).

### Export and Validation

`export/alignment.py` emits four files per artifact (`*_aln.fasta.gz`, `*.sto.gz` with Stockholm `#=GC RF` mask, `*.coverage.tsv.gz`, and `*.provenance.json`), checked by `validation/alignment.py` for exact Sabin width, 1-to-1 canonical row parity, codon-frame integrity, and SHA-256 manifest consistency. `flung_clusters_gapped` applies only to the unified stack (`T10`) and is absent from anchored provenance files (`Table S4`).
