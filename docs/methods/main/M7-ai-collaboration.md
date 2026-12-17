# M7. Human-AI Collaborative Curation, Engineering, and Governance Workflow

> *Snapshot:* `enterovirus-genbank-curated` v6.0.0 (Schema 4.0.0, commit `47e1e92`, GenBank query `2026-05-07`).

Mike Famulare recalls starting the manual poliovirus curation in 2015 because GenBank records often lacked needed metadata and reading primary literature for thousands of records did not scale manually. In 2026, a human-AI collaboration scaled the curation across 25,727 retrieved GenBank records. The maintainer defined which records belonged in the collection, wrote the construct criteria, determined which evidence took precedence when sources disagreed, and resolved curation disputes. AI agents screened primary literature, measured discrepancies across the collection, proposed structured entries for `registry/decisions.tsv` and `registry/vdpv_lineage_groups.tsv`, and drafted deterministic code and tests. No language model ran during data builds; every release is checked by automated contract tests and manifest digests.

**Telescopes to (Scale 2 roots):** [`C07`](../supplement/C07-historical-lineage-human-ai-workflow.md), [`C08`](../supplement/C08-legacy-retirement-release-transitions.md)
