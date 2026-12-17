## T05. Temporal, Geographic, Epidemiologic, and Sequence-Scope Derivation Rules

> **Node:** `T05` (`computational`) | **Supports:** `M2`, `M5` | **Requires:** `T03`, `C01` | **References:** none | **Companion curation:** `C05`

### Collection Dates (`collection_date`, `collection_date_precision`, `collection_year_earliest`, `collection_year_latest`)

`derive/dates.py` and `derive/date_identifiers.py` parse temporal metadata while keeping precision and source distinct:

1. **Ledger override:** Active `date_override` entries in `registry/decisions.tsv` take precedence (`9` year, `4` day, `1` month curated dates).
2. **Deposited `/collection_date`:** Parsed into `day` (`YYYY-MM-DD`: `6,837` deposited, `6,841` total including curated), `month` (`YYYY-MM`: `1,456` deposited, `1,457` total including curated), `year` (`YYYY`: `11,311` deposited), or bounded `range` (`121` rows, where `collection_date` stores the midpoint year rounded down and `collection_year_earliest` / `collection_year_latest` store the interval bounds). **Refusal rule:** if `/collection_date` is present but malformed or unparseable, the parser declines without falling through to isolate-identifier year extraction (zero malformed-date refusals occurred in Release 6.0.0).
3. **Surveillance-identifier year recovery:** Invoked only when `/collection_date` is absent, recovering `1,672` year-precision dates (bringing total year-precision rows to `12,992`) while suppressing ambiguous numeric serials; an explicit-designation second pass can recover a year after the numeric-token suppressor. After curation and recovery, `2,894` records remain undated (`collection_date_precision = NA`, all carrying `no_date_deposited`; zero date declines in `Table S1`).

### Geography (`country`, `admin1`, `locality`)

`derive/geo.py` parses `/geo_loc_name` using the grammar `country[: region[, finer detail]]`. `country` and `admin1` are transported directly as parsed deposit names (no ISO-3166 crosswalk is applied). `locality` is projected by `R-GEO-LOCALITY-2`, holding the full remainder after the first colon when a comma supplies finer sub-admin1 detail and blanking duplicates under three explicit provenance bases: `duplicate_of_admin1_suppressed`, `no_admin1_deposited`, and `no_geography_deposited`.

### Epidemiologic Metadata (`sample_origin`, `surveillance_stream`, `specimen_type`)

`derive/epi.py` applies evidence-first rules across both partitions (`11,975` NPEV `sample_origin`, `3,316` `surveillance_stream`, and `8,279` `specimen_type` populated; `4,969`, `18,356`, and `12,617` declined corpus-wide):

- **`sample_origin`:** Curated override (`vaccine` is ledger-only), `/host` pattern (`human` or `non-human`), GenBank division (`ENV` -> `human`, `PAT` -> `non-human`), and finally specimen-text inference from `/isolation_source`—which is **restricted to `virus_group == "poliovirus"`** (non-polio records lacking `/host` and division decline rather than applying an uncalibrated heuristic).
- **`surveillance_stream`:** Curated override (`vaccine/reference` and `engineered/lab` are ledger-only), then `/isolation_source` tested in strict order: (1) `environmental`, (2) `healthy/community` (tested before clinical because healthy contacts of AFP cases mention both), (3) `AFP/clinical`; if none match, the valueless `/environmental_sample` qualifier emits `environmental` unless `/isolation_source` names an individual clinical specimen.
- **`specimen_type`:** `stool` (emitted only when named; legacy `default_stool` is not inherited), `respiratory`, `environmental`, `CNS`, or `serum`.

### Genomic Coverage (`sequence_scope`)

`derive/scope.py` assigns `sequence_scope` by annotation and length (not observed aligned coverage) for `virus_group == "poliovirus"`: `complete_genome`, `capsid`, `vp1_complete`, `vp1_partial`, or `other_fragment`. All `14,216` non-polio records receive `not_applicable`.
