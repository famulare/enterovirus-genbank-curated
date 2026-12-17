## T08. Structural Non-Coding Region (5'NCR and 3'NCR) Covariance-Model Alignment

> **Node:** `T08` (`computational`) | **Supports:** transitive prerequisite | **Requires:** `T07` | **References:** none

### Structural Covariance Models and Pinned Toolchain

Because enterovirus 5' and 3' non-coding regions (NCRs) evolve under conserved RNA secondary-structure constraints (cloverleaf, IRES domains II–VI, and 3' stem-loops) where primary-sequence aligners misplace stems, `align/structural.py` aligns NCR blocks using `Infernal 1.1.5` (`cmalign`, `--threads 8`, pinned in `registry/toolchain.json`) against pre-built, SHA-256-pinned covariance models (`registry/alignment_seeds/`, managed by `align/seeds.py`):

- **Serotype-specific models (`PV1`, `PV2`, `PV3`):** `pv{1,2,3}_ncr_5p.cm` and `pv{1,2,3}_ncr_3p.cm`.
- **Poliovirus and cross-species models (`POLIO`, `NPEV`, `EV`):** `polio_ncr_{5p,3p}.cm` for `POLIO_unified` and `npev_ncr_{5p,3p}.cm` for `NPEV_unified` and `EV_unified`.

### Artifact-Specific NCR Acceptance Windows

Before invoking `cmalign`, `align/structural.py` filters segmented `ncr5` and `ncr3` fragments (`T07`) against artifact-specific length bounds declared in `align/contract.py` (`Table S4`):

| Artifact(s) | 5'NCR Acceptance Window (nt) | 3'NCR Acceptance Window (nt) | Out-of-Window Handling |
|---|---|---|---|
| `PV1_unified`, `PV2_unified`, `PV3_unified`, `POLIO_unified` | `50–1,000` | `20–150` | Excluded NCR block is gap-padded; canonical row is retained |
| `EV_unified` | `50–1,000` | `20–350` | Excluded NCR block is gap-padded; canonical row is retained |
| `NPEV_unified` | `>=50` (no upper ceiling) | `>=20` (no upper ceiling) | Excluded NCR block is gap-padded; canonical row is retained |

Fragments shorter than the lower bound lack structural anchor power; upper bounds on poliovirus and `EV_unified` exclude misannotated polyprotein or chimeric flanks from distorting covariance-model alignment. Every `method = "noncoding"` record passing the 5'NCR homology floor (`T07`) is offered directly to the 5'NCR block. Excluded fragments never drop a record from the alignment; `align/stitch.py` pads the excluded NCR block with gaps and records the omission in per-artifact coverage and provenance outputs.
