# M6. Interactive Read-Only Browser Explorer

> *Snapshot:* `enterovirus-genbank-curated` v6.0.0 (Schema 4.0.0, commit `47e1e92`, GenBank query `2026-05-07`).

An interactive, read-only browser explorer displays precomputed divergence profiles, pairwise genetic embeddings, clade trees, and binary alignment rasters built offline from release 6.0.0. Poliovirus panels draw from the per-serotype anchored alignments; non-polio and combined panels draw from `EV_unified`, where Sabin 1 locates region boundaries while biological comparisons use the homologous serotype reference for poliovirus and a type consensus spanning the union of fragment coverage where available for non-polio types. A record without a suitable reference can be absent from the divergence plot yet present in other views. Divergence plots report synonymous and nonsynonymous differences per assessable codon rather than `dN/dS`. Pairwise embeddings apply landmark multidimensional scaling under linear and square-root transforms with out-of-sample Nyström placement marked confident only when both the resolved-landmark fraction and median shared overlap clear their thresholds; filling in missing distances can pull a poorly covered record toward the center of the plot.

**Telescopes to (Scale 2 roots):** [`T13`](../supplement/T13-browser-explorer-algorithms.md)
