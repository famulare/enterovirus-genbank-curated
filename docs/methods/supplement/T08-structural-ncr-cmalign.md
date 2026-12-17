## T08. Structural Non-Coding Region (5'NCR and 3'NCR) Covariance-Model Alignment

> **Node:** `T08` (`computational`) | **Supports:** transitive prerequisite | **Requires:** `T07` | **References:** none

### Structural Covariance Models and Match-Column Projection

Enterovirus 5' and 3' non-coding regions (NCRs) evolve under conserved RNA secondary structure (cloverleaf, IRES domains II–VI, 3' stem-loops). `align/structural.py` aligns NCR fragments using `Infernal 1.1.5` (`cmalign`, pinned in `registry/toolchain.json`, with `--cpu` pinned to the build worker count—`8` in carried `5.5.0` provenance—rather than leaving Infernal's thread count unpinned) against SHA-256-pinned covariance models (`registry/alignment_seeds/`, managed by `align/seeds.py`):

- **Serotype-specific models (`PV1`, `PV2`, `PV3`):** `pv{1,2,3}_ncr_5p.cm` and `pv{1,2,3}_ncr_3p.cm`.
- **Poliovirus and cross-species models (`POLIO`, `NPEV`, `EV`):** `polio_ncr_{5p,3p}.cm` for `POLIO_unified` and `npev_ncr_{5p,3p}.cm` for `NPEV_unified` and `EV_unified`.

After `cmalign` emits Stockholm output, `_match_columns` retains only model consensus/match columns (`#=GC RF`, non-gap) and **discards insert-column residues**. Consequently, NCR blocks are fixed-width structural projections rather than insertion-preserving alignments even inside the unified stack (`T10`).

### Artifact-Specific NCR Acceptance Windows

Before invoking `cmalign`, `align/structural.py` filters segmented `ncr5` and `ncr3` fragments (`T07`) against length windows declared in `align/contract.py` (`Table S4`):

| Artifact(s) | 5'NCR Acceptance Window (nt) | 3'NCR Acceptance Window (nt) | Out-of-Window Handling |
|---|---|---|---|
| `PV1_unified`, `PV2_unified`, `PV3_unified`, `POLIO_unified` | `50–1,000` | `20–150` | Excluded NCR block is gap-padded; canonical row is retained |
| `EV_unified` | `50–1,000` | `20–350` | Excluded NCR block is gap-padded; canonical row is retained |
| `NPEV_unified` | `>=50` (no upper ceiling) | `>=20` (no upper ceiling) | Excluded NCR block is gap-padded; canonical row is retained |

Every `method = "noncoding"` record passing the 5'NCR homology floor (`T07`) is offered directly to the 5'NCR block (never 3'NCR). Excluded or absent fragments never drop a canonical row; `align/stitch.py` pads the block with gaps and records the omission in provenance and coverage sidecars.
