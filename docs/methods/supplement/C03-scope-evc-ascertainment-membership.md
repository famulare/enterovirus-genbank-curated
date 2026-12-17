## C03. Corpus Scope Definition, EV-C Ascertainment Audit, and Membership Curation

> **Node:** `C03` (`curation`) | **Supports:** `M0`, `M5` | **Requires:** `T01`, `T02`, `C01` | **References:** none

### Scope Definition and EV-C Ascertainment

The corpus targets complete retrieval of *Enterovirus C* (specifically all polioviruses plus EV-C non-polio comparators) while intentionally retaining out-of-EV-C enteroviruses pulled by broad `"polio"` free-text terms (`raw/genbank_query.md`, `T01`). Exact *Enterovirus C* ascertainment (`record_taxonomy.tsv.gz` `taxon_name` or `records.tsv.gz` `organism_name` in `{"Enterovirus C", "Enterovirus coxsackiepol"}`, excluding *Rhinovirus C* `"Enterovirus cerhino"`) yields `16,838` archive EV-C records and `16,834` canonical EV-C records (`10,052` poliovirus + `6,782` NPEV), compared with `16,847` records returned by a retrospective NCBI Nucleotide EV-C search (exact record-level overlap unverified). An additional `37` poliovirus records lack an explicit EV-C taxonomic label in GenBank, and `7,434` NPEV records lie outside EV-C or are genus-only (`Table S1`). Coverage outside EV-C is incomplete by construction, and GenBank is not a surveillance denominator.

### Six-Step Operational Membership Curation Protocol

1. **Evidence acquisition:** Screen all `25,727` archive records for non-Enterovirus taxonomy hits (`1,246` excluded automatically), unclassified picornaviruses rescued by capsid amino-acid homology (`23` in `final/audit/membership_rescue.tsv`), and borderline records whose organism/definition conflicts with Sabin sequence evidence (`T02`).
2. **Record linkage:** Link suspect accessions to GenBank feature tables, linked publications (`references.tsv.gz`), and capsid homology profiles to distinguish true polioviruses, non-polio enteroviruses, and non-viral constructs/contaminants.
3. **Adjudication:** Confirm out-of-corpus contaminants/vectors (`carve_exclusion`, `176` ledger-excluded), confirm mislabeled polioviruses (`membership_confirmation_polio` / `polio_recovery_confirmation`), or confirm non-polio identity (`membership_exclusion` / `membership_confirmation_not_polio`).
4. **Recorded fields:** Append explicit rows to `registry/decisions.tsv` (`C01`) documenting the exact `decision_type`, corrected `virus_type` where applicable, `reason`, and `evidence_reference`.
5. **Validation:** Rebuild and verify `final/audit/record_disposition.tsv.gz`, `final/audit/membership_rescue.tsv`, and partition totals (`10,089` poliovirus + `14,216` NPEV = `24,305` canonical).
6. **Review-register refresh:** Re-run `export/review.py` (`C02`) so any record entering `poliovirus` receives maintainer review sign-off.

### Historical Case Studies

Across Releases 5.0.0–5.4.0, membership audits excluded three non-enterovirus `FV5370xx` patent deposits, moved `M30213` and `M30219` into `poliovirus` (5.3.0), and retired 14 placeholder `confirmed_serotype = unknown` CAVA patent overrides while restoring 324 poliovirus serotypes via capsid-AA homology (5.4.0).
