# M6. Interactive Read-Only Browser Explorer

> *Snapshot:* `enterovirus-genbank-curated` v6.0.0 (Schema 4.0.0, commit `47e1e92`, GenBank query `2026-05-07`).

An interactive, static, read-only browser explorer visualizes sequence metadata, Sabin-projected divergence profiles, pairwise genetic embeddings, clade trees, and alignment rasters precomputed offline from `enterovirus-genbank-curated` v6.0.0. Poliovirus panels draw from per-serotype Sabin-anchored alignments (`PV1_unified`–`PV3_unified`), whereas non-polio and combined (`all`) panels project `EV_unified` onto Sabin 1 coordinates. Pairwise distance matrices enforce a minimum ungapped overlap of 50 nt (30 nt in 3'NCR, rounded up to whole codons), embed up to 1,500 landmarks selected from a 6,000-sequence candidate pool via classical multidimensional scaling with negative-eigenvalue clipping and Nyström out-of-sample projection, and serialize nucleotide alignments as compact binary rasters for client-side inspection without server-side computation.

**Telescopes to (Scale 2 roots):** `T13` (`../supplement/T13-browser-explorer-algorithms.md`)
