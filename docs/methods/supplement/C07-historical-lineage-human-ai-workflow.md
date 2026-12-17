## C07. Historical Lineage (2015-2026) and Human-AI Collaborative Engineering Protocol

> **Node:** `C07` (`curation`) | **Supports:** `M7` | **Requires:** `C01`, `C02` | **References:** `T12`

### Historical Lineage (2015–2026)

This account separates **maintainer recollection** (`docs/methods/sources/origin.md`) from **contemporaneous 2026 repository evidence** (`docs/history.md`, git history, `registry/decisions.tsv`):

- **Pre-repository origin (2015–2017; maintainer recollection):** Mike Famulare recalls starting the manual curation in 2015 by downloading all poliovirus sequences then in GenBank and categorizing them by serotype, strain classification (wild, `cVDPV`, `iVDPV`, Sabin-like), ascertainment route, and estimated year to test whether population-genetic mutation spectra distinguished `cVDPV` from `iVDPV`. In 2017, at the Institute for Disease Modeling (IDM), Famulare presented preliminary directional `dN/dS` classification work for immunodeficient shedders to the Global Polio Eradication Initiative (GPEI) Cessation Risk Task Team (CRTT). GenBank records often lacked the information he needed, and he could not read the primary literature for thousands of records manually, so the project paused.
- **2026 revival and scaling (contemporaneous repository evidence):** Renewed polio-program interest and agentic coding/research LLMs enabled scaling the 2015 curation template into a deterministic, provenance-locked pipeline covering all `25,727` retrieved GenBank records (`24,305` canonical enterovirus records in Release 6.0.0, documented in `docs/history.md`).

### Division of Scientific Labor (Human vs. AI Agents)

Recorded project history (`docs/history.md`) documents a clear separation between scientific judgment and automated execution:

1. **Human scientific authorship:** The maintainer defined corpus membership and evidence precedence (e.g., overturning an agent-calibrated capsid protein-distance membership rule on 2026-06-24 so organism calls govern membership while sequence adjudicates ambiguous names), wrote and revised the `engineered_or_construct` definition after agents exposed the broken `\bPAT\b` division shortcut, adjudicated panel-level misclassifications where divergence thresholds lacked power on short windows, and decided what belonged in data curation versus downstream science.
2. **AI agent execution:** LLM coding and research agents screened primary literature, measured corpus-wide discrepancies, proposed structured entries for `registry/decisions.tsv` and `registry/vdpv_lineage_groups.tsv`, drafted deterministic Python modules (`src/`, `site/`), and authored contract and regression tests.
3. **Zero build-time AI:** No language model executes during `evgc build-source`, `evgc build-metadata`, `evgc alignment-build`, or `scripts/build_methods_docs.py --build`, and no LLM writes directly into `final/`. Release verification checks build outputs against manifest digests and contract invariants (`T12`), while scientific truth of individual ledger entries remains subject to ongoing curation audit (e.g., GitHub #18).
