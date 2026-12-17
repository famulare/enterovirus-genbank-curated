## T13. Browser Explorer Analytical Algorithms and Binary Raster Format

> **Node:** `T13` (`computational`) | **Supports:** `M6` | **Requires:** `T11` | **References:** `T09`, `T10`

### Static Precomputation, Region Projection, and Reference Selection

The browser explorer (`site/pipeline/`) is a static, read-only web application fed by offline payloads precomputed from Release 6.0.0 (`site/pipeline/contract.py`, `frame.py`, `reference.py`):

- **Panel alignment sources and region boundaries:** Poliovirus serotype panels (`PV1`, `PV2`, `PV3`) read from the Sabin-anchored per-serotype alignments (`PV1_unified`–`PV3_unified`, `T09`). Non-polio (`NPEV`) and combined (`all`) panels read from `EV_unified` (`T10`, not `NPEV_unified`), projecting Sabin 1 (`AY184219.1`) coordinates solely to locate region boundaries across the combined alignment.
- **Biological reference selection (`reference.py`):** Poliovirus divergence comparisons use the homologous serotype Sabin reference; non-polio comparisons use a per-type consensus where available. Because a type consensus can span the union of fragment coverage across partial deposits, apparent indels against consensus can reflect coverage heterogeneity rather than biological deletions.
- **Divergence profiles (`divergence.py`):** Computes per-record synonymous and nonsynonymous differences per assessable codon (not a `dN/dS` ratio), adding deterministic accession-hashed visual jitter for scatter display without altering underlying measurements.

### Pairwise Distances, Landmark MDS Embedding, and Trees

- **Pairwise distances (`distances.py`):** Computes Hamming/p-distance over unambiguous shared sites, requiring a minimum ungapped overlap of `50` nt (`30` nt in `3'NCR`; rounded up to whole codons in protein views). Pairs below the overlap floor are marked missing (`NaN`).
- **Landmark MDS + Nyström placement (`embed.py`, `scaling.py`):** Selects up to `LANDMARK_CAP = 1,500` mutually comparable landmarks from a `CANDIDATE_POOL = 6,000` sequences ordered by coverage and mutual overlap degree so the **landmark distance matrix is complete** (no missing landmark-to-landmark entries). Classical multidimensional scaling runs under both **linear** and **square-root** distance transforms, clipping negative eigenvalues to zero and reporting the negative eigenvalue share. Non-landmark sequences are projected out-of-sample via Nyström extension, filling missing query-to-landmark entries with transform-specific landmark means (pulling weakly overlapping points toward the centroid). Out-of-sample placement is flagged confident only when **both** conditions hold (`AND`, not `OR`): resolved-landmark fraction `>= 0.9` (`CONFIDENT_LANDMARK_FRACTION = 0.9`) **AND** median shared overlap among resolved landmarks `>= confident_shared(columns)` (`CONFIDENT_SHARED_FRACTION = 0.5`, capped at `CONFIDENT_SHARED_CAP = 300`).
- **Trees (`trees.py`):** Builds Neighbor-Joining trees internally (`neighbor_join`) over a mutually comparable sequence subset, clamps negative branch lengths to zero (`clamp_negative`), and roots at a designated reference tip (`root_at_tip`) or by midpoint (`midpoint_root`).

### Binary Alignment Raster Format (`alignment.py`)

`alignment.py` packs each row's non-gap nucleotide span (`[first, last]`) into compact byte arrays (`_pack`, `_span_cells`) indexed by `row_offsets` alongside per-column nucleotide profiles (`column_profiles`), serializing gzipped binary containers unpacked client-side (`unpack_row`).
