## C08. Legacy Provenance Retirement and Cross-Release Transition Accounting

> **Node:** `C08` (`curation`) | **Supports:** `M7` | **Requires:** `C01` | **References:** `T12`

### Legacy Provenance Retirement

Early releases (v1.x–v3.x) inherited flat manual curation spreadsheets and pre-modular heuristics (`registry/legacy/README.md`). During the transition to Schema 4.0.0 (Releases 4.0.0–6.0.0), legacy artifacts were systematically retired into explicit, verifiable primitives without erasing audit history:

- **Unified decision ledger:** Separate legacy CSV override tables (`manual_review_overrides.csv`, `carve_exclusions_confirmed.csv`, `date_review_overrides.csv`, `isolate_linkage_manual_verified.csv`, etc.) were consolidated into `registry/decisions.tsv` (`C01`), preserving historical rows under `retired` (`210` rows) and `superseded` (`44` rows) statuses rather than deleting them.
- **Retirement of legacy alignment tier heuristics:** In Release 6.0.0, the legacy 2.4.1 `sequence_evidence.tsv.gz` backbone/addon heuristic was formally retired; alignment membership is governed solely by canonical `virus_group` and `virus_type`, and all coding rows enter the unified backbone tier (`T07`, `T10`).
- **Removal of implicit defaults:** Legacy implicit defaults (such as `default_stool` for poliovirus specimens and silent fallback from malformed `/collection_date` to isolate-identifier year heuristics) were replaced by explicit `declined` outcomes logged in `final/audit/projection_provenance.tsv.gz` (`T05`, `T11`).

### Cross-Release Transition Accounting

Every release promotion (`RELEASES.md`, `CHANGELOG.md`, `docs/reproducibility.md`) accounts for record-level and byte-level transitions relative to its predecessor:

- **Carried-forward vs. rebuilt artifacts:** `final/audit/release_file_manifest.tsv` tags every file under `final/` with its exact `origin` (`built` vs. `carried@<commit>`). Release 6.0.0 carries forward the verified `5.5.0` alignment bytes across all 24 alignment files while rebuilding canonical metadata, dictionaries, and audit tables cleanly from pinned inputs (`T12`).
- **Reproducibility across versions:** Downstream manuscripts pin `release_version` (`6.0.0`), `schema_version` (`4.0.0`), `dataset_commit` (`47e1e92851401491c04513c580784c125c673e06`), and `inventory_sha256` (`496e0b9f39efa6d5d9e09f05a956aba266639da5a082a77ccef8ce81a0718099`) so exact historical states remain retrievable via git tags (`v6.0.0` at `599b49cf558c934cb3b161b2300558b4fab01d78`).
