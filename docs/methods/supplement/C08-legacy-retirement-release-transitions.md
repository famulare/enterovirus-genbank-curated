## C08. Legacy Provenance Retirement and Cross-Release Transition Accounting

> **Node:** `C08` (`curation`) | **Supports:** `M7` | **Requires:** `C01` | **References:** `T12`

### Legacy Provenance Retirement

Early releases (v1.x–v3.x) inherited flat manual spreadsheets and pre-modular heuristics (`registry/legacy/README.md`). Across Releases 4.0.0–6.0.0, legacy artifacts were consolidated into verifiable primitives without erasing audit history:

- **Unified decision ledger:** Separate legacy CSV override tables (`manual_review_overrides.csv`, `carve_exclusions_confirmed.csv`, `date_review_overrides.csv`, `isolate_linkage_manual_verified.csv`, etc.) were merged into `registry/decisions.tsv` (`C01`), retaining replaced entries under `retired` (`210` rows) and `superseded` (`44` rows) statuses rather than deleting them.
- **Retirement of legacy alignment tier heuristics:** In `align/population.py`, the legacy 2.4.1 `sequence_evidence.tsv.gz` backbone/addon heuristic was retired for future `evgc alignment-build` runs (`T07`, `T10`); the 24 alignment files carried forward from `5.5.0` in Release 6.0.0 retain their historical tier labels (including `5,152` `addon` rows in `EV_unified`).
- **Removal of implicit defaults:** Legacy defaults (`default_stool` for poliovirus specimens, the `\bPAT\b` construct shortcut, and silent fallback from malformed `/collection_date` to isolate-identifier year heuristics) were replaced by explicit rules and recorded blanks in `final/audit/projection_provenance.tsv.gz` (`T04`, `T05`, `T11`).

### Cross-Release Transition Accounting

Release records (`RELEASES.md`, `CHANGELOG.md`, `docs/reproducibility.md`) document byte-level and record-level transitions between versions:

- **Built vs. carried-forward files:** `final/audit/release_file_manifest.tsv` records `69` `file_bytes` SHA-256 hashes (plus one self entry) with exact `origin` stamps (`build-source`, `build-metadata`, `carried@<commit>`, or `assembly`). Release 6.0.0 carries forward the verified `5.5.0` alignment bytes (24 files) and DuckDB archive while rebuilding canonical metadata, dictionaries, and audit tables via `evgc build-metadata` (`T12`).
- **Pinning across revisions:** Manuscripts cite `release_version` (`6.0.0`), `schema_version` (`4.0.0`), data commit `47e1e92851401491c04513c580784c125c673e06` (tag `v6.0.0` at `599b49cf558c934cb3b161b2300558b4fab01d78`), and `inventory_sha256` (`496e0b9f39efa6d5d9e09f05a956aba266639da5a082a77ccef8ce81a0718099`) so the exact data snapshot remains retrievable independently of subsequent documentation commits.
