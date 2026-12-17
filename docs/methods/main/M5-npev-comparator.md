# M5. Non-Polio Enterovirus Comparator Partition and Provisional Typing

> *Snapshot:* `enterovirus-genbank-curated` v6.0.0 (Schema 4.0.0, commit `47e1e92`, GenBank query `2026-05-07`).

The non-polio enterovirus (NPEV) comparator partition comprises 14,216 `provisional` canonical records (6,782 explicitly labeled *Enterovirus C* in GenBank and 7,434 outside *Enterovirus C* or genus-only; coverage outside *Enterovirus C* is incomplete by construction because the GenBank query targeted *Enterovirus C* plus potentially misclassified polioviruses). NPEV records receive deterministic rule-based virus typing (1,421 declined/untyped), construct screening, temporal/geographic normalization, `sequence_scope` assignment, and evidence-first epidemiologic extraction (11,975 `sample_origin`, 3,316 `surveillance_stream`, and 8,279 `specimen_type` populated) without per-record manual curation, and are therefore tracked as `provisional` in `registry/review_register.tsv.gz`.

**Telescopes to (Scale 2 roots):** `C03` (`../supplement/C03-scope-evc-ascertainment-membership.md`), `T04` (`../supplement/T04-typing-classification-linkage-construct.md`), `T05` (`../supplement/T05-dates-geo-epi-scope.md`), `C05` (`../supplement/C05-temporal-epi-curation-policy.md`)
