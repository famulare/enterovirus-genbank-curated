# Reproducibility and verification

This guide documents how to rebuild, verify, install, and test release **6.0.0** (schema **4.0.0**), along with the exact reproducibility boundaries for carried and non-byte-deterministic artifacts.

## What is rebuilt vs. carried

Release 6.0.0 ships **70 files** in `final/`, tracked in [`final/audit/release_file_manifest.tsv`](../final/audit/release_file_manifest.tsv):

| Layer | Files | Producer & reproducibility |
|---|---:|---|
| Metadata, canonical, audit, dictionaries, curation queue | 20 | Deterministic Python build (`evgc build-metadata`). Byte-for-byte reproducible across independent runs. |
| Normalized GenBank source tables (12 TSV.gz + 12 Parquet) | 24 | Deterministic Python build (`evgc build-source`). Byte-for-byte reproducible across independent runs; checked by `evgc parity-source`. |
| Release inventory (`audit/release_file_manifest.tsv`) | 1 | Assembled last over the 69 other files (`inventory.write_inventory`). |
| Carried alignments (`alignments/*.{sto.gz,_aln.fasta.gz,coverage.tsv.gz,provenance.json}`) | 24 | Carried forward from the verified alignment build (`scripts/stage_release.py --carry-from <rev>`). Verified structurally by `evgc alignment-verify` (239 checks) and byte-pinned in the manifest. |
| Carried `source/genbank_source.duckdb` | 1 | Convenience DuckDB file built from the 12 source tables; DuckDB file bytes are not deterministic across rebuilds, so the release carries the pinned file. |

### Carried alignments and retired `backbone`/`addon` split

Release 6.0.0 carries forward the verified 5.5.0 alignment files unchanged and pins their exact SHA-256 digests in `final/audit/release_file_manifest.tsv` for two reasons:

1. **Run-to-run aligner variation:** Rebuilding all six alignment sets from scratch produces valid alignments passing `evgc alignment-verify`, but two of the six sets (`EV_unified` and `NPEV_unified`) show run-to-run variation in the aligner (cause not isolated), so fresh builds differ slightly from the retained files. Nothing downstream in the metadata build depends on alignment bytes, while the browser explorer (`site/`) is built from the shipped `EV_unified` alignment.
2. **Unified alignment pass for future builds:** Retiring `audit/sequence_evidence.tsv.gz` and the legacy `backbone`/`addon` heuristic simplified `evgc alignment-build` so future from-scratch alignment builds route all coding sequences through the unified backbone pass (`--add`) rather than splitting sequences into `backbone` and `addon` passes. The carried 5.5.0 `coverage.tsv.gz` files preserve the historical `tier` labels (`backbone`/`addon`) from when they were built; any future from-scratch alignment rebuild (for example, on a new GenBank snapshot) should be re-validated end-to-end with `evgc alignment-verify` and `evgc alignment-shape` rather than expected to reproduce the carried 5.5.0 tier split or bytes.

### Inherited GenBank parse loss

Biopython's GenBank parser drops structured-comment text it cannot fit to the structured-comment grammar on five records: `MH484164.1`, `MH484165.1`, and `MH484166.1` lose their entire `##Assembly-Data-START##` block, while `MN918613.1` and `PP461545.1` lose an `##Assembly-Data-END##` continuation line without warning (leaving `PP461545.1`'s comment ending mid-sentence). Across the full archive, the parse emits exactly nine `BiopythonParserWarning`s, pinned by test so any Biopython upgrade that alters parse behavior fails loudly rather than silently shifting source tables.

## Staging, installing, and verifying a release

All staging and installation scripts are version-agnostic and operate in fresh scratch directories under `$TMPDIR`:

```bash
# 1. Run two independent staged builds (carrying alignments and DuckDB)
pixi run -e align python scripts/stage_release.py "$TMPDIR/stage-a" --carry-from <rev>
pixi run -e align python scripts/stage_release.py "$TMPDIR/stage-b" --carry-from <rev>

# 2. Confirm 100% byte-for-byte identity between independent staged builds
diff -rq "$TMPDIR/stage-a/candidate/final" "$TMPDIR/stage-b/candidate/final"

# 3. Install into final/ atomically with pre- and post-swap verification and automatic rollback
pixi run -e align python scripts/install_release.py "$TMPDIR/stage-a/candidate" final --replace-final

# Or install a standalone release bundle (raw/ + final/) into a fresh directory
pixi run -e align python scripts/install_release.py "$TMPDIR/stage-a/candidate" "$TMPDIR/installed"
```

### External-anchor verification (`evgc verify-release`)

`evgc verify-release` requires an explicit external anchor — `--approved-rev <git-rev>`, `--approved-digest <sha256>`, or both — and refuses to self-certify from a candidate directory alone. It verifies:

1. The candidate `audit/release_file_manifest.tsv` matches the approved Git revision and/or SHA-256 digest.
2. Every file in `final/` is a regular file (refusing symlinks, special files, and unexpected dotfiles while ignoring `.DS_Store`), with exact file-set equality to the manifest and no duplicate or invalid manifest rows.
3. Every file's SHA-256 matches its manifest row.
4. `audit/build_manifest.json` agrees with the repository's current `raw/raw_manifest.json`, `registry/` inputs (`decisions.tsv`, `rules.json`, `review_register.tsv.gz`, VDPV lineage tables), `code_sha256`, and `schema_sha256`.

```bash
pixi run -e align evgc verify-release --approved-rev <build-sha>
pixi run -e align evgc verify-release --approved-digest <manifest-sha256>
```

## Full qualification checklist

Run the complete suite in the locked `pixi` `align` environment:

```bash
pixi run -e align ruff check .
pixi run -e align evgc validate-contracts
pixi run -e align evgc verify-release --approved-rev <build-sha>
pixi run -e align evgc alignment-verify --output-dir final/alignments
pixi run -e align evgc alignment-verify-seeds
pixi run -e align evgc alignment-toolchain
pixi run -e align python scripts/audit_note_claims.py --check
pixi run -e align pytest -m "not slow"
pixi run -e align pytest -m slow
```

For the browser explorer (`site/`):

```bash
uv run --no-project python site/test/metadata_test.py
uv run --no-project site/pipeline/cli.py selftest
(cd site && npm run check && npm test && npm run build)
```

## Undeclared-input guard (`sandbox.py`)

Passing `--guard-inputs` installs a Python `sys.addaudithook` sandbox (`src/enterovirus_genbank_curated/sandbox.py`) that blocks:

- Reads of undeclared host paths (home directories, sibling/private repositories, `/etc` except `/etc/localtime`, etc.), pre-existing files in `final/`, `releases/2.4.1/canonical/`, or `registry/legacy/`, and symlink aliasing to blocked paths. Permitted read roots are limited to allowed paths inside the clone plus Python interpreter/site-packages, `sys.path`, scratch/`$TMPDIR` (and `/tmp`, `/var/folders`), and OS runtime libraries.
- Writes into `raw/` or outside the clone / scratch directory (including `os.remove`, `os.rename`, `os.replace`, `os.mkdir`, `os.truncate`, `os.symlink`, `shutil.rmtree`).
- Network access (`socket.getaddrinfo`, `socket.connect`) and subprocess escapes (`subprocess.Popen`, `os.system`, `os.spawn*`, `os.fork`).

**Known limits (pinned by `tests/test_sandbox.py`):** Python does not emit audit events for `stat`/`exists`/`listdir` probes, and a hardlink created outside the guard shares an inode without resolving into a blocked directory path. Both limits are documented and tested explicitly rather than claimed closed.
