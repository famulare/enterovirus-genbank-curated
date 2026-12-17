# M4a. Sabin-Anchored Per-Serotype Reference Alignments and Region Map

> *Snapshot:* `enterovirus-genbank-curated` v6.0.0 (Schema 4.0.0, commit `47e1e92`, GenBank query `2026-05-07`).

Per-serotype poliovirus multiple-sequence alignments (`PV1_unified`: 4,425 × 7,441 nt; `PV2_unified`: 3,936 × 7,439 nt; `PV3_unified`: 1,684 × 7,432 nt) project every typed poliovirus sequence onto its homologous Sabin reference coordinate frame (`AY184219.1`, `AY184220.1`, `AY184221.1`) so every column maps 1-to-1 to a Sabin nucleotide and mature-peptide coordinate (`final/alignments/reference_region_coordinates.tsv`). Coding regions are aligned pairwise to the Sabin polyprotein using codon-aware protein/nucleotide dynamic programming, while 5' and 3' non-coding regions (NCRs) within artifact-specific length windows are aligned via serotype-specific `Infernal 1.1.5` (`cmalign`) covariance models and stitched onto Sabin coordinates. Because anchored projection preserves fixed reference width, insertions relative to Sabin are clipped from the aligned FASTA/Stockholm outputs (e.g., 7,245 nt clipped across 118 full-length PV1 rows out of 6,207,875 placed residues) and recorded in per-artifact provenance and coverage sidecars.

**Telescopes to (Scale 2 roots):** `T09` (`../supplement/T09-sabin-anchored-alignments.md`)
