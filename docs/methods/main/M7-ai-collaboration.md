# M7. Human-AI Collaborative Curation, Engineering, and Governance Workflow

> *Snapshot:* `enterovirus-genbank-curated` v6.0.0 (Schema 4.0.0, commit `47e1e92`, GenBank query `2026-05-07`).

Mike Famulare recalls starting the curation in 2015 to ask whether mutation patterns could distinguish prolonged infection in one host from circulation between hosts. He paused the project when he found that filling gaps in GenBank metadata would require checking thousands of records against the primary literature. In 2026, a human-AI collaboration scaled the curation across 25,727 retrieved GenBank records. The maintainer defined which records belonged in the collection, wrote the construct criteria, determined which evidence took precedence when sources disagreed, and resolved curation disputes. AI agents screened primary literature, measured discrepancies across the collection, proposed structured entries for `registry/decisions.tsv` and `registry/vdpv_lineage_groups.tsv`, and drafted deterministic code and tests. No language model ran during data builds; release 6.0.0 is checked by automated contract tests and manifest digests.

**Telescopes to (Scale 2 roots):** [`C07`](../supplement/C07-historical-lineage-human-ai-workflow.md), [`C08`](../supplement/C08-legacy-retirement-release-transitions.md)
