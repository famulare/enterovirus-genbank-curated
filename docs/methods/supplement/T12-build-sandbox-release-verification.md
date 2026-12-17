## T12. Deterministic Build Execution, Input Sandboxing, and External-Anchor Verification

> **Node:** `T12` (`computational`) | **Supports:** `M0` | **Requires:** `T01`, `T11` | **References:** none

### Deterministic Build Execution and Input Sandboxing

`src/enterovirus_genbank_curated/build.py` executes the full metadata and audit build deterministically from pinned local inputs without network access. `sandbox.py` enforces strict input/output isolation:

- **Read-only input boundary:** The builder reads only authenticated raw GenBank flatfiles (`raw/raw_manifest.json`), versioned registry ledgers (`registry/decisions.tsv`, `registry/rules.json`, `registry/vdpv_lineage_groups.tsv`, `registry/vdpv_lineage_reconciliation.tsv`, `registry/review_register.tsv.gz`, `registry/toolchain.json`), and carried-forward or freshly built alignment artifacts; no build step may mutate `raw/` or `registry/`, and no LLM or external API is invoked at build time.
- **Byte-level determinism:** All TSV/JSON/FASTA outputs use fixed lexicographic row sorting, UTF-8 encoding, Unix `\n` line endings, sorted JSON keys, and deterministic gzip headers (`mtime = 0`), ensuring identical input bytes produce identical SHA-256 digests across platforms.

### Release Promotion, Inventory Digests, and External-Anchor Verification

`export/release.py` and `inventory.py` compute cryptographic provenance manifests for every promoted release:

- **`code_sha256` (`d4467fb7830ae5eba0bff61b315e0beac5dde9c0b667c2504c7e2986fa2c257d`):** SHA-256 over all Python source files under `src/**/*.py` (excluding tests and auxiliary scripts).
- **`schema_sha256` (`509c0e1e5416d865eecec3620091afe1dd85580a5ed6cb7a7df0ec2f7b847904`):** SHA-256 over the canonical schema and dictionary definitions.
- **`final/audit/release_file_manifest.tsv` (`inventory_sha256` `496e0b9f39efa6d5d9e09f05a956aba266639da5a082a77ccef8ce81a0718099`):** Per-file SHA-256 (`file_bytes`) and origin stamp (`built` vs. `carried@<commit>`) for every file under `final/`.
- **`final/audit/build_manifest.json`:** Release metadata (`6.0.0`, Schema `4.0.0`, `2026-12-16`), row counts, column coverage, and rule/decision tallies.

Release promotion runs through a two-stage gate (`scripts/stage_release.py` -> `scripts/install_release.py`): builds are staged outside `final/`, verified by `evgc validate-contracts` and `tests/test_release_integrity.py` against external-anchor expectations (including pinned `CITATION.cff` commit `47e1e92851401491c04513c580784c125c673e06` and git tag `v6.0.0` at `599b49cf558c934cb3b161b2300558b4fab01d78`), and installed atomically into `final/` only when all checks pass.
