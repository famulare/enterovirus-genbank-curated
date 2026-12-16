# Dataset releases

## Current release (6.0.0)

**6.0.0** uses schema **4.0.0** over the May 7, 2026 GenBank snapshot (24,305 canonical records, 28 columns, 70 files in [`final/`](final/)).

- **Pinned build commit (`plan/v6-architecture`):** `a06f1a8f40250ba02112f819ae4cb7acc0a23e74` (`a06f1a8`; if merged into `main` via squash-merge, follow with a metadata-only commit on `main` re-pinning `RELEASES.md` and `CITATION.cff` to the squash commit SHA)
- **Inventory SHA-256 (`final/audit/release_file_manifest.tsv`, commit-independent):** `496e0b9f39efa6d5d9e09f05a956aba266639da5a082a77ccef8ce81a0718099`
- **Verify locally:** `pixi run -e align evgc verify-release --approved-rev a06f1a8f40250ba02112f819ae4cb7acc0a23e74` (or `--approved-digest 496e0b9f39efa6d5d9e09f05a956aba266639da5a082a77ccef8ce81a0718099`).

Coverage outside EV-C is incomplete; see [`docs/data.md`](docs/data.md) for sampling limits, schema 4.0.0 definitions, and the [`PV1-ISR-2024-1` annotation](docs/data.md#annotation-to-the-historical-record). Five [collection dates](docs/data.md#records-and-dates) are corrected at source-supported precision (`KU198435.1`, `ON604878.1`, `OR537385.1`, `OR537386.1`, `OR537392.1`).

The previous published release is [5.5.0](https://github.com/famulare/enterovirus-genbank-curated/tree/04d159bc934497f8a9f9da205d1f09ecd12f40fe/final) ([original citation](https://github.com/famulare/enterovirus-genbank-curated/blob/04d159bc934497f8a9f9da205d1f09ecd12f40fe/CITATION.cff)). See [`CHANGELOG.md`](CHANGELOG.md) and [`docs/history.md`](docs/history.md) for earlier decisions.

## Snapshots in `final/`

All entries below use the same GenBank download from May 7, 2026. Dates in the
tables are commit dates. For an exact citation, record the version and commit.
The links open the data at that revision. Each row counts records in the full
canonical metadata table, including provisional records.

| Version | Snapshot date | Directory at that commit | Records | Columns |
|---|---|---|---:|---:|
| 6.0.0 | 2026-12-16 | [`a06f1a8/final/`](https://github.com/famulare/enterovirus-genbank-curated/tree/a06f1a8f40250ba02112f819ae4cb7acc0a23e74/final) | 24,305 | 28 |
| 5.5.0 | 2026-12-12 | [`04d159b/final/`](https://github.com/famulare/enterovirus-genbank-curated/tree/04d159bc934497f8a9f9da205d1f09ecd12f40fe/final) | 24,305 | 28 |
| 5.4.0 | 2026-11-21 | [`5a6741b/final/`](https://github.com/famulare/enterovirus-genbank-curated/tree/5a6741becbcb504fbf9a32357b9819b724898e75/final) | 24,305 | 26 |
| 5.3.0 | 2026-11-19 | [`99ca985/final/`](https://github.com/famulare/enterovirus-genbank-curated/tree/99ca985ba7d0241d2817ee8bf28625f066480a1f/final) | 24,305 | 26 |
| 5.2.0 | 2026-11-17 | [`97ecdba/final/`](https://github.com/famulare/enterovirus-genbank-curated/tree/97ecdbaa69e62180929366cd0987635f297f3989/final) | 24,305 | 26 |
| 5.1.0 | 2026-11-17 | [`af816b0/final/`](https://github.com/famulare/enterovirus-genbank-curated/tree/af816b0e1c4a80fa326d94f69633dbf6e546db82/final) | 24,305 | 26 |
| 5.0.0 revised | 2026-08-17 | [`1eef52b/final/`](https://github.com/famulare/enterovirus-genbank-curated/tree/1eef52bee8b20523b13c5152ef3235d4d8a821ab/final) | 24,305 | 26 |
| 5.0.0 initial | 2026-08-16 | [`d8f40c2/final/`](https://github.com/famulare/enterovirus-genbank-curated/tree/d8f40c2e12a8de633a28286c6f067ffb1c2a9e6e/final) | 24,305 | 26 |
| 4.1.0 | 2026-08-01 | [`6915bb3/final/`](https://github.com/famulare/enterovirus-genbank-curated/tree/6915bb3c1262c552075375081effe42bac7c1c3e/final) | 24,308 | 26 |
| 4.0.0 | 2026-08-01 | [`2f30de1/final/`](https://github.com/famulare/enterovirus-genbank-curated/tree/2f30de1fccbccbbf9c6062e0b689779fe9419dc9/final) | 24,308 | 26 |
| 2.4.1 | 2026-07-30 | [`3e3a0c3/final/`](https://github.com/famulare/enterovirus-genbank-curated/tree/3e3a0c3e92fd5e0c2df1bf673e982e2b5892b48a/final) | 24,301 | 26 |
| 2.3.0 | 2026-07-29 | [`edbacc6/final/`](https://github.com/famulare/enterovirus-genbank-curated/tree/edbacc61e42176364af3768e1c593bb294760310/final) | 24,301 | 26 |
| 2.1.5 | 2026-07-29 | [`82f2966/final/`](https://github.com/famulare/enterovirus-genbank-curated/tree/82f2966ac30b8cb254ef3190a1be11eb06acb484/final) | 24,546 | 24 |

The index includes two snapshots for 5.0.0 because the canonical table and
alignments changed under the same version number. Some early citation files
lagged behind the data. The 4.1.0 build manifest identifies 4.1.0 while its
citation file still says 4.0.0.

## Intermediate metadata releases

During the rewrite, the project kept the 3.x results in `release/<version>/`.
At these commits `final/` still contains 2.4.1. The links below select the
corresponding 3.x metadata, audit and curation files.

| Version | Snapshot date | Directory at that commit | Records | Columns |
|---|---|---|---:|---:|
| 3.3.0 | 2026-08-01 | [`d8b4858/release/3.3.0/`](https://github.com/famulare/enterovirus-genbank-curated/tree/d8b4858511b374bab7de73192b5e85f01e8549a8/release/3.3.0) | 24,308 | 26 |
| 3.2.0 | 2026-07-31 | [`ba4644c/release/3.2.0/`](https://github.com/famulare/enterovirus-genbank-curated/tree/ba4644cb58342796dd90efa02fae2f30c16e6438/release/3.2.0) | 24,308 | 26 |
| 3.1.0 | 2026-07-31 | [`11e48af/release/3.1.0/`](https://github.com/famulare/enterovirus-genbank-curated/tree/11e48af2a246c581b346634338886554232a5101/release/3.1.0) | 24,308 | 26 |
| 3.0.0 | 2026-07-31 | [`c6c0d86/release/3.0.0/`](https://github.com/famulare/enterovirus-genbank-curated/tree/c6c0d863444c32fc4dff7777108884ebf036760f/release/3.0.0) | 24,285 | 26 |

## Why the checkout includes `releases/`

[`releases/`](releases/) preserves archived historical snapshots (2.1.5, 2.3.0, and 2.4.1) as read-only provenance. Live 6.0.0 builds do not read `releases/`; `raw/` is authenticated directly from `raw/raw_manifest.json`. `releases/2.4.1/` is retained because historical ledger decisions cite the 2.4.1 canonical table and `evgc alignment-shape` optionally reports structural deltas against the 2.4.1 alignments.

The [build manifest](final/audit/build_manifest.json) records `release_version` (`6.0.0`) and `schema_version` (`4.0.0`). Use [`final/dictionaries/canonical_data_dictionary.tsv`](final/dictionaries/canonical_data_dictionary.tsv) for the authoritative canonical field list.
