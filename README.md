# Curated GenBank sequences for Enterovirus C (EV-C)

Release **6.0.0** (schema **4.0.0**) is a curated Enterovirus C (EV-C) GenBank dataset built from the May 7, 2026 archive, with intensive human curation of poliovirus records, epidemiological metadata, versioned derivation rules, field-level provenance, and reference multiple-sequence alignments.

## Scope and coverage

The [May 7, 2026 GenBank search](raw/genbank_query.md) cast a wide net to capture polioviruses that might be misclassified in GenBank. By count, the archive appears to cover nearly all publicly available EV-C records: 16,838 records explicitly labeled EV-C versus 16,847 in a [retrospective NCBI Nucleotide search through the same date](https://github.com/famulare/enterovirus-genbank-curated/issues/13) (exact accession overlap unverified).

Of the 24,305 canonical records in release 6.0.0, 10,089 are curated as `poliovirus` (10,052 with an explicit EV-C designation in source lineage or organism name, 37 without) and 14,216 as `non_polio_enterovirus` (6,782 explicitly EV-C, 7,434 without an explicit EV-C designation — including other species and genus-only `Enterovirus` records brought in by the broad search). **Coverage outside EV-C is incomplete**, so absence from this collection cannot establish absence from GenBank, and non-polio frequencies cannot estimate genus-wide prevalence.

**Explore the data in your browser:**
[famulare.github.io/enterovirus-genbank-curated](https://famulare.github.io/enterovirus-genbank-curated/)

The interactive explorer links divergence, nucleotide and protein distances, phylogenies, and alignments to the underlying records. See [`site/README.md`](site/README.md) for view scope and local build instructions.

## Documentation

| Guide | What it covers |
|---|---|
| [`docs/data.md`](docs/data.md) | Canonical schema (4.0.0), missingness conventions, non-independence & provenance filtering, worked trace, and field dictionaries |
| [`registry/README.md`](registry/README.md) | Authoritative curation ledger (`decisions.tsv`), rule catalog (`rules.json`), review register, VDPV lineage registries, and curator workflow |
| [`docs/pipeline.md`](docs/pipeline.md) | Package architecture, module boundaries, alignment layer, and `evgc` CLI commands |
| [`docs/reproducibility.md`](docs/reproducibility.md) | Staged builds, installation, external-anchor verification, alignment checks, test suites, and sandbox limits |
| [`RELEASES.md`](RELEASES.md) | Release index, pinned Git revisions, manifest digests, and archival snapshots |
| [`CHANGELOG.md`](CHANGELOG.md) | Version-by-version changes affecting scientific interpretation |
| [`docs/history.md`](docs/history.md) | Narrative history of how the dataset was built between April and December 2026 |

## Repository layout

```text
final/              Published release 6.0.0 (70 files, verified by external-anchor manifest):
  canonical/        sequence_metadata.tsv.gz (24,305 rows x 28 columns) and sequences.fasta.gz.
  source/           12 normalized GenBank tables in TSV.gz and Parquet (24 files) plus DuckDB.
  alignments/       6 reference MSAs (EV, NPEV, POLIO, PV1, PV2, PV3) in Stockholm + FASTA,
                    per-record coverage sidecars, provenance JSONs, and Sabin region coordinates.
  dictionaries/     Authoritative field definitions, controlled vocabularies, and build-measured
                    input dependencies covering every published table.
  audit/            Projection provenance, active rule view (17 rules), decision applications,
                    decision citation index/sources, review outcomes, membership rescue,
                    record disposition, classification divergence, VDPV lineage audit tables,
                    build_manifest.json, and release_file_manifest.tsv.
  curation/         curation_queue.tsv — unresolved fields grouped into actionable review buckets.

raw/                Frozen May 7, 2026 GenBank download (sequence.gb.zip), query, and raw_manifest.json.
registry/           Human-readable curation ledger (decisions.tsv), 17 active rules (rules.json),
                    review_register.tsv.gz, VDPV lineage catalogs, dictionary prose, and JSON Schemas.
src/                Reproducible Python pipeline (enterovirus_genbank_curated) and evgc CLI.
scripts/            Version-agnostic staging (stage_release.py), installation (install_release.py),
                    and note-claim audit (audit_note_claims.py) tools.
site/               Browser explorer source and static build.
releases/           Archived historical snapshots (2.1.5, 2.3.0, 2.4.1) preserved as provenance.
docs/               Data, pipeline, reproducibility, and analytical deep-dive documentation.
```

## Quick start

Install the locked [pixi](https://pixi.sh) environment (`pixi install --locked -e align`), then verify the published release or run the contract and test suites:

```bash
# Verify schemas, raw archive, rule catalog, and published release integrity
pixi run -e align evgc validate-contracts

# Verify final/ against the pinned build revision or manifest digest in RELEASES.md
pixi run -e align evgc verify-release --approved-rev <build-sha>
# (or --approved-digest <manifest-sha256>; --approved-rev HEAD checks only the local working tree)

# Rebuild the metadata layer into a fresh scratch directory under the undeclared-input guard
pixi run -e align evgc build-metadata --output "${TMPDIR:-/tmp}/evgc-metadata" --guard-inputs

# Run fast and slow test suites
pixi run -e align pytest -m "not slow"
pixi run -e align pytest -m slow
```

## Licensing and citation

- **Code** — MIT-0 (MIT No Attribution), see [`LICENSE`](LICENSE): `src/`, `scripts/`, `tests/`, `.github/`, `site/` apart from its README, and top-level build files.
- **Data and documentation** — CC0-1.0 (public domain dedication), see [`LICENSE-DATA`](LICENSE-DATA): `final/`, `registry/`, `releases/`, and documentation.
- **Upstream GenBank records and cited literature** — see [`NOTICE`](NOTICE) for submitter-rights caveats and literature citation details.
- **Citation** — appreciated but not required; see [`CITATION.cff`](CITATION.cff) and [`RELEASES.md`](RELEASES.md).
- **Describing this dataset in manuscripts** — see [`docs/methods/README.md`](docs/methods/README.md) for the CC0-1.0 two-scale methods packet (main-manuscript abstracts, supplemental technical and curation DAG identifying the relevant source files, and formal BibTeX with cohort extraction).
