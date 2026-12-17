## T13. Browser Explorer Analytical Algorithms and Binary Raster Format

> **Node:** `T13` (`computational`) | **Supports:** `M6` | **Requires:** `T11` | **References:** `T09`, `T10`

### Static Precomputation and Coordinate Projection

The browser explorer (`site/pipeline/`) is a static, read-only web application whose data payloads are precomputed offline from Release 6.0.0 (`site/pipeline/contract.py`, `frame.py`, `reference.py`):

- **Panel alignment sources:** Poliovirus serotype panels (`PV1`, `PV2`, `PV3`) read directly from the Sabin-anchored per-serotype alignments (`PV1_unified`, `PV2_unified`, `PV3_unified`; `T09`). Non-polio (`NPEV`) and combined (`all`) panels read from `EV_unified` (`T10`, **not** `NPEV_unified`) and project columns onto Sabin 1 (`AY184219.1`) reference coordinates so every panel shares a uniform genomic axis.
- **Divergence profiles (`divergence.py`):** Computes per-record nucleotide and amino-acid divergence against the panel reference over comparable ungapped sites, adding deterministic accession-hashed visual jitter for scatter plots without altering underlying values.

### Pairwise Distances, Landmark MDS Embedding, and Trees

- **Pairwise distances (`distances.py`):** Evaluates Hamming/p-distance over unambiguous `A/C/G/T` shared sites, enforcing a minimum ungapped overlap of `50` nt (`30` nt in `3'NCR`, rounded up to whole codons for coding regions). Pairs below the overlap floor are marked missing (`NaN`).
- **Landmark MDS + Nyström projection (`embed.py`):** Selects up to `LANDMARK_CAP = 1,500` landmarks from a deterministic `CANDIDATE_POOL = 6,000` sequences stratified by coverage and diversity. Missing entries in the landmark distance matrix are filled with transform-specific landmark means prior to double-centering; classical multidimensional scaling clips negative eigenvalues to zero. Non-landmark sequences are projected out-of-sample via Nyström extension, flagging coordinates as confident when a sequence has valid distances to `>= 90%` of landmarks (`CONFIDENT_LANDMARK_FRACTION = 0.9`) or shares `>= 50%` overlap (`CONFIDENT_SHARED_FRACTION = 0.5`, capped at `CONFIDENT_SHARED_CAP = 300`).
- **Trees (`trees.py`):** Constructs Neighbor-Joining trees internally (`neighbor_join`) from pairwise distance matrices, clamps negative branch lengths to zero (`clamp_negative`), and roots either at a designated reference tip (`root_at_tip`) or by midpoint (`midpoint_root`).

### Binary Alignment Raster Format (`alignment.py`)

To render thousands of sequences smoothly in the browser, `alignment.py` packs each row's non-gap nucleotide span (`[first, last]`) into compact byte arrays (`_pack`, `_span_cells`) indexed by `row_offsets` alongside precomputed per-column nucleotide profiles (`column_profiles`), writing gzipped binary containers unpacked on demand client-side (`unpack_row`).
