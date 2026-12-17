# Historical Origin and Attribution Record (`M7` / `C07`)

This file separates maintainer recollection of pre-2026 project origins from contemporaneous repository evidence so that rendered methods modules (`M7`, `C07`, and full-stack presets) never conflate memory with commit-verified history.

## 1. Pre-2026 Human-Led Origin (Maintainer Recollection)

*Attribution: Mike Famulare, recorded 2026-12-13. Not independently verifiable from commits in this repository.*

- **2015 manual curation:** Downloaded all publicly available GenBank poliovirus sequences and manually curated serotype, epidemiologic classification (`wild`, `cVDPV`, `iVDPV`, etc.), ascertainment route, and estimated collection year, concentrating on type 1 and the `cVDPV` versus `iVDPV` distinction.
- **Scientific motivation:** Population-genetic expectation—supported by small-$n$ studies of immunodeficient poliovirus shedders showing distinct genome-wide mutation spectra—that convergent evolution and directional selection (`dN/dS`) could distinguish prolonged intrahost `iVDPV` evolution from circulating `cVDPV` transmission.
- **2017 presentation:** Presented preliminary work on directional `dN/dS` classification of `iVDPV` versus `cVDPV` to the Global Polio Eradication Initiative (GPEI) Cessation Risk Task Team (CRTT) while at the Institute for Disease Modeling (IDM).
- **Hiatus:** Paused further development because public GenBank metadata alone was too incomplete to push beyond proof of concept without prohibitive manual literature curation.
- **2026 revival:** Renewed programmatic interest and agentic AI capable of automating bulk literature triage, corpus-scale measurement, and pipeline engineering enabled extending the 2015 curation template across 11 additional years of GenBank deposits and generalizing the data model for broader enterovirus applications.

## 2. Contemporaneous Repository Evidence (2026)

*Attribution: Verified directly in `docs/history.md`, git history, `registry/decisions.tsv`, and `registry/legacy/README.md`.*

- **Legacy trace in ledger:** Six active rows in `registry/decisions.tsv` cite legacy AFP-CNS paper reading (~12 years prior) and 30 active rows descend from `registry/legacy/legacy_accession_classification_overrides.csv`.
- **April–July 2026 (prior private repository):** May 7, 2026 NCBI GenBank Nucleotide download (`25,727` records); rule-plus-allowlist architecture; VP1-to-whole-genome expansion; poliovirus (`vouched`) vs. non-polio (`provisional`) partitioning; July 24 paper-based review moving 1,518 records from `VDPV` to `cVDPV`/`iVDPV`; carve-out to this public repository on 2026-07-29 (`2.1.5` → `2.4.1`).
- **July–December 2026 (this public repository):** Clean-room pipeline rebuild (`3.0.0` → `6.0.0`), retiring inherited private dependencies (`5.0.0`), indel repairs R1–R6, VDPV 12-tree lineage reconciliation (`5.5.0`), and Schema `4.0.0` EV-C scope clarity, typed provenance, review register, and external-anchor verification (`6.0.0`).
- **Human–LLM collaboration & models:** Anthropic Claude (predominantly Opus, with Sonnet and Haiku) executed most coding, corpus-scale measurement, and literature triage sessions; a model from another provider contributed early commits and release-candidate reviews. The human maintainer owned definitions, domain priors, evidence precedence, membership/scope boundaries, visual outlier falsification on `site/`, and scientific sign-off.
- **Zero build-time LLM execution:** No language model executes during `evgc build-source`, `evgc build-metadata`, or `evgc alignment-build`.
