## T05. Temporal, Geographic, Epidemiologic, and Sequence-Scope Derivation Rules

> **Node:** `T05` (`computational`) | **Supports:** `M2`, `M5` | **Requires:** `T03`, `C01` | **References:** none | **Companion curation:** `C05`

### Collection Dates (`collection_date`, `collection_date_precision`, `collection_date_range`)

`derive/dates.py` and `derive/date_identifiers.py` parse temporal metadata under strict non-imputation guards:

1. **Ledger override:** Active `date_override` entries in `registry/decisions.tsv` take precedence (`C05`).
2. **Deposited `/collection_date`:** Parsed into ISO-8601 `day` (`YYYY-MM-DD`, `6,841` rows), `month` (`YYYY-MM`, `1,457` rows), `year` (`YYYY`, `12,992` rows), or bounded `range` (`121` rows, where `collection_date` stores the midpoint year rounded down and `collection_date_range` stores `earliest..latest`). **Refusal guard:** if `/collection_date` is present but malformed or unparseable, the parser **declines** without falling through to isolate-identifier year extraction.
3. **Identifier year recovery:** Invoked only when `/collection_date` is absent. Extracts unambiguous 4-digit years (or structured country/year isolate tokens) while suppressing ambiguous numeric serials; an explicit-designation second pass can recover a year after the numeric-token suppressor when an explicit isolate/strain year format is present. Missing dates receive `collection_date_precision = NA` (`2,894` rows).

### Geographic Normalization (`country_iso3`)

`derive/geo.py` maps `/geo_loc_name` and legacy `/country` prefixes (splitting on `:` before subnational detail) through a deterministic synonym table to ISO-3166-1 alpha-3 codes (`country_iso3`), resolving historical country names (e.g., `Zaire` -> `COD`, `Czechoslovakia` -> declined if post-split ambiguous) and declining unresolvable or multi-country strings.

### Epidemiologic Metadata (`sample_origin`, `surveillance_stream`, `specimen_type`)

`derive/epi.py` runs identical evidence-first rules across **both** poliovirus and NPEV partitions (populating `11,975` NPEV `sample_origin`, `3,316` `surveillance_stream`, and `8,279` `specimen_type` rows; declining `4,969`, `18,356`, and `12,617` records across the corpus):

- **`sample_origin`:** `human` (human `/host`, human specimen keyword in `/isolation_source`, or `ENV` division), `non-human` (named non-human `/host` or `PAT` division), or `vaccine` (ledger-only; never emitted by rule).
- **`surveillance_stream`:** Tested in priority order: `healthy/community` (tested **before** clinical because healthy contacts of cases mention both), `AFP/clinical`, `environmental` (sewage/wastewater keywords or valueless `/environmental_sample` flag when no specimen is named); `vaccine/reference` and `engineered/lab` are ledger-only.
- **`specimen_type`:** `stool` (only when explicitly named—no `default_stool` assumption), `respiratory`, `environmental`, `CNS`, or `serum`.

### Genomic Coverage (`sequence_scope`)

`derive/scope.py` assigns `sequence_scope` for `virus_group == "poliovirus"` (`not_applicable` for all NPEV records) using GenBank feature labels, definition text, and Sabin VP1 length bounds: `complete_genome`, `capsid` (P1/capsid precursor), `vp1_complete` (VP1 feature at canonical length), `vp1_partial` (VP1 named below canonical length), or `other_fragment` (named non-VP1 region or other fragment).
