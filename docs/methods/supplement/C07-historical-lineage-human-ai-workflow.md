## C07. Historical Lineage (2015-2026) and Human-AI Collaborative Engineering Protocol

> **Node:** `C07` (`curation`) | **Supports:** `M7` | **Requires:** `C01`, `C02` | **References:** `T12`

### Historical Lineage (2015–2026)

This section explicitly separates **maintainer recollection** (`docs/methods/sources/origin.md`) from **contemporaneous 2026 repository evidence** (`docs/history.md`, git history, `registry/decisions.tsv`):

- **Pre-repository origin (2015–2017; maintainer recollection):** The project began in 2015 when Mike Famulare downloaded all poliovirus sequences then in GenBank and manually categorized them by serotype, strain classification (wild, `cVDPV`, `iVDPV`, Sabin-like), ascertainment route, and estimated year—focusing on type 1 and the population-genetic distinction between `cVDPV` and `iVDPV` mutation spectra. In 2017, at the Institute for Disease Modeling (IDM), Famulare presented preliminary directional `dN/dS` classification analyses for immunodeficient shedders to the Global Polio Eradication Initiative (GPEI) Cessation Risk Task Team (CRTT). The effort was subsequently paused because manual curation of incomplete GenBank records did not scale to the labor required.
- **2026 revival and scaling (contemporaneous repository evidence):** Renewed polio-program interest and the availability of agentic coding and literature-research LLMs enabled porting the 2015 curation principles into a deterministic, provenance-locked software pipeline covering all `25,727` GenBank records (`24,305` canonical enterovirus records in Release 6.0.0, documented in `docs/history.md` and git history).

### Human-AI Collaborative Engineering and Curation Protocol

All 2026 AI assistance operated under a strict **deterministic-artifact / human-sign-off** boundary:

1. **Division of labor:** LLM coding and research agents drafted modular Python derivation, alignment, and browser-pipeline code (`src/`, `site/`), triaged primary literature for ambiguous GenBank records, proposed structured `registry/decisions.tsv` and `registry/vdpv_lineage_groups.tsv` entries, and authored contract/regression tests.
2. **Zero build-time AI:** No LLM executes during `evgc build`, `evgc alignment-build`, or `scripts/build_methods_docs.py --build`, and no LLM writes directly into `final/`. Every shipped value derives deterministically from versioned Python rules (`code_sha256` `d4467fb7830ae5eba0bff61b315e0beac5dde9c0b667c2504c7e2986fa2c257d`) or explicit ledger entries carrying primary-source references (`157` formal works in `docs/methods/references.bib`).
3. **Verification and sign-off:** Every agent-proposed code change or curation batch passes automated contract tests (`evgc validate-contracts`, `pytest`), independent cross-model or script audits (e.g., `scripts/audit_note_claims.py`), and external-anchor release verification (`T12`) before human maintainer sign-off (`C02`).
