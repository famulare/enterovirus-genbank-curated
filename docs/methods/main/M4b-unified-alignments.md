# M4b. Unified Insertion-Preserving Reference Alignments

> *Snapshot:* `enterovirus-genbank-curated` v6.0.0 (Schema 4.0.0, commit `47e1e92`, GenBank query `2026-05-07`).

Unified reference alignments (`POLIO_unified`, `NPEV_unified`, `EV_unified`) preserve insertions in the codon-aligned coding block while aligning 5' and 3' non-coding regions to structural covariance models that retain model match columns and discard inserts. Homology-guided segmentation removes padded ambiguous assembly-gap runs before coding alignment, and post-alignment filtering masks displaced outlier codon clusters (`Table S4`). For each block, the coverage table counts bases marked unsequenced or unplaced; a gap in the alignment alone does not establish a deletion. Every canonical record retains a row in its target alignment, with missing or out-of-window blocks gap-padded rather than dropped. Release 6.0.0 carries forward the verified `5.5.0` alignment files across all 24 artifacts.

**Telescopes to (Scale 2 roots):** [`T10`](../supplement/T10-unified-codon-alignments.md)
