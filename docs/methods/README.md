# Enterovirus GenBank Curated — Methods Documentation Packet

Standardized, provenance-locked methods text and formal bibliography for manuscripts citing `enterovirus-genbank-curated` v6.0.0 (Schema 4.0.0, data commit `47e1e92`, release date `2026-12-16`, NCBI GenBank query date `2026-05-07`).

## Two-Scale Telescoping Architecture

The packet operates at two scales governed by [`sources/graph.json`](sources/graph.json):

1. **Scale 1 — Main-manuscript abstracts (`main/M0`–`M7`, including `M4a`/`M4b`, plus presets):** Standalone single-paragraph summaries for the main text. Each paragraph states scope, key distinctions, and ascertainment limits without attempting to serve as a full technical specification. Every Scale 1 block links to one or more Scale 2 root nodes.
2. **Scale 2 — Supplemental technical and curation DAG (`supplement/T01`–`T13`, `supplement/C01`–`C08`, plus programmatic `Tables S1–S4` in [`supplement/tables.md`](supplement/tables.md)):** The supplement describes the decisions and measurements behind the release and identifies the relevant source files for exact parsing rules, exceptions, and tie breakers (with controlled vocabularies and rule metadata in `final/dictionaries/` and `registry/rules.json`). Hard prerequisites (`requires`) form an acyclic graph; optional cross-references (`references`) and companion curation protocols (`companion_curation`) expand on demand.

## Scale 1 Index

| Block | Scope | Scale 2 Roots | Tables |
|---|---|---|---|
| [`M0`](main/M0-core-anchor.md) | Corpus acquisition, EV-C scope, provenance, and release verification (anchor) | `T01`, `T03`, `T11`, `T12`, `C01`, `C02`, `C03` | `S1`, `S2` |
| [`M1`](main/M1-polio-classification.md) | Poliovirus serotype typing, classification, and construct adjudication | `T04`, `C04` | `S2` |
| [`M2`](main/M2-epi-date-scope.md) | Temporal, geographic, epidemiologic, and sequence-scope harmonization | `T05`, `C05` | `S1`, `S2` |
| [`M3`](main/M3-vdpv-lineages.md) | VDPV emergence and longitudinal patient lineage grouping and replicate flags | `T06`, `C06` | `S3` |
| [`M4a`](main/M4a-sabin-alignments.md) | Sabin-anchored per-serotype reference alignments and region map (`PV1`–`PV3`) | `T09` | `S4` |
| [`M4b`](main/M4b-unified-alignments.md) | Unified codon-aware reference alignments (`POLIO`, `NPEV`, `EV`) | `T10` | `S4` |
| [`M5`](main/M5-npev-comparator.md) | Non-polio enterovirus comparator partition and provisional typing | `C03`, `T04`, `T05`, `C05` | `S1` |
| [`M6`](main/M6-explorer.md) | Interactive read-only browser explorer | `T13` | `S4` |
| [`M7`](main/M7-ai-collaboration.md) | Human-AI collaborative curation, engineering, and governance workflow | `C07`, `C08` | `S2` |

Ready-to-paste presets:
- Main text: [`presets/total-poliovirus.md`](presets/total-poliovirus.md), [`presets/total-enterovirus.md`](presets/total-enterovirus.md)
- Supplements: [`presets/total-poliovirus-supplement.md`](presets/total-poliovirus-supplement.md), [`presets/total-enterovirus-supplement.md`](presets/total-enterovirus-supplement.md), [`presets/total-full-stack-supplement.md`](presets/total-full-stack-supplement.md)
- Auxiliaries: [`main/handoff-template.md`](main/handoff-template.md), [`main/data-availability-and-ai-disclosure.md`](main/data-availability-and-ai-disclosure.md)

## Journal Pairing Guide

| Study type | Main-text blocks | Supplement assembly command |
|---|---|---|
| Poliovirus epidemiology / VDPV surveillance | `M0 M1 M2 M3` (+ `M7`) | `python scripts/build_methods_docs.py --assemble --tier supplement --with-tables M0 M1 M2 M3` |
| Poliovirus genomics / Sabin-anchored selection | `M0 M1 M4a` (+ `M3`; swap `M4b` if using `POLIO_unified`) | `python scripts/build_methods_docs.py --assemble --tier supplement --with-tables M0 M1 M4a` |
| Enterovirus / NPEV comparative genomics | `M0 M4b M5` (+ `M2`) | `python scripts/build_methods_docs.py --assemble --tier supplement --with-tables M0 M4b M5` |
| Interactive visual exploration | `M0 M6` | `python scripts/build_methods_docs.py --assemble --tier supplement --with-tables M0 M6` |
| AI-assisted dataset curation methods | `M7` | `python scripts/build_methods_docs.py --assemble --tier supplement --with-tables M7` |

## CLI Assembly and Cohort Bibliography

Assemble custom main-text or supplemental packets offline:

```bash
# Main text (auto-prepends M0, deduplicates snapshot pin, appends handoff template)
python scripts/build_methods_docs.py --assemble --tier main M1 M3 M4a

# Supplement (standard = hard requires closure; full = adds soft references; --with-curation adds C04-C06)
python scripts/build_methods_docs.py --assemble --tier supplement --with-tables --closure standard M1 M3 M4a
python scripts/build_methods_docs.py --assemble --tier supplement --with-tables --closure full --with-curation M1 M3 M4a

# Extract cohort-specific BibTeX from a 1-column accession/version file
python scripts/build_methods_docs.py --subset-bib cohort_accessions.txt -o cohort_refs.bib
```

Local `-o` supplement exports resolve omitted-node links relative to the local checkout; when circulating a supplement standalone (such as a journal attachment), pass `--closure full` or replace local links with published revision URLs.

The bibliography ([`references.bib`](references.bib)) links 152 works (150 journal articles, 1 Dr. med. dissertation, 1 WHO IHR report) to 4,647 of 7,650 active curation decisions and 253 of 357 active VDPV lineage groups in [`reference_map.tsv`](reference_map.tsv). Eighty-six erroneous citation links were excluded from the export (GitHub #18); a release-wide audit of the remaining links is pending. A cohort bibliography covers linked supporting works and may omit publications deposited with the original GenBank records.

## Reuse Licensing and Similarity Disclosure

All prose in `docs/methods/` is dedicated to the public domain under **CC0 1.0 Universal** (`CC0-1.0`) for verbatim reuse without permission or copyright restriction; see [`NOTICE`](../../NOTICE) for submitter-rights caveats on upstream GenBank records and cited literature. Consistent with COPE and ICMJE guidance on overlapping text, the project recommends—subject to journal policy—that authors reusing consortium methods text verbatim cite the source repository, release version, and commit (`enterovirus-genbank-curated` v6.0.0, data commit `47e1e92`) in the methods text and cover letter so editors can interpret similarity reports (e.g., iThenticate) as attributed consortium methods reuse.
