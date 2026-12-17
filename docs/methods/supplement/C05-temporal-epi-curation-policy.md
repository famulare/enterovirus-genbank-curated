## C05. Temporal and Epidemiologic Metadata Curation Policy

> **Node:** `C05` (`curation`) | **Supports:** `M2`, `M5` | **Requires:** `T05`, `C01` | **References:** none

### Non-Imputation Policy for Temporal and Epidemiologic Fields

Temporal (`collection_date`, `collection_date_precision`, `collection_date_range`) and epidemiologic (`sample_origin`, `surveillance_stream`, `specimen_type`) curation enforces strict non-imputation: ambiguous or missing metadata remain blank (`declined` or `NA`) rather than inheriting legacy defaults (such as assuming `stool` for every poliovirus isolate or imputing mid-year dates from publication dates).

### Six-Step Operational Temporal and Epidemiologic Curation Protocol

1. **Evidence acquisition:** Triage poliovirus records with missing or malformed `/collection_date` (`2,894` missing corpus-wide), implausible collection years (e.g., post-submission or pre-1930 artifacts), or declined epidemiologic fields (`4,969` origin, `18,356` stream, `12,617` specimen) using linked publications (`references.tsv.gz`) and primary surveillance reports.
2. **Record linkage:** Verify that any published sampling date, host status, clinical presentation (`AFP/clinical` vs. `healthy/community`), or environmental sampling site unambiguously maps to the specific GenBank `accession` / `version` via isolate identifier and country.
3. **Adjudication:** Preserve the exact reported temporal granularity (`day`, `month`, `year`, or bounded `range` with midpoint year rounded down in `collection_date` and `earliest..latest` in `collection_date_range`). Assign `vaccine`, `vaccine/reference`, or `engineered/lab` epidemiologic tiers only when primary documentation establishes non-surveillance origin; never infer `stool` or `AFP/clinical` from absence of evidence.
4. **Recorded fields:** Append `date_override` or `manual_override` entries to `registry/decisions.tsv` (`C01`) with explicit `reason` and verifiable `evidence_reference`.
5. **Validation:** Rebuild and run `tests/test_curated_date_precision.py` alongside `validation/invariants.py` (`T11`) to verify precision-field coupling (`collection_date_precision == "NA"` iff `collection_date == ""`; `collection_date_range` populated iff `precision == "range"`).
6. **Review-register refresh:** Reconcile modified poliovirus records in `registry/review_register.tsv.gz` (`C02`).

### Historical Case Studies

In transitioning from legacy curation to Schema 4.0.0, the `default_stool` assumption was removed from `derive/epi.py`, malformed `/collection_date` strings were barred from falling through to isolate-identifier heuristics (`T05`), and NPEV records began receiving the same evidence-first epidemiologic rules without manual overrides (`11,975` origin, `3,316` stream, `8,279` specimen populated).
