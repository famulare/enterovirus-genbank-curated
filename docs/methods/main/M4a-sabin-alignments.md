# M4a. Sabin-Anchored Per-Serotype Reference Alignments and Region Map

> *Snapshot:* `enterovirus-genbank-curated` v6.0.0 (Schema 4.0.0, commit `47e1e92`, GenBank query `2026-05-07`).

Per-serotype Sabin-anchored reference alignments (`PV1_unified`, `PV2_unified`, `PV3_unified`) cover the 10,045 typed poliovirus records, while the 44 untyped poliovirus records appear only in `POLIO_unified` and `EV_unified`. Every alignment column maps 1-to-1 to a Sabin reference nucleotide coordinate, with mature-peptide intervals defined across the coding region and `5UTR` and `3UTR` outside (`final/alignments/reference_region_coordinates.tsv`). Because anchored projection preserves fixed reference width, insertions relative to Sabin are clipped from the aligned sequences rather than opening gap columns (`Table S4`).

**Telescopes to (Scale 2 roots):** [`T09`](../supplement/T09-sabin-anchored-alignments.md)
