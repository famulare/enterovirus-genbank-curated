# M4b. Unified Insertion-Preserving Reference Alignments

> *Snapshot:* `enterovirus-genbank-curated` v6.0.0 (Schema 4.0.0, commit `47e1e92`, GenBank query `2026-05-07`).

Insertion-preserving, codon-aware multiple-sequence alignments (`POLIO_unified`: 10,089 × 7,530 nt; `NPEV_unified`: 14,216 × 8,643 nt; `EV_unified`: 24,305 × 8,214 nt) retain non-reference insertions across polioviruses, non-polio enteroviruses, and the full canonical corpus. Homology-guided segmentation separates coding frames from non-coding flanks, drops padded ambiguous assembly-gap runs from coding regions (`39,528` nt across `EV_unified`), aligns translated polyproteins with `MAFFT 7.526` seeded with clade exemplars (subsequently removed along with exemplar-only columns), back-translates codons, masks displaced outlier codon clusters (`119` codons in `EV_unified`), and stitches structural 5' and 3' NCR blocks aligned with `Infernal 1.1.5` (`cmalign`). Release 6.0.0 carries forward verified `5.5.0` alignment bytes across all 24 alignment files; every canonical record retains a row in its target alignment, with out-of-window NCR fragments or non-coding rows gap-padded rather than dropped.

**Telescopes to (Scale 2 roots):** `T10` (`../supplement/T10-unified-codon-alignments.md`)
