## C03. Corpus Scope Definition, EV-C Ascertainment Audit, and Membership Curation

> **Node:** `C03` (`curation`) | **Supports:** `M0`, `M5` | **Requires:** `T01`, `T02`, `C01` | **References:** none

### Scope Origin and EV-C Ascertainment

The 2026-05-07 GenBank search was submitted for poliovirus; NCBI's query translation expanded the search to include *Enterovirus C* (`raw/genbank_query.md`, `docs/history.md`), and the curators retained the resulting non-polio enteroviruses as a comparator partition. Exact *Enterovirus C* ascertainment (`record_taxonomy.tsv.gz` `taxon_name` or `records.tsv.gz` `organism_name` in `{"Enterovirus C", "Enterovirus coxsackiepol"}`, excluding *Rhinovirus C* `"Enterovirus cerhino"`) yields `16,838` labeled EV-C records in the `25,727`-record archive and `16,834` canonical EV-C records (`10,052` poliovirus + `6,782` non-polio), compared with `16,847` records returned by a retrospective NCBI Nucleotide EV-C search (a count comparison only; exact record-level overlap is unverified). An additional `37` poliovirus records lack an explicit EV-C label in GenBank, and `7,434` non-polio records lie outside EV-C or are genus-only (`Table S1`). Coverage outside EV-C is incomplete by construction, and GenBank is not a surveillance denominator.

### Operational Membership Curation Instructions

Follow these six steps when auditing corpus inclusion and partition boundaries:

1. **Acquire evidence:** Screen archive records for non-Enterovirus taxonomy hits (`1,246` excluded automatically), rescued records lacking an *Enterovirus* label (`23` in `final/audit/membership_rescue.tsv`: `14` byte-identical to a carved enterovirus and `9` below the capsid-AA distance threshold, all already inside the `24,305` retained rows), and records whose organism/definition conflicts with sequence evidence (`T02`).
2. **Link records:** Inspect GenBank features, linked publications (`references.tsv.gz`), and capsid homology profiles to distinguish polioviruses, non-polio enteroviruses, and non-viral constructs or contaminants.
3. **Adjudicate:** Exclude non-viral contaminants/vectors from the corpus (`membership_exclusion`: `172` active; `carve_exclusion`: `4` active; `176` total), confirm mislabeled polioviruses (`membership_confirmation_polio` / `polio_recovery_confirmation`), or retain confirmed non-polio records in the comparator partition (`membership_confirmation_not_polio`).
4. **Record fields:** Append rows to `registry/decisions.tsv` (`C01`) documenting `decision_type`, `new_value`, `reason`, and `evidence_reference`.
5. **Validate candidate:** Run a scratch `evgc build-metadata --output <scratch> --guard-inputs` (with `--allow-review-downgrade` if vouched inputs changed) and verify `<scratch>/audit/record_disposition.tsv.gz`, `<scratch>/audit/membership_rescue.tsv`, and partition totals (`10,089` poliovirus + `14,216` non-polio = `24,305` canonical).
6. **Refresh review register:** Update `registry/review_register.tsv.gz` via `evgc refresh-review-register` (`C02`, `registry/README.md`) so any record entering `poliovirus` receives maintainer batch sign-off.

### Historical Case Studies

Across Releases 5.0.0–5.4.0, membership audits excluded three non-enterovirus `FV5370xx` patent deposits, moved `M30213` and `M30219` into `poliovirus` (5.3.0), and retired 14 placeholder `confirmed_serotype = unknown` CAVA patent overrides while restoring 324 poliovirus serotypes via capsid-AA homology (5.4.0).
