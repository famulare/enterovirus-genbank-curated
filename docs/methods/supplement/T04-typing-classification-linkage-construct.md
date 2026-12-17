## T04. Enterovirus Typing, Poliovirus Classification, Isolate Linkage, and Construct Rules

> **Node:** `T04` (`computational`) | **Supports:** `M1`, `M5` | **Requires:** `T02`, `T03`, `C01` | **References:** none | **Companion curation:** `C04`

### Enterovirus Typing (`virus_type`)

`derive/typing.py` normalizes enterovirus types into an open canonical nomenclature (`PV1`, `PV2`, `PV3` for poliovirus; `CVA`/`CVB` + number for coxsackieviruses; `E` + number for echoviruses; `EV-`/`RV-` + species letter and number for numbered enteroviruses/rhinoviruses). For polioviruses, serotype precedence is: (1) active `registry/decisions.tsv` override; (2) NCBI organism/definition/qualifier serotype parse corroborated by Sabin sequence evidence (`T02`); (3) Sabin sequence-evidence best match when metadata omits serotype. Conflicting metadata and sequence evidence decline rather than guess (`44` poliovirus and `1,421` NPEV records declined/blank; `1,465` total).

### Poliovirus GPLN Classification (`poliovirus_classification`)

`derive/classification.py` assigns Global Polio Laboratory Network (GPLN) tiers for `virus_group == "poliovirus"` (blank for NPEV) by evaluating rules in strict precedence order:

| Precedence | Branch | Condition / Rule | Outcome |
|---:|---|---|---|
| 1 | Ledger override | Active `manual_override`, `legacy_classification_override`, or `isolate_linkage_approval` in `registry/decisions.tsv` | Curated tier |
| 2 | Sequence-evidence gate | From `T02`: VP1 divergence (`>=50` nt) preferred; P1 capsid fallback (`>=50` nt) if VP1 `<50` nt. Refuse if divergence `>=40.0%` or capsid chunks fail homogeneity (`>15.0%` deviation across `>=2` chunks of `>=30` nt when VP1 `<300` nt). | `Sabin-like` if `<1.0%` (PV1/PV3) or `<0.6%` (PV2); `wild` if `>=15.0%`; intermediate zone (`[1.0%, 15.0%)` PV1/PV3 or `[0.6%, 15.0%)` PV2) requires attestation |
| 3 | Attestation override of Sabin-like | Explicit primary-source or metadata attestation in `ATTESTED_OVER_SABIN_LIKE = {"cVDPV", "iVDPV"}` (excludes `cVDPV-n` and never overrides `wild`) | Promotes low-divergence VDPV isolates to `cVDPV` / `iVDPV` |
| 4 | Metadata / reference-title fallback | Requires a usable serotype (`PV1`/`PV2`/`PV3`) first; parses strain/definition/note/reference-title keywords (`Sabin`, `nOPV`, `cVDPV`, `iVDPV`, `VDPV`, `wild`) | Matching tier; otherwise **decline** (`461` declined) |

### Isolate Linkage and Engineered Constructs

`derive/isolate_linkage.py` propagates verified classifications across multi-record deposits sharing an unambiguous isolate identifier only when explicitly approved via `isolate_linkage_approval` ledger rows (never blind propagation across unverified shared names). `derive/engineered.py` flags `engineered_or_construct` (`TRUE` for `46` records; `FALSE` otherwise) when GenBank division (`PAT`/`SYN`), structural cloning/chimera/infectious-clone/replicon/mutant markers, or curated adjudication (`C04`) establish laboratory construction rather than natural infection or standard vaccine/surveillance isolation.
