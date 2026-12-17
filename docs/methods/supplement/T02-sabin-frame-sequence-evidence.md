## T02. Sabin Reference Coordinate Frame and Ungapped k-mer Sequence Evidence Engine

> **Node:** `T02` (`computational`) | **Supports:** transitive prerequisite | **Requires:** `T01` | **References:** none

### Sabin Reference Coordinate Frame

`derive/regions.py` defines the fixed reference coordinate system from Sabin 1 (`AY184219.1`, 7,441 nt), Sabin 2 (`AY184220.1`, 7,439 nt), and Sabin 3 (`AY184221.1`, 7,432 nt). Each genome is partitioned into 13 non-overlapping intervals—two untranslated regions labeled `5UTR` and `3UTR` and 11 mature peptides (`VP4`, `VP2`, `VP3`, `VP1`, `2A`, `2B`, `2C`, `3A`, `3B`, `3C`, `3D`, with `3D` absorbing the terminal stop codon)—yielding 39 coordinate rows in `final/alignments/reference_region_coordinates.tsv`.

### Ungapped k-mer Sequence Evidence Engine

To measure Sabin divergence without circular dependence on multiple-sequence alignments, `derive/evidence.py` compares each query sequence (forward and reverse-complement orientations) against a selected Sabin reference (determined by organism serotype or capsid homology; absent when no serotype can be selected) using an ungapped diagonal seed-and-extend matcher:

| Parameter | Constant | Value | Role |
|---|---|---:|---|
| Seed length | `SEED` | `12` nt | Exact ungapped k-mer match to selected Sabin reference |
| Diagonal support floor | `MIN_DIAGONAL_ANCHORS` | `5` anchors | Minimum collinear seeds on a dominant diagonal to accept placement |
| Minimum VP1 overlap | `MIN_VP1_NT` | `50` nt | Floor of unambiguous `A/C/G/T` bases for VP1 divergence |
| Minimum P1 capsid overlap | `MIN_CAPSID_NT` | `50` nt | Floor for P1-capsid fallback when VP1 `<50` nt |
| Implausible divergence ceiling | `IMPLAUSIBLE_DIVERGENCE_PCT` | `> 40.0%` | Strict greater-than cutoff; above ceiling, placement is rejected |
| Homogeneity chunk width | `CAPSID_HOMOGENEITY_CHUNK_NT` | `150` nt | Non-overlapping sub-windows for localized-artifact screening |
| Minimum chunk length | `MIN_HOMOGENEITY_CHUNK_NT` | `30` nt | Minimum unambiguous bases per chunk |
| Minimum chunks required | `MIN_HOMOGENEITY_CHUNKS` | `2` chunks | Fewer than two qualifying chunks declines the homogeneity check |
| Maximum chunk deviation | `MAX_CAPSID_CHUNK_DEVIATION_PCT` | `15.0%` | Every qualifying chunk must lie within `15.0%` of the whole window's divergence rate |
| VP1 homogeneity bypass floor | `VP1_HOMOGENEITY_FLOOR_NT` | `300` nt | VP1 spans `>=300` nt bypass `_capsid_homogeneous` |

Nucleotide divergence is computed over unambiguous `A/C/G/T` sites, rounded to 3 decimal places, and compared against thresholds using exact `Decimal` arithmetic. All per-record measurements are exported to `final/audit/classification_divergence.tsv.gz`.
