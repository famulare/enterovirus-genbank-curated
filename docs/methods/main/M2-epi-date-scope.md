# M2. Temporal, Geographic, Epidemiologic, and Sequence-Scope Harmonization

> *Snapshot:* `enterovirus-genbank-curated` v6.0.0 (Schema 4.0.0, commit `47e1e92`, GenBank query `2026-05-07`).

Collection dates preserve both temporal granularity and provenance across all 24,305 canonical records. Of 12,992 records dated to the year, 11,311 were deposited as years, 1,672 had a year inferred from a surveillance identifier, and 9 were curated. For 121 records with a reported interval, `collection_date` stores the midpoint year rounded down alongside explicit bounds in `collection_year_earliest` and `collection_year_latest`. The parser declines malformed deposited dates rather than falling through to identifier heuristics, leaving 2,894 records undated. Geography is parsed from `/geo_loc_name` into `country`, `admin1`, and sub-admin1 `locality`. Epidemiologic fields (`sample_origin`, `surveillance_stream`, `specimen_type`) follow explicit deposit evidence rather than legacy defaults such as assumed stool, with specimen-text origin inference restricted to poliovirus. `sequence_scope` classifies poliovirus records by annotation and length rather than observed aligned coverage and is `not_applicable` for all non-polio records.

**Telescopes to (Scale 2 roots):** [`T05`](../supplement/T05-dates-geo-epi-scope.md), [`C05`](../supplement/C05-temporal-epi-curation-policy.md)
