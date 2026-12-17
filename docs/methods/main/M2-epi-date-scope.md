# M2. Temporal, Geographic, Epidemiologic, and Sequence-Scope Harmonization

> *Snapshot:* `enterovirus-genbank-curated` v6.0.0 (Schema 4.0.0, commit `47e1e92`, GenBank query `2026-05-07`).

Temporal, geographic, epidemiologic, and genomic-coverage fields were harmonized across all 24,305 canonical records using deterministic parsers and curated ledger overrides while refusing rather than imputing ambiguous values. Collection dates retain explicit granularity (`collection_date_precision`: 6,841 `day`, 1,457 `month`, 12,992 `year`, 121 `range`, 2,894 `NA`/missing), declining malformed GenBank `/collection_date` strings without falling through to isolate-identifier year heuristics. Geography is normalized to ISO-3166-1 alpha-3 codes (`country_iso3`), epidemiologic fields (`sample_origin`, `surveillance_stream`, `specimen_type`) follow evidence-first extraction across both poliovirus and NPEV partitions (4,969 origin, 18,356 stream, and 12,617 specimen records declined), and `sequence_scope` classifies poliovirus genomic coverage against Sabin VP1/capsid coordinates (`complete_genome`, `capsid`, `vp1_complete`, `vp1_partial`, `other_fragment`, or `not_applicable` outside poliovirus).

**Telescopes to (Scale 2 roots):** `T05` (`../supplement/T05-dates-geo-epi-scope.md`), `C05` (`../supplement/C05-temporal-epi-curation-policy.md`)
