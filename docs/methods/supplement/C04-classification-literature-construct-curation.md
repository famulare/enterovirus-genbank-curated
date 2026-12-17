## C04. Poliovirus Classification, Literature Triage, and Construct Adjudication Protocol

> **Node:** `C04` (`curation`) | **Supports:** `M1` | **Requires:** `T04`, `C01` | **References:** none

### Classification and Construct Adjudication Scope

Repository rules (`T02`, `T04`) assign `Sabin-like`, broad `VDPV`, and `wild` tiers from sequence divergence, plus `567` text-only calls and `188` automatic isolate-linked inferences. In Release 6.0.0, `465` records carry the broad `VDPV` label (`395` from divergence alone, `47` from text, `12` from isolate linkage, and `11` from curation), distinct from the `461` retained poliovirus records with blank classifications. Establishing `cVDPV` or `iVDPV` when deposit text is silent, resolving blank classifications, and adjudicating constructs across all `24,305` canonical records (`46` flagged `TRUE`: `41` poliovirus, `5` non-polio) require primary-source review (`Table S2`).

### Operational Classification and Construct Curation Instructions

Follow these six steps when adjudicating classification or construct status:

1. **Acquire evidence:** Triage declined `poliovirus_classification` cells (`461` remaining blank), unrefined `VDPV` records lacking epidemiologic attribution, discordant metadata-vs-sequence calls, or construct/chimera/clone clues in `definition`, `comment`, `/note`, or `references.tsv.gz`. Retrieve primary PubMed/PMC papers, dissertations, or WHO reports.
2. **Link records:** Match published tables, strain lists, and phylogenetic figures to exact GenBank `accession` and `version` rows by isolate code, collection year, country, and VP1 divergence (`final/audit/classification_divergence.tsv.gz`).
3. **Adjudicate:** Assign a controlled poliovirus classification value (`Sabin`, `Sabin-like`, `VDPV`, `VDPV-n`, `cVDPV`, `cVDPV-n`, `iVDPV`, `nOPV`, `nOPV-L`, `wild`, `vaccine`, `reference/lab`, `engineered/lab`, `recombinant/lab`, `chimera`, or `defective-interfering particle`) and adjudicate `engineered_or_construct` (`TRUE` when someone assembled that specific genotype for a purpose and it did not occur in nature; re-deposits of a natural reference take that reference's label). Leave `poliovirus_classification` blank when evidence is insufficient or contradictory; note that although `unresolved` appears in `controlled_vocabularies.tsv`, none of the `461` declined classifications stores that literal (unlike `vdpv_lineage_group_status`, where `unresolved` is stored on `9` records).
4. **Record fields:** Append `manual_override`, `legacy_classification_override`, `isolate_linkage_approval`, or `canonical_reference_confirmation` rows to `registry/decisions.tsv` (`C01`) with `new_value` and a verified `evidence_reference`.
5. **Validate candidate:** Run `evgc validate-ledger registry/decisions.tsv` and a scratch `evgc build-metadata --output <scratch> --guard-inputs` (with `--allow-review-downgrade` if vouched inputs changed) and inspect `<scratch>/audit/classification_divergence.tsv.gz` and `<scratch>/audit/decision_applications.tsv.gz`.
6. **Refresh review register:** Update `registry/review_register.tsv.gz` via `evgc refresh-review-register` (`C02`, `registry/README.md`).

### Historical Case Studies

Full-population construct readjudications (`docs/engineered-readjudication.md`, `docs/engineered-full-population-readjudication.md`) retired the legacy `\bPAT\b` division shortcut (which had flagged all 506 patent-division records `TRUE`) and separated natural OPV/NPEV recombinants from laboratory chimeras and infectious clones, while `docs/classification-migration-gap.md` reconciled pre-v4 classification discrepancies.
