## C05. Temporal and Epidemiologic Metadata Curation Policy

> **Node:** `C05` (`curation`) | **Supports:** `M2`, `M5` | **Requires:** `T05`, `C01` | **References:** none

### Non-Imputation Policy for Temporal and Epidemiologic Fields

Temporal (`collection_date`, `collection_date_precision`, `collection_year_earliest`, `collection_year_latest`) and epidemiologic (`sample_origin`, `surveillance_stream`, `specimen_type`) curation enforces non-imputation: ambiguous or missing metadata stay blank rather than inheriting legacy defaults (such as assuming `stool` for poliovirus isolates or substituting publication years for collection dates).

### Operational Temporal and Epidemiologic Curation Instructions

Follow these six steps when curating temporal or epidemiologic metadata:

1. **Acquire evidence:** Triage poliovirus records with missing or malformed `/collection_date` (`2,894` undated corpus-wide), implausible collection years, or declined epidemiologic fields (`4,969` origin, `18,356` stream, `12,617` specimen) using linked publications (`references.tsv.gz`) and surveillance reports.
2. **Link records:** Verify that any published sampling date, host status, clinical presentation (`AFP/clinical` vs. `healthy/community`), or environmental sampling site maps unambiguously to the specific GenBank `accession` and `version` via isolate identifier and `country` / `admin1` / `locality`.
3. **Adjudicate:** Preserve the exact reported temporal granularity (`day`, `month`, `year`, or `range` with midpoint year rounded down in `collection_date` and explicit bounds in `collection_year_earliest` and `collection_year_latest`). Assign `vaccine`, `vaccine/reference`, or `engineered/lab` tiers only when primary documentation establishes non-surveillance origin; never infer `stool` or `AFP/clinical` from absence of evidence.
4. **Record fields:** Append `date_override` or `manual_override` rows to `registry/decisions.tsv` (`C01`) with `new_value`, `reason`, and `evidence_reference`.
5. **Validate candidate:** Follow the scratch-build sequence in `C02` (`registry/README.md`, using `--allow-review-downgrade` when previously vouched inputs changed) and run `pytest tests/test_curated_date_precision.py` to verify precision-field coupling (`collection_date_precision == "NA"` iff `collection_date == ""`; `collection_year_earliest` and `collection_year_latest` populated for interval records).
6. **Refresh review register and stage:** Complete explicit sign-off, commit `registry/`, and stage per `C02`.

### Historical Case Studies

In transitioning to Schema 4.0.0, the `default_stool` assumption was removed from `derive/epi.py`, malformed `/collection_date` strings were barred from falling through to isolate-identifier year recovery (`T05`), and non-polio records received the same rule-based epidemiologic extraction (except specimen-text origin inference, which remains poliovirus-only) outside the systematic batch review applied to poliovirus (`11,975` origin, `3,316` stream, `8,279` specimen populated; single targeted manual overrides exist on origin and stream).
