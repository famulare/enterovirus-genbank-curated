## T04. Enterovirus Typing, Poliovirus Classification, Isolate Linkage, and Construct Rules

> **Node:** `T04` (`computational`) | **Supports:** `M1`, `M5` | **Requires:** `T02`, `T03`, `C01` | **References:** none | **Companion curation:** `C04`

### Enterovirus Typing (`virus_type`)

`derive/typing.py` normalizes enterovirus types into an open canonical nomenclature (`PV1`–`PV3`, `CVA`/`CVB`, `E`, `EV-`, `RV-`). Typing follows: (1) active `registry/decisions.tsv` override; (2) NCBI `organism_name` or depositor `definition` parse (a name can supply `virus_type` on its own without requiring sequence corroboration); (3) capsid amino-acid serotype evidence (`T02`) for poliovirus records lacking a typed name. Unresolvable records decline (`44` poliovirus and `1,421` non-polio records blank; `1,465` total).

### Poliovirus Classification (`poliovirus_classification`)

`derive/classification.py` implements repository-defined classification rules (informed by, rather than strictly prescribed by, GPLN thresholds) for `virus_group == "poliovirus"` (blank for non-polio records) in strict precedence order:

| Precedence | Branch | Condition / Rule | Outcome |
|---:|---|---|---|
| 1 | Ledger override | Active curated classification override in `registry/decisions.tsv` | Curated tier (`manual_override=TRUE`) |
| 2 | Named wild reference | `/strain` or `/isolate` matches declared `wild_reference_strains` | `wild` (`20` rows) |
| 3 | Serotype gate | Requires usable serotype from `organism_name` or sequence evidence | Blank classification, `unresolved` evidence basis if absent |
| 4 | Text fallback (no measurement) | When VP1/P1 divergence is absent, parses deposit text and deposited `references.tsv.gz` titles | Emits only `wild` (`504`), `VDPV` (`47`), or `Sabin-like` (`16`); `567` total; otherwise declines |
| 5 | Sequence divergence (`T02`) | Exact `Decimal` comparison on VP1 (or P1 fallback): `<1.0%` (PV1/PV3) or `<0.6%` (PV2) vs. `>=15.0%` | `<` ceiling: `cVDPV`/`iVDPV` if attested (`ATTESTED_OVER_SABIN_LIKE`, `22` rows), else `Sabin-like`. `>=15.0%`: `wild`. Intermediate band: refined to `cVDPV`/`iVDPV` by record text (`247` rows), otherwise emits broad `VDPV` (`395` rows) |
| 6 | Automatic isolate linkage | `derive/isolate_linkage.py` propagates an unambiguous non-generic isolate/strain classification to unmeasured siblings | `isolate_linked_inference` (`188` rows; distinct from `249` lineage inferences and from explicit `isolate_linkage_approval` overrides) |

Distinct from the `395` unrefined `VDPV` calls, `461` poliovirus records are declined (`final_value = ""`).

### Engineered Constructs (`engineered_or_construct`)

`derive/engineered.py` evaluates construct status across all `24,305` canonical records in order: (1) active curated ledger adjudication; (2) an `ADJUDICATION_OPEN` fallback branch (`LY501105`, `LZ216100`) that declines if no ledger ruling exists (superseded in Release 6.0.0 by active ledger rulings shipping both records as `FALSE` with `curated_adjudication`, leaving zero blank construct flags); (3) structural signal (`division == "SYN"` or `organism_name == "synthetic construct"`), promoted across byte-identical sequence deposits. No patent-division (`PAT`) shortcut is used (that legacy heuristic was retired; see `docs/history.md`). Across Release 6.0.0, `46` records ship `TRUE` (`41` poliovirus, `5` non-polio); `FALSE` can reflect either an explicit curator ruling or absence of a positive construct signal and does not alone establish natural infection.
