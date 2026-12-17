# M7. Human-AI Collaborative Curation, Engineering, and Governance Workflow

> *Snapshot:* `enterovirus-genbank-curated` v6.0.0 (Schema 4.0.0, commit `47e1e92`, GenBank query `2026-05-07`).

`enterovirus-genbank-curated` originated in a 2015 maintainer-led manual curation of GenBank poliovirus sequences (motivated by population-genetic comparisons of `iVDPV` vs. `cVDPV` `dN/dS` presented to the GPEI Cessation Risk Task Team in 2017) and was scaled in 2026 across all 25,727 enterovirus records through an audited human-AI engineering and literature-triage workflow. Large language model (LLM) agents drafted deterministic Python derivation and alignment modules, screened primary literature for ambiguous deposits, proposed structured entries for `registry/decisions.tsv` (7,650 active entries; 157 formal references) and `registry/vdpv_lineage_groups.tsv` (357 active groups), and authored verification tests. No LLM runs at build time or writes directly to canonical outputs: every release is rebuilt deterministically from pinned inputs inside a read-only sandbox, checked against automated cross-column invariants and external-anchor cryptographic digests, and promoted under human maintainer sign-off.

**Telescopes to (Scale 2 roots):** `C07` (`../supplement/C07-historical-lineage-human-ai-workflow.md`), `C08` (`../supplement/C08-legacy-retirement-release-transitions.md`)
