## T02. Sabin Reference Coordinate Frame and Ungapped k-mer Sequence Evidence Engine

> **Node:** `T02` (`computational`) | **Supports:** transitive prerequisite | **Requires:** `T01` | **References:** none

### Sabin Reference Coordinate Frame

`derive/regions.py` defines the fixed reference coordinate system from the three canonical Sabin vaccine strains: Sabin 1 (`AY184219.1`, 7,441 nt), Sabin 2 (`AY184220.1`, 7,439 nt), and Sabin 3 (`AY184221.1`, 7,432 nt). Each genome is partitioned into 13 non-overlapping regions—2 untranslated regions (`5'UTR`, `3'UTR`) and 11 mature peptides (`VP4`, `VP2`, `VP3`, `VP1`, `2A`, `2B`, `2C`, `3A`, `3B`, `3C`, `3D`, with `3D` absorbing the terminal polyprotein stop codon)—yielding 39 coordinate intervals exported in `final/alignments/reference_region_coordinates.tsv`.

### Ungapped k-mer Sequence Evidence Engine

To evaluate poliovirus serotype and Sabin divergence without circular dependence on multiple-sequence alignments, `derive/evidence.py` aligns each query sequence (both forward and reverse-complement orientations) against all three Sabin references via an ungapped diagonal seed-and-extend matcher:

| Parameter | Constant | Value | Role |
|---|---|---:|---|
| Seed length | `SEED` | `12` nt | Exact ungapped k-mer match to Sabin reference |
| Diagonal support floor | `MIN_DIAGONAL_ANCHORS` | `5` anchors | Minimum collinear seeds on a dominant diagonal to accept placement |
| Minimum VP1 overlap | `MIN_VP1_NT` | `50` nt | Floor for VP1-based divergence scoring |
| Minimum P1 capsid overlap | `MIN_CAPSID_NT` | `50` nt | Floor for P1-capsid fallback scoring when VP1 `<50` nt |
| Implausible divergence ceiling | `IMPLAUSIBLE_DIVERGENCE_PCT` | `40.0%` | Above ceiling, sequence evidence is refused as non-homologous/corrupt |
| Homogeneity chunk width | `CAPSID_HOMOGENEITY_CHUNK_NT` | `150` nt | Non-overlapping capsid sub-windows for recombination/chimera screening |
| Minimum chunk length | `MIN_HOMOGENEITY_CHUNK_NT` | `30` nt | Minimum aligned bases per chunk |
| Minimum chunks required | `MIN_HOMOGENEITY_CHUNKS` | `2` chunks | Minimum chunks to evaluate spatial homogeneity |
| Maximum chunk deviation | `MAX_CAPSID_CHUNK_DEVIATION_PCT` | `15.0%` | Max divergence spread across capsid chunks before refusing homogeneous call |
| VP1 homogeneity bypass floor | `VP1_HOMOGENEITY_FLOOR_NT` | `300` nt | VP1 spans `>=300` nt evaluate VP1 directly without P1 chunk veto |

Nucleotide divergence is computed over unambiguous `A/C/G/T` matched sites, rounded to 3 decimal places, and compared against thresholds using exact `Decimal` arithmetic to eliminate floating-point boundary drift. All per-record divergence measurements are exported to `final/audit/classification_divergence.tsv.gz`.
