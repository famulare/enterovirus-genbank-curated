## C04. Poliovirus Classification, Literature Triage, and Construct Adjudication Protocol

> **Node:** `C04` (`curation`) | **Supports:** `M1` | **Requires:** `T04`, `C01` | **References:** none

### Classification and Construct Adjudication Scope

Automated sequence-evidence rules (`T02`, `T04`) classify most poliovirus records deterministically, but intermediate-divergence VDPVs (`0.6%/1.0%`–`15.0%`), low-divergence attested VDPVs, short non-VP1 fragments, chimeras, and laboratory constructs require literature-backed human adjudication (`Table S3`). All `24,305` canonical records were screened for engineered/construct status (`46` flagged `TRUE`).

### Six-Step Operational Classification and Construct Curation Protocol

1. **Evidence acquisition:** Triage records with declined `poliovirus_classification` (`461` remaining declined), intermediate Sabin divergence without clear metadata attestation, discordant metadata-vs-sequence calls, or construct/patent/chimera keywords in `definition`, `comment`, `/note`, or `references.tsv.gz`. Retrieve primary PubMed/PMC papers, dissertations, or WHO reports.
2. **Record linkage:** Match published tables, strain lists, and phylogenetic figures to exact GenBank `accession` / `version` rows by isolate code, collection year, country, and VP1 divergence (`final/audit/classification_divergence.tsv.gz`). Never assume shared generic strain names imply identical classification.
3. **Adjudication:** Assign a controlled GPLN tier (`Sabin`, `Sabin-like`, `VDPV`, `VDPV-n`, `cVDPV`, `cVDPV-n`, `iVDPV`, `nOPV`, `nOPV-L`, `wild`, `vaccine`, `reference/lab`, `engineered/lab`, `recombinant/lab`, `chimera`, `defective-interfering particle`, or `unresolved`) and determine `engineered_or_construct` (`TRUE` only for laboratory-constructed clones, chimeras, replicons, site-directed mutants, or synthetic constructs; `FALSE` for natural field/vaccine isolates). Decline when primary sources are unavailable or contradictory.
4. **Recorded fields:** Append `manual_override`, `legacy_classification_override`, `isolate_linkage_approval`, or `canonical_reference_confirmation` rows to `registry/decisions.tsv` (`C01`) citing the primary `evidence_reference` (`157` formal works in `docs/methods/references.bib`).
5. **Validation:** Rebuild and verify `final/audit/classification_divergence.tsv.gz`, `final/audit/decision_applications.tsv.gz`, and `validation/invariants.py` (`T11`) confirm zero vocabulary or partition violations.
6. **Review-register refresh:** Reconcile affected poliovirus batches in `registry/review_register.tsv.gz` (`C02`).

### Historical Case Studies

Full-population engineered/construct readjudications (`docs/engineered-readjudication.md`, `docs/engineered-full-population-readjudication.md`) separated natural OPV/NPEV recombinants from laboratory chimeras and infectious clones, while `docs/classification-migration-gap.md` resolved legacy pre-v4 classification discrepancies against explicit primary-source citations.
