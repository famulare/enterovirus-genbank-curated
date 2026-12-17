## T12. Deterministic Build Execution, Input Sandboxing, and External-Anchor Verification

> **Node:** `T12` (`computational`) | **Supports:** `M0` | **Requires:** `T01`, `T11` | **References:** none

### Deterministic Build Commands and Input Sandboxing

The pipeline exposes separate build commands in `src/enterovirus_genbank_curated/cli.py`: `evgc build-source` (normalized source layer), `evgc build-metadata` (canonical metadata, dictionaries, and audit tables), `evgc parity-source` (byte comparison of rebuilt source outputs against `final/`), and `evgc alignment-build` (multiple-sequence alignments).

- **Input guard (`sandbox.py`):** Passing the optional `--guard-inputs` flag (used during release staging) restricts reads to repository inputs (`raw/`, `registry/`), forbids writes into `final/` or `raw/`, and blocks network access; its documented boundary limits are recorded in `docs/reproducibility.md`. No LLM or external API runs during any build command.
- **Scope of byte-reproducibility:** The normalized source (`evgc build-source`) and metadata (`evgc build-metadata`) builds have documented byte-reproducibility checks (sorted rows, UTF-8, `\n` line endings, sorted JSON keys, gzip `mtime = 0`). By contrast, fresh `MAFFT` rebuilds of `EV_unified` and `NPEV_unified` exhibit run-to-run variation (`docs/reproducibility.md`). Release 6.0.0 carries forward the verified `5.5.0` alignment files (24 files) and DuckDB archive rather than rebuilding them.

### Release Manifests, Staging, and Installation

`export/release.py` and `inventory.py` produce cryptographic provenance manifests:

- **`code_sha256` (`d4467fb7830ae5eba0bff61b315e0beac5dde9c0b667c2504c7e2986fa2c257d`):** SHA-256 over all Python files under `src/**/*.py`.
- **`schema_sha256` (`509c0e1e5416d865eecec3620091afe1dd85580a5ed6cb7a7df0ec2f7b847904`):** SHA-256 over the canonical schema and dictionary definitions.
- **`final/audit/release_file_manifest.tsv` (`inventory_sha256` `496e0b9f39efa6d5d9e09f05a956aba266639da5a082a77ccef8ce81a0718099`):** Contains `69` `file_bytes` SHA-256 hashes plus one self entry, tagging each file's `origin` (`build-source`, `build-metadata`, `carried@<commit>`, or `assembly`).
- **`final/audit/build_manifest.json`:** Release version (`6.0.0`), Schema `4.0.0`, release date (`2026-12-16`), row counts, column coverage, and rule/decision tallies.

`scripts/stage_release.py` requires a clean committed `registry/` tree, stages a candidate release outside `final/`, and verifies the candidate against its own manifest digest. `scripts/install_release.py` verifies the candidate against its approved digest (independent of any later `CITATION.cff` commit or git tag) and, under `replace_final=True`, installs via a two-step backup-and-rename swap that removes the backup only after post-install verification succeeds. Default `evgc validate-contracts` compares the installed `final/` release against `HEAD` (including the committed manifest and `registry/review_register.tsv.gz`) and passes once the installed release and updated manifest are committed to `HEAD`.
