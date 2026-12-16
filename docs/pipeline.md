# Pipeline architecture

The pipeline under `src/enterovirus_genbank_curated/` builds the published dataset from declared public inputs alone:

```text
raw/sequence.gb.zip + raw/raw_manifest.json + registry/
    -> normalized GenBank source tables  (genbank, export.source)
    -> deterministic metadata & evidence (derive)
    -> curation application & review     (curate, export.review)
    -> canonical, audit, dictionaries, curation queue, manifests (export, validation)
    -> reference multiple-sequence alignments (align)
```

## Non-negotiable boundaries

1. **No self-reading builds.** Guarded source and metadata builds (`--guard-inputs`) never read pre-existing files from `final/`, `releases/2.4.1/canonical/`, or `registry/legacy/`. They may write to their target output directory and read back only files they wrote in the same run.
2. **No undeclared external inputs (under `--guard-inputs`).** Guarded builds block reads of home directories, sibling/private repositories, arbitrary host paths, and network sockets, permitting reads only inside the clone (excluding refused trees) plus Python interpreter/site-packages, `sys.path`, scratch/`$TMPDIR`, and OS runtime libraries.
3. **Rules vs. curation separation.** Generalizable deterministic logic lives in `registry/rules.json` and `src/enterovirus_genbank_curated/derive/`. Record-specific human assertions live only in `registry/decisions.tsv`.
4. **Fail-closed validation.** Missing, duplicate, conflicting, or schema-invalid inputs raise `ContractError` rather than silently defaulting.
5. **Complete field-level provenance.** All 28 canonical columns are strictly partitioned into 12 transported columns and 16 projected columns; every projected cell emits a validated `RuleOutcome` row in `final/audit/projection_provenance.tsv.gz` with typed `source_field`, non-blank `evidence_basis`, and `manual_override == source_field.startswith("ledger:")`.
6. **External-anchor verification.** Release integrity is verified by `evgc verify-release` against an explicit external Git revision (`--approved-rev`) and/or manifest SHA-256 (`--approved-digest`), never against a self-referential manifest alone.

## Package layout

| Subpackage / module | Responsibility |
|---|---|
| `contracts.py` | Load and validate JSON Schemas, `raw/raw_manifest.json`, and repository contracts |
| `genbank/` | Stream-parse `raw/sequence.gb.zip` into 12 normalized relational source tables |
| `registry/` | Load, validate, and conflict-check `decisions.tsv`, `rules.json`, and VDPV lineage catalogs |
| `derive/` | Bound rule implementations: `metadata` (12 transported columns + inclusion), `dates`, `date_identifiers`, `geo`, `epi`, `partition`, `typing`, `classification`, `engineered`, `scope`, `lineage`, `isolate_linkage`, `evidence`, `regions`, and `outcome` |
| `curate/` | Apply ledger decisions (`apply.py`) and group declined cells into actionable review buckets (`queue.py`) |
| `export/` | Deterministic writers (`mtime=0` gzip, atomic rename) for `canonical/`, `source/`, `audit/`, `dictionaries/`, `review`, and `release` manifests |
| `validation/` | Cross-column and provenance-contract invariants (`invariants.py`) |
| `inventory.py` | Release file inventory assembly and external-anchor `verify_release` |
| `sandbox.py` | `sys.addaudithook` undeclared-input guard enforced during guarded builds |
| `oracle/` | Independent comparison helpers (`parity.py`, `release.py`); strictly isolated from build modules by `tests/test_module_boundaries.py` |
| `align/` | Reference MSA builder, population derivation, native toolchain/seed verification, and placement/shape checks |

## Alignment layer

The `align/` package constructs and verifies six reference multiple-sequence alignments (`EV_unified`, `NPEV_unified`, `POLIO_unified`, `PV1_unified`, `PV2_unified`, `PV3_unified`) directly from `final/canonical/` and `final/source/`.

- **Pure-Python verification:** `alignment-population`, `alignment-verify-seeds`, `alignment-verify`, and `alignment-shape` require no external aligner binaries and run in CI.
- **Native alignment build:** `alignment-build` invokes `mafft` and Infernal (`cmalign`) pinned in `registry/toolchain.json` using committed NCR covariance models and clade exemplars in `registry/alignment_seeds/`. Artifacts are built strictly one at a time (`--threads 8` by default) to bound peak memory.
- **Segmentation and placement:** `align/segment.py` and `align/codon.py` select reading frames by homology, route non-coding 5'UTR amplicons to the 5'NCR block, split boundary-spanning amplicons at the 5'UTR/capsid junction, mask padded ambiguity runs (`unsequenced_nt`), and gap non-homologous flung clusters (`unplaced_nt`). Each `.provenance.json` records its parameters, row-set digest, and tool versions.

## Public CLI (`evgc`)

```bash
# Validation, verification & review register
evgc validate-contracts [--skip-baseline-verification]
evgc validate-ledger registry/decisions.tsv
evgc verify-release [--approved-rev REV] [--approved-digest SHA256] [--release-dir DIR]
evgc refresh-review-register --outcomes PATH [--vouch ACC ...] [--vouch-file FILE] [--vouch-changed] [--allow-removals] [--release VER] [--dry-run]

# Source & metadata builds
evgc build-source   --output DIR [--guard-inputs] [--skip-relational]
evgc parity-source  [--guard-inputs]
evgc build-metadata --output DIR [--guard-inputs] [--allow-review-downgrade]
evgc check-declines [--guard-inputs]

# Alignment layer
evgc alignment-population
evgc alignment-toolchain
evgc alignment-verify-seeds
evgc alignment-build  --output-dir DIR [--artifact NAME ...] [--threads N]
evgc alignment-verify --output-dir DIR [--artifact NAME ...]
evgc alignment-shape  --output-dir DIR [--artifact NAME ...]
```
