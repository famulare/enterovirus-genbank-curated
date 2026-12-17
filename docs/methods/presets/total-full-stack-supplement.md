# Supplemental Methods (`enterovirus-genbank-curated` v6.0.0)

> Reproduced/adapted from the CC0-1.0 reference methods documentation of `enterovirus-genbank-curated` v6.0.0 (Schema 4.0.0, commit `47e1e92851401491c04513c580784c125c673e06`).
> *Requested:* `M0`, `M1`, `M2`, `M3`, `M4a`, `M4b`, `M5`, `M6`, `M7` | *Closure:* `full` | *Nodes (21):* `T01`, `C01`, `C02`, `T02`, `T03`, `C03`, `T04`, `C04`, `T05`, `C05`, `T07`, `T08`, `T09`, `T06`, `C06`, `T10`, `T11`, `T12`, `T13`, `C07`, `C08`

## T01. GenBank Acquisition, Archive Authentication, and Relational Normalization

> **Node:** `T01` (`computational`) | **Supports:** `M0` | **Requires:** none | **References:** none

### Acquisition and Archive Authentication

Source records were retrieved from the NCBI GenBank Nucleotide database on `2026-05-07` using the union organism and free-text query archived in `raw/genbank_query.md`, returning 25,727 records (`16,838` carrying an explicit *Enterovirus C* taxonomic label in `record_taxonomy.tsv.gz` or `records.tsv.gz`). Raw GenBank flatfiles are immutable inputs authenticated before every build against SHA-256 checksums pinned in `raw/raw_manifest.json`. No network access occurs after snapshot capture; all downstream stages execute offline against the verified flatfile archive.

### Relational Normalization

`src/enterovirus_genbank_curated/genbank/parse.py` parses each flatfile entry deterministically into a normalized relational bundle exported by `export/source.py` under `final/source/normalized_tsv/`:

- `records.tsv.gz`: one row per accession.version (`record_id`), storing `accession`, `version`, `length_nt`, `molecule_type`, `topology`, `division`, `update_date`, `definition`, `organism_name`, `comment`, and `sequence_sha256`.
- `record_taxonomy.tsv.gz`: ordered NCBI lineage ranks (`taxon_name`, `rank_order`) per `record_id`.
- `features.tsv.gz` and `feature_qualifiers.tsv.gz`: GenBank feature table coordinates, strand, feature key (`source`, `CDS`, `mat_peptide`, `5'UTR`, `3'UTR`), and key-value qualifiers (`/host`, `/isolation_source`, `/collection_date`, `/geo_loc_name`, `/country`, `/isolate`, `/strain`, `/note`, `/product`, `/codon_start`, `/environmental_sample`).
- `references.tsv.gz` and `reference_authors.tsv.gz`: deposited publication blocks (title, journal, PubMed ID, authors) linked by `record_id` and `ref_index`.

Every normalized table is keyed by `record_id` (`accession.version`), sorted lexicographically, and hashed into `final/audit/release_file_manifest.tsv`. Nucleotide sequences are uppercased, stripped of whitespace, and verified against `length_nt` and `sequence_sha256`.

## C01. Decision Ledger Contract, Rule Catalog Governance, and Queue Triage

> **Node:** `C01` (`curation`) | **Supports:** `M0` | **Requires:** none | **References:** none

### Decision Ledger Contract and Rule Catalog

All human-adjudicated overrides and exclusions live in a single append-audited table, `registry/decisions.tsv` (`7,904` total rows: `7,650` active, `210` retired, `44` superseded), governed alongside `17` deterministic rules declared in `registry/rules.json` (`Table S2`). Every ledger row carries a unique `decision_id`, `accession`, `field_name`, `decision_type` (11 controlled types in `controlled_vocabularies.tsv`), `value`, `status` (`active`/`retired`/`superseded`), `reason`, `evidence_reference`, and `curator_date`.

`curate/apply.py` applies active ledger rows during build, producing `final/audit/decision_applications.tsv.gz` (`10,414` applications), `final/audit/decision_index.tsv.gz`, and `final/audit/decision_sources.tsv.gz` (`17,056` source links; `11,399` citation pairs). Crucially, `value_without_decision` is computed as a **whole-ledger-withheld counterfactual** (running all rules with the entire decision ledger withheld, not a per-row leave-one-out), allowing curators to audit aggregate rule-vs-ledger divergence cleanly.

### Six-Step Operational Curation Protocol

1. **Evidence acquisition:** `curate/queue.py` flags records with declined fields, rule-vs-metadata conflicts, or unreviewed changes into deterministic triage queues (`273` queue groups covering `24,736` record-field items). Curators inspect raw GenBank features, linked publications (`references.tsv.gz`), and external primary literature (PubMed/PMC/WHO reports).
2. **Record linkage:** Candidate external evidence is matched to exact `accession` / `version` identifiers via isolate name, strain designation, collection date, country, and nucleotide/VP1 corroboration (`T02`); unverified name collisions are rejected.
3. **Adjudication:** Curators decide whether a recurring pattern warrants a general deterministic rule update (`registry/rules.json`) or a record-specific entry in `registry/decisions.tsv`. Ambiguous cases with insufficient primary evidence are left declined rather than forced.
4. **Recorded fields:** Accepted overrides append a new `active` row to `registry/decisions.tsv` with explicit `decision_type`, concise `reason`, and verifiable `evidence_reference` (PMID, PMCID, DOI, dissertation, report, or internal audit note); replaced entries transition to `superseded` or `retired` without deletion.
5. **Validation:** Rebuild offline (`evgc build`), verify `decision_applications.tsv.gz` confirms every active row fired as expected (zero orphan/unapplied active rows), and run `evgc validate-contracts`.
6. **Review-register refresh:** `export/review.py` reconciles ledger updates against `registry/review_register.tsv.gz` (`C02`) so affected records reflect current curation coverage.

## C02. Review Register and Batch-to-Record Sign-Off Governance

> **Node:** `C02` (`curation`) | **Supports:** `M0` | **Requires:** `C01` | **References:** none

### Batch-to-Record Sign-Off Contract

`registry/review_register.tsv.gz` tracks curation coverage for every canonical record across releases (`export/review.py` -> `final/audit/review_outcomes.tsv.gz`). In Release 6.0.0, the register partitions the `24,305` canonical records into `10,089` `vouched` poliovirus records and `14,216` `provisional` NPEV records (all `unchanged` relative to the prior signed-off baseline).

**Scope caveat:** `vouched` indicates **batch-level curation coverage**—the record sits within the reviewed poliovirus partition whose rules, conflict queues, and targeted audits were signed off by the maintainer—**not** a guarantee that every individual metadata cell of that record was manually verified against primary literature. `provisional` denotes records receiving deterministic rule derivation without per-record manual review.

### Six-Step Operational Review-Register Protocol

1. **Evidence acquisition:** After any rule change (`registry/rules.json`), ledger edit (`C01`), or GenBank refresh, `export/review.py` compares newly derived canonical rows against the prior signed-off `registry/review_register.tsv.gz` snapshot to classify each record as `unchanged`, `new`, `changed`, or `removed`.
2. **Record linkage:** Diffs are joined 1-to-1 on `accession` and `version`, cross-linked to the triggering `rule_id` or `decision_id` in `final/audit/projection_provenance.tsv.gz` and `final/audit/decision_applications.tsv.gz`.
3. **Adjudication:** The maintainer reviews every `new` or `changed` poliovirus batch (and any cross-partition movement between `poliovirus` and `non_polio_enterovirus`), confirming intended scientific behavior or opening corrective ledger/rule tickets.
4. **Recorded fields:** Approved batches update `registry/review_register.tsv.gz` with release version, `curation_status` (`vouched` or `provisional`), and sign-off provenance; unreviewed comparator additions remain `provisional`.
5. **Validation:** `validation/invariants.py` (`T11`) verifies exact row parity between `sequence_metadata.tsv.gz`, `registry/review_register.tsv.gz`, and `final/audit/review_outcomes.tsv.gz`, failing the build if any `poliovirus` row lacks a valid review status or if unexplained drift remains unsigned.
6. **Review-register refresh:** The refreshed `registry/review_register.tsv.gz` is committed alongside release metadata prior to `scripts/stage_release.py` promotion (`T12`).

## T02. Sabin Reference Coordinate Frame and Ungapped k-mer Sequence Evidence Engine

> **Node:** `T02` (`computational`) | **Supports:** transitive prerequisite | **Requires:** `T01` | **References:** none

### Sabin Reference Coordinate Frame

`derive/regions.py` defines the fixed reference coordinate system from the three canonical Sabin vaccine strains: Sabin 1 (`AY184219.1`, 7,441 nt), Sabin 2 (`AY184220.1`, 7,439 nt), and Sabin 3 (`AY184221.1`, 7,432 nt). Each genome is partitioned into 13 non-overlapping regions—2 untranslated regions (`5'UTR`, `3'UTR`) and 11 mature peptides (`VP4`, `VP2`, `VP3`, `VP1`, `2A`, `2B`, `2C`, `3A`, `3B`, `3C`, `3D`, with `3D` absorbing the terminal polyprotein stop codon)—yielding 39 coordinate intervals exported in `final/alignments/reference_region_coordinates.tsv`.

### Ungapped k-mer Sequence Evidence Engine

To evaluate poliovirus serotype and Sabin divergence without circular dependence on multiple-sequence alignments, `derive/evidence.py` aligns each query sequence (both forward and reverse-complement orientations) against all three Sabin references via an ungapped diagonal seed-and-extend matcher:

| Parameter | Constant | Value | Role |
|---|---|---:|---|
| Seed length | `SEED` | `12` nt | Exact ungapped k-mer match to Sabin reference |
| Diagonal support floor | `MIN_DIAGONAL_ANCHORS` | `5` anchors | Minimum collinear seeds on a dominant diagonal to accept placement |
| Minimum VP1 overlap | `MIN_VP1_NT` | `50` nt | Floor for VP1-based divergence scoring |
| Minimum P1 capsid overlap | `MIN_CAPSID_NT` | `50` nt | Floor for P1-capsid fallback scoring when VP1 `<50` nt |
| Implausible divergence ceiling | `IMPLAUSIBLE_DIVERGENCE_PCT` | `40.0%` | Above ceiling, sequence evidence is refused as non-homologous/corrupt |
| Homogeneity chunk width | `CAPSID_HOMOGENEITY_CHUNK_NT` | `150` nt | Non-overlapping capsid sub-windows for recombination/chimera screening |
| Minimum chunk length | `MIN_HOMOGENEITY_CHUNK_NT` | `30` nt | Minimum aligned bases per chunk |
| Minimum chunks required | `MIN_HOMOGENEITY_CHUNKS` | `2` chunks | Minimum chunks to evaluate spatial homogeneity |
| Maximum chunk deviation | `MAX_CAPSID_CHUNK_DEVIATION_PCT` | `15.0%` | Max divergence spread across capsid chunks before refusing homogeneous call |
| VP1 homogeneity bypass floor | `VP1_HOMOGENEITY_FLOOR_NT` | `300` nt | VP1 spans `>=300` nt evaluate VP1 directly without P1 chunk veto |

Nucleotide divergence is computed over unambiguous `A/C/G/T` matched sites, rounded to 3 decimal places, and compared against thresholds using exact `Decimal` arithmetic to eliminate floating-point boundary drift. All per-record divergence measurements are exported to `final/audit/classification_divergence.tsv.gz`.

## T03. Canonical Inclusion (Carve), Partitioning, and Transported Columns

> **Node:** `T03` (`computational`) | **Supports:** `M0` | **Requires:** `T01`, `T02`, `C01` | **References:** none

### Canonical Inclusion (Carve) and Membership Rescue

Starting from 25,727 normalized GenBank records (`T01`), `derive/partition.py` evaluates Enterovirus membership and ledger exclusions (`C01`) to produce `final/audit/record_disposition.tsv.gz`:

1. **Taxonomic inclusion:** Records whose NCBI lineage (`record_taxonomy.tsv.gz`) includes genus *Enterovirus* (or whose `organism_name` is an *Enterovirus* / *Poliovirus* taxon) enter the candidate enterovirus pool.
2. **Capsid amino-acid rescue:** Records lacking an *Enterovirus* taxonomic label (e.g., unclassified picornaviruses or mislabeled deposits) are screened for enterovirus capsid amino-acid homology; 23 rescued records are logged in `final/audit/membership_rescue.tsv` and retained.
3. **Exclusions:** 1,246 non-Enterovirus records (out-of-genus hits pulled by free-text `"polio"` query terms) and 176 ledger-excluded records (`carve_exclusion` in `registry/decisions.tsv`, e.g., non-viral vector/host constructs or confirmed contaminants) are removed (`1,422` total excluded), leaving 24,305 canonical records.

### Partitioning and Review-Status Assignment

Canonical records are partitioned deterministically into two disjoint `virus_group` values:

- **`poliovirus` (10,089 rows, `curation_status = vouched`):** Records carrying poliovirus taxonomy/definition corroboration, Sabin sequence evidence (`T02`), or a `membership_confirmation_polio` / `polio_recovery_confirmation` ledger decision (`10,052` explicitly labeled *Enterovirus C* in GenBank; `37` without an explicit EV-C label), minus any `membership_exclusion` or `membership_confirmation_not_polio` override.
- **`non_polio_enterovirus` (14,216 rows, `curation_status = provisional`):** All remaining canonical enterovirus records (`6,782` explicitly labeled *Enterovirus C*; `7,434` outside EV-C or genus-only).

### Transported vs. Projected Schema Columns

`derive/metadata.py` constructs the 28-column `final/canonical/sequence_metadata.tsv.gz` table (`Table S1`): 12 **transported** columns copied verbatim from normalized GenBank source tables (`accession`, `version`, `length_nt`, `molecule_type`, `division`, `update_date`, `definition`, `organism_name`, `isolate`, `strain`, `host_raw`, `isolation_source_raw`—exact list in `final/dictionaries/canonical_data_dictionary.tsv`) and 16 **projected** columns derived by versioned rules and decision-ledger overrides (`T04`, `T05`, `T06`, `T11`). Canonical sequences are exported in matching order to `final/canonical/sequences.fasta.gz`.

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

## T04. Enterovirus Typing, Poliovirus Classification, Isolate Linkage, and Construct Rules

> **Node:** `T04` (`computational`) | **Supports:** `M1`, `M5` | **Requires:** `T02`, `T03`, `C01` | **References:** none | **Companion curation:** `C04`

### Enterovirus Typing (`virus_type`)

`derive/typing.py` normalizes enterovirus types into an open canonical nomenclature (`PV1`, `PV2`, `PV3` for poliovirus; `CVA`/`CVB` + number for coxsackieviruses; `E` + number for echoviruses; `EV-`/`RV-` + species letter and number for numbered enteroviruses/rhinoviruses). For polioviruses, serotype precedence is: (1) active `registry/decisions.tsv` override; (2) NCBI organism/definition/qualifier serotype parse corroborated by Sabin sequence evidence (`T02`); (3) Sabin sequence-evidence best match when metadata omits serotype. Conflicting metadata and sequence evidence decline rather than guess (`44` poliovirus and `1,421` NPEV records declined/blank; `1,465` total).

### Poliovirus GPLN Classification (`poliovirus_classification`)

`derive/classification.py` assigns Global Polio Laboratory Network (GPLN) tiers for `virus_group == "poliovirus"` (blank for NPEV) by evaluating rules in strict precedence order:

| Precedence | Branch | Condition / Rule | Outcome |
|---:|---|---|---|
| 1 | Ledger override | Active `manual_override`, `legacy_classification_override`, or `isolate_linkage_approval` in `registry/decisions.tsv` | Curated tier |
| 2 | Sequence-evidence gate | From `T02`: VP1 divergence (`>=50` nt) preferred; P1 capsid fallback (`>=50` nt) if VP1 `<50` nt. Refuse if divergence `>=40.0%` or capsid chunks fail homogeneity (`>15.0%` deviation across `>=2` chunks of `>=30` nt when VP1 `<300` nt). | `Sabin-like` if `<1.0%` (PV1/PV3) or `<0.6%` (PV2); `wild` if `>=15.0%`; intermediate zone (`[1.0%, 15.0%)` PV1/PV3 or `[0.6%, 15.0%)` PV2) requires attestation |
| 3 | Attestation override of Sabin-like | Explicit primary-source or metadata attestation in `ATTESTED_OVER_SABIN_LIKE = {"cVDPV", "iVDPV"}` (excludes `cVDPV-n` and never overrides `wild`) | Promotes low-divergence VDPV isolates to `cVDPV` / `iVDPV` |
| 4 | Metadata / reference-title fallback | Requires a usable serotype (`PV1`/`PV2`/`PV3`) first; parses strain/definition/note/reference-title keywords (`Sabin`, `nOPV`, `cVDPV`, `iVDPV`, `VDPV`, `wild`) | Matching tier; otherwise **decline** (`461` declined) |

### Isolate Linkage and Engineered Constructs

`derive/isolate_linkage.py` propagates verified classifications across multi-record deposits sharing an unambiguous isolate identifier only when explicitly approved via `isolate_linkage_approval` ledger rows (never blind propagation across unverified shared names). `derive/engineered.py` flags `engineered_or_construct` (`TRUE` for `46` records; `FALSE` otherwise) when GenBank division (`PAT`/`SYN`), structural cloning/chimera/infectious-clone/replicon/mutant markers, or curated adjudication (`C04`) establish laboratory construction rather than natural infection or standard vaccine/surveillance isolation.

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

## T05. Temporal, Geographic, Epidemiologic, and Sequence-Scope Derivation Rules

> **Node:** `T05` (`computational`) | **Supports:** `M2`, `M5` | **Requires:** `T03`, `C01` | **References:** none | **Companion curation:** `C05`

### Collection Dates (`collection_date`, `collection_date_precision`, `collection_date_range`)

`derive/dates.py` and `derive/date_identifiers.py` parse temporal metadata under strict non-imputation guards:

1. **Ledger override:** Active `date_override` entries in `registry/decisions.tsv` take precedence (`C05`).
2. **Deposited `/collection_date`:** Parsed into ISO-8601 `day` (`YYYY-MM-DD`, `6,841` rows), `month` (`YYYY-MM`, `1,457` rows), `year` (`YYYY`, `12,992` rows), or bounded `range` (`121` rows, where `collection_date` stores the midpoint year rounded down and `collection_date_range` stores `earliest..latest`). **Refusal guard:** if `/collection_date` is present but malformed or unparseable, the parser **declines** without falling through to isolate-identifier year extraction.
3. **Identifier year recovery:** Invoked only when `/collection_date` is absent. Extracts unambiguous 4-digit years (or structured country/year isolate tokens) while suppressing ambiguous numeric serials; an explicit-designation second pass can recover a year after the numeric-token suppressor when an explicit isolate/strain year format is present. Missing dates receive `collection_date_precision = NA` (`2,894` rows).

### Geographic Normalization (`country_iso3`)

`derive/geo.py` maps `/geo_loc_name` and legacy `/country` prefixes (splitting on `:` before subnational detail) through a deterministic synonym table to ISO-3166-1 alpha-3 codes (`country_iso3`), resolving historical country names (e.g., `Zaire` -> `COD`, `Czechoslovakia` -> declined if post-split ambiguous) and declining unresolvable or multi-country strings.

### Epidemiologic Metadata (`sample_origin`, `surveillance_stream`, `specimen_type`)

`derive/epi.py` runs identical evidence-first rules across **both** poliovirus and NPEV partitions (populating `11,975` NPEV `sample_origin`, `3,316` `surveillance_stream`, and `8,279` `specimen_type` rows; declining `4,969`, `18,356`, and `12,617` records across the corpus):

- **`sample_origin`:** `human` (human `/host`, human specimen keyword in `/isolation_source`, or `ENV` division), `non-human` (named non-human `/host` or `PAT` division), or `vaccine` (ledger-only; never emitted by rule).
- **`surveillance_stream`:** Tested in priority order: `healthy/community` (tested **before** clinical because healthy contacts of cases mention both), `AFP/clinical`, `environmental` (sewage/wastewater keywords or valueless `/environmental_sample` flag when no specimen is named); `vaccine/reference` and `engineered/lab` are ledger-only.
- **`specimen_type`:** `stool` (only when explicitly named—no `default_stool` assumption), `respiratory`, `environmental`, `CNS`, or `serum`.

### Genomic Coverage (`sequence_scope`)

`derive/scope.py` assigns `sequence_scope` for `virus_group == "poliovirus"` (`not_applicable` for all NPEV records) using GenBank feature labels, definition text, and Sabin VP1 length bounds: `complete_genome`, `capsid` (P1/capsid precursor), `vp1_complete` (VP1 feature at canonical length), `vp1_partial` (VP1 named below canonical length), or `other_fragment` (named non-VP1 region or other fragment).

## C05. Temporal and Epidemiologic Metadata Curation Policy

> **Node:** `C05` (`curation`) | **Supports:** `M2`, `M5` | **Requires:** `T05`, `C01` | **References:** none

### Non-Imputation Policy for Temporal and Epidemiologic Fields

Temporal (`collection_date`, `collection_date_precision`, `collection_date_range`) and epidemiologic (`sample_origin`, `surveillance_stream`, `specimen_type`) curation enforces strict non-imputation: ambiguous or missing metadata remain blank (`declined` or `NA`) rather than inheriting legacy defaults (such as assuming `stool` for every poliovirus isolate or imputing mid-year dates from publication dates).

### Six-Step Operational Temporal and Epidemiologic Curation Protocol

1. **Evidence acquisition:** Triage poliovirus records with missing or malformed `/collection_date` (`2,894` missing corpus-wide), implausible collection years (e.g., post-submission or pre-1930 artifacts), or declined epidemiologic fields (`4,969` origin, `18,356` stream, `12,617` specimen) using linked publications (`references.tsv.gz`) and primary surveillance reports.
2. **Record linkage:** Verify that any published sampling date, host status, clinical presentation (`AFP/clinical` vs. `healthy/community`), or environmental sampling site unambiguously maps to the specific GenBank `accession` / `version` via isolate identifier and country.
3. **Adjudication:** Preserve the exact reported temporal granularity (`day`, `month`, `year`, or bounded `range` with midpoint year rounded down in `collection_date` and `earliest..latest` in `collection_date_range`). Assign `vaccine`, `vaccine/reference`, or `engineered/lab` epidemiologic tiers only when primary documentation establishes non-surveillance origin; never infer `stool` or `AFP/clinical` from absence of evidence.
4. **Recorded fields:** Append `date_override` or `manual_override` entries to `registry/decisions.tsv` (`C01`) with explicit `reason` and verifiable `evidence_reference`.
5. **Validation:** Rebuild and run `tests/test_curated_date_precision.py` alongside `validation/invariants.py` (`T11`) to verify precision-field coupling (`collection_date_precision == "NA"` iff `collection_date == ""`; `collection_date_range` populated iff `precision == "range"`).
6. **Review-register refresh:** Reconcile modified poliovirus records in `registry/review_register.tsv.gz` (`C02`).

### Historical Case Studies

In transitioning from legacy curation to Schema 4.0.0, the `default_stool` assumption was removed from `derive/epi.py`, malformed `/collection_date` strings were barred from falling through to isolate-identifier heuristics (`T05`), and NPEV records began receiving the same evidence-first epidemiologic rules without manual overrides (`11,975` origin, `3,316` stream, `8,279` specimen populated).

## T07. Alignment Population Derivation and Homology-Guided Sequence Segmentation

> **Node:** `T07` (`computational`) | **Supports:** transitive prerequisite | **Requires:** `T01`, `T03`, `T04` | **References:** none

### Alignment Population Derivation

`align/population.py` and `align/contract.py` derive the exact member list of each alignment artifact directly from curated canonical metadata (`final/canonical/sequence_metadata.tsv.gz`, `T03`, `T04`) rather than from sequence-evidence confidence gates, guaranteeing a 1-to-1 row correspondence with canonical metadata:

- **Per-serotype anchored artifacts:** `PV1_unified` (`virus_group == "poliovirus"`, `virus_type == "PV1"`, `4,425` rows), `PV2_unified` (`PV2`, `3,936` rows), `PV3_unified` (`PV3`, `1,684` rows). The `44` poliovirus records with blank `virus_type` are assigned sentinel `PV?` and included in `POLIO_unified` and `EV_unified` only.
- **Unified artifacts:** `POLIO_unified` (`10,089` rows), `NPEV_unified` (`14,216` rows, blank `virus_type` sentinel `unknown`), and `EV_unified` (`24,305` rows).
- **Tier unification:** Legacy 2.4.1 backbone/addon heuristics were retired in Release 6.0.0; all coding rows enter the unified backbone tier.

### Homology-Guided Sequence Segmentation

`align/segment.py` partitions every record into `(ncr5, orf_nt, aa, ncr3)` with full IUPAC reverse-complement handling (`ACGTNRYWSKMBDHV` <-> `TGCANYRWSMKVHDB`) and whole-codon translation (any non-ACGT or partial codon translates to `X`):

1. **Annotated CDS path (`method = "annotated"`):** Extracts the primary `CDS` feature (`_primary_cds`, splicing multi-part joins via `_splice`, applying `/codon_start` phase offset, stripping terminal stop codons, and masking internal stops). Accepted if `n_internal_stops <= 1` (`accept_annotated_max_internal_stops = 1`) and `len(aa) >= 20` (`accept_annotated_min_aa = 20`). Leading and trailing flanks become `ncr5` and `ncr3`.
2. **Corpus homology pool:** Built once from accepted annotated records: protein 6-mer set (`infer_kmer_size = 6`) from annotated polyproteins `>=600` aa (`infer_pool_min_aa = 600`; `5,356` proteins), and 5'NCR 12-mer set (`noncoding_orient_kmer = 12`) from annotated `ncr5` spans.
3. **Six-frame inference path (`method = "inferred"`):** For records lacking an accepted annotated CDS, enumerates all stop-free ORFs across 6 frames (`len(aa) >= 20`, `X`-fraction `<= 0.40`), scoring each candidate by 6-mer containment against the protein pool. **Two-regime ranking switch (`infer_confident_homology = 0.30`):** if one or more candidates achieve containment `>= 0.30`, the **longest** such candidate wins (ties broken by containment, then deterministic coordinate order); only when no candidate clears `0.30` does the highest-containment candidate win. The winner is accepted as coding if containment `>= 0.15` (`infer_min_homology = 0.15`) and does not lose to the 5'NCR pool by `> 0.30` (`noncoding_homology_margin = 0.30`). If a 5' head of an inferred ORF reads as 5'NCR rather than protein, `_boundary_cut` splits that head into `ncr5` (`ncr3` remains empty).
4. **Non-coding and unplaceable paths:** Records failing coding acceptance are oriented against the 5'NCR 12-mer pool; if 5'NCR containment `>= 0.40` (`noncoding_min_ncr_homology = 0.40`), `method = "noncoding"` routes the whole oriented sequence to `ncr5`; otherwise `method = "none"` (`absence_reason` logged in provenance) yields an all-gap row.
5. **Padded assembly-gap removal (`_drop_ambiguous_runs`):** Any run of `>=30` wholly-ambiguous codons (`drop_ambiguous_run_aa = 30`, e.g., `NNN` assembly-gap padding) is removed from `orf_nt`/`aa` prior to alignment (`39,528` nt across `EV_unified`) and recorded per row as `unsequenced_nt` in the coverage sidecar so unsequenced gaps remain distinguishable from true deletions.

## T08. Structural Non-Coding Region (5'NCR and 3'NCR) Covariance-Model Alignment

> **Node:** `T08` (`computational`) | **Supports:** transitive prerequisite | **Requires:** `T07` | **References:** none

### Structural Covariance Models and Pinned Toolchain

Because enterovirus 5' and 3' non-coding regions (NCRs) evolve under conserved RNA secondary-structure constraints (cloverleaf, IRES domains II–VI, and 3' stem-loops) where primary-sequence aligners misplace stems, `align/structural.py` aligns NCR blocks using `Infernal 1.1.5` (`cmalign`, `--threads 8`, pinned in `registry/toolchain.json`) against pre-built, SHA-256-pinned covariance models (`registry/alignment_seeds/`, managed by `align/seeds.py`):

- **Serotype-specific models (`PV1`, `PV2`, `PV3`):** `pv{1,2,3}_ncr_5p.cm` and `pv{1,2,3}_ncr_3p.cm`.
- **Poliovirus and cross-species models (`POLIO`, `NPEV`, `EV`):** `polio_ncr_{5p,3p}.cm` for `POLIO_unified` and `npev_ncr_{5p,3p}.cm` for `NPEV_unified` and `EV_unified`.

### Artifact-Specific NCR Acceptance Windows

Before invoking `cmalign`, `align/structural.py` filters segmented `ncr5` and `ncr3` fragments (`T07`) against artifact-specific length bounds declared in `align/contract.py` (`Table S4`):

| Artifact(s) | 5'NCR Acceptance Window (nt) | 3'NCR Acceptance Window (nt) | Out-of-Window Handling |
|---|---|---|---|
| `PV1_unified`, `PV2_unified`, `PV3_unified`, `POLIO_unified` | `50–1,000` | `20–150` | Excluded NCR block is gap-padded; canonical row is retained |
| `EV_unified` | `50–1,000` | `20–350` | Excluded NCR block is gap-padded; canonical row is retained |
| `NPEV_unified` | `>=50` (no upper ceiling) | `>=20` (no upper ceiling) | Excluded NCR block is gap-padded; canonical row is retained |

Fragments shorter than the lower bound lack structural anchor power; upper bounds on poliovirus and `EV_unified` exclude misannotated polyprotein or chimeric flanks from distorting covariance-model alignment. Every `method = "noncoding"` record passing the 5'NCR homology floor (`T07`) is offered directly to the 5'NCR block. Excluded fragments never drop a record from the alignment; `align/stitch.py` pads the excluded NCR block with gaps and records the omission in per-artifact coverage and provenance outputs.

## T09. Sabin-Anchored Pairwise Codon-Aware Alignment Stack (PV1, PV2, PV3)

> **Node:** `T09` (`computational`) | **Supports:** `M4a` | **Requires:** `T02`, `T07`, `T08` | **References:** none

### Fixed Sabin Reference Coordinate Projection

`align/anchored.py` constructs the three per-serotype poliovirus alignments (`PV1_unified`: 4,425 × 7,441 nt anchored on Sabin 1 `AY184219.1`; `PV2_unified`: 3,936 × 7,439 nt on Sabin 2 `AY184220.1`; `PV3_unified`: 1,684 × 7,432 nt on Sabin 3 `AY184221.1`) so every alignment column maps 1-to-1 to a Sabin reference nucleotide and mature-peptide coordinate (`T02`, `final/alignments/reference_region_coordinates.tsv`).

### Pairwise Dynamic-Programming Scoring and Projection

Each segmented record (`T07`) is aligned independently to its homologous Sabin reference:

| Block | Alphabet | Match / Substitution Scoring | Internal Gap Open / Extend | End Gaps | Tie-Break |
|---|---|---|---|---|---|
| Coding (`CDS`) | Protein (back-translated to codons) | `BLOSUM62` | `-11.0` / `-1.0` | `0.0` (free) | Forward deterministic order |
| Nucleotide fallback / NCR projection | Nucleotide | `+2.0` match / `-1.0` mismatch | `-50.0` / `-10.0` | `0.0` (free) | Forward deterministic order |

- **Insertion clipping:** Columns corresponding to insertions relative to the Sabin reference are clipped during projection to preserve fixed Sabin width (`7,441`, `7,439`, `7,432` nt). Clipped nucleotide counts are audited per row (e.g., 7,245 nt clipped across 118 full-length PV1 rows out of 6,207,875 placed residues) and reported in `*.coverage.tsv.gz` and `*.provenance.json`.
- **Documented exception:** `OR538733` carries an explicit p-distance guard bypass preserved from upstream adjudication (`align/contract.py`).
- **NCR projection and stitching:** Structural 5' and 3' NCR blocks (`T08`) are projected onto Sabin 5'UTR and 3'UTR reference columns and concatenated with the projected CDS block by `align/stitch.py` (`block_widths`: `PV1` 742/6,630/69 nt; `PV2` 747/6,621/71 nt; `PV3` 742/6,618/72 nt).

### Export and Validation

`export/alignment.py` emits four files per artifact (`*_aln.fasta.gz`, `*.sto.gz` with Stockholm `#=GC RF` reference mask, `*.coverage.tsv.gz`, and `*.provenance.json`), verified by `validation/alignment.py` for exact Sabin width, 1-to-1 canonical row parity, codon-frame integrity, and SHA-256 manifest consistency. Note that `flung_clusters_gapped` applies only to the unified stack (`T10`) and is intentionally absent from anchored provenance files (`Table S4`).

## T06. VDPV Lineage Projection, Offline 12-Tree Phylogenetic Audit, and Replicate Grouping

> **Node:** `T06` (`computational`) | **Supports:** `M3` | **Requires:** `T02`, `T04`, `T05`, `C01` | **References:** `T09` | **Companion curation:** `C06`

### Lineage Scope and Projection (`vdpv_lineage_group`, `vdpv_lineage_group_status`)

`derive/lineage.py` projects `vdpv_lineage_group` and `vdpv_lineage_group_status` across canonical records:

- **In-scope population (`2,752` rows):** `virus_group == "poliovirus"`, `engineered_or_construct == FALSE`, and `poliovirus_classification` in the VDPV tiers (`cVDPV`, `iVDPV`, `VDPV`, `cVDPV-n`, `VDPV-n`). All other `21,553` canonical records receive `vdpv_lineage_group = ""` and `vdpv_lineage_group_status = "not_applicable"`.
- **Assignment paths:** (1) Direct active `vdpv_lineage_assignment` rows in `registry/decisions.tsv` (`2,494` records); (2) deterministic same-isolate sibling inheritance (`249` non-VP1 records sharing an unambiguous isolate with a directly assigned VP1/capsid record).
- **Status calculation:** After projecting all `2,743` assigned records (`99.67%`) against the `357` active groups in `registry/vdpv_lineage_groups.tsv`, each in-scope record receives `grouped` (`>=2` carved records in the group across all eligible classifications jointly; `2,523` rows), `singleton` (exactly `1` carved record in the group; `220` rows), or `unresolved` (blank `vdpv_lineage_group`; `9` rows).

### Offline 12-Tree Phylogenetic Reconciliation Audit

`scripts/reconcile_vdpv_lineages.py` validates lineage groupings offline against `scripts/vdpv_study_partitions.json` using Sabin-anchored alignments (`T09`) across 12 `IQ-TREE2` maximum-likelihood trees (4 genomic partitions per serotype: primary VP1, capsid/P1, near-complete/non-capsid, and full-genome/study-partitioned views):

| Parameter | Value / Rule |
|---|---|
| Substitution model & seed | `GTR+G4`; `DEFAULT_THREADS = 1` (binds `--seed 42` for deterministic single-thread search) |
| Search & support flags | `1,000` SH-aLRT replicates on all 12 trees; `--fast` on non-UFBoot trees; `-B 1000 -nstop 50` on PV1 primary VP1 and all PV3 trees |
| High-support clade criterion | `SH-aLRT >= 80` OR `UFBoot >= 90` |
| Reversion-gatekeeper masking | Mask known OPV attenuation-reversion VP1 codons prior to tree inference: PV1 `99, 106, 134`; PV2 `143`; PV3 `6, 54` |
| VP1/year compatibility veto | `_vp1_and_year_compatible` vetoes linkage only when pairwise VP1 overlap `>=50` nt AND pairwise nucleotide differences `>2` (incompatible isolates are never merged) |

Reconciliation verdicts (`registry/vdpv_lineage_reconciliation.tsv`, exported to `final/audit/vdpv_lineage_reconciliation.tsv.gz`, `Table S3`) record per-record `reconciliation_action` and flag technical replicates or plaque-purified clones via `specimen_replicate_group` (`581` records across `213` groups). Replicate flags ship exclusively in the audit reconciliation table so downstream studies can deduplicate without altering canonical row counts. `scripts/audit_note_claims.py` cross-checks curated lineage notes against primary-source claims (`C06`).

## C06. VDPV Emergence and Longitudinal Patient Lineage Curation and Note-Claim Auditing

> **Node:** `C06` (`curation`) | **Supports:** `M3` | **Requires:** `T06`, `C01` | **References:** none

### VDPV Lineage Catalog and Note-Claim Governance

Every active VDPV emergence or longitudinal immunodeficient-patient shedding lineage is cataloged in `registry/vdpv_lineage_groups.tsv` (`357` active groups) with canonical `lineage_group_id`, `serotype`, `lineage_class` (`cVDPV`, `iVDPV`, `aVDPV`/ambiguous), `country_iso3`, `first_year`, `last_year`, `key_evidence_references`, and curator notes. Per-record membership is recorded via `vdpv_lineage_assignment` rows in `registry/decisions.tsv` (`2,494` direct rows, plus `249` same-isolate non-VP1 siblings inherited by `T06`, yielding `2,743`/`2,752` [`99.67%`] resolved and `9` `unresolved`).

### Six-Step Operational VDPV Lineage Curation Protocol

1. **Evidence acquisition:** Identify all in-scope non-engineered VDPV records (`T06`), compile published outbreak/patient-series reports (PubMed/PMC, dissertations such as `Vollnberg2008_RKI`, WHO IHR reports such as `WHO2025_IHR43`), and run the offline 12-tree `IQ-TREE2` phylogenetic audit (`scripts/reconcile_vdpv_lineages.py`, `scripts/vdpv_study_partitions.json`).
2. **Record linkage:** Link each accession to its literature lineage and phylogenetic clade, enforcing the VP1/year compatibility veto (`>=50` nt overlap with `>2` nt differences vetoes merge) and distinguishing distinct patients/emergences from technical replicates or plaque-purified clones of the same specimen.
3. **Adjudication:** Confirm group membership (`confirm`), split polyphyletic groups (`split`), merge corroborated clades (`merge`), flag technical replicates/clones in `specimen_replicate_group` (`581` records across `213` groups), or leave ambiguous records `unresolved` (`9` rows) when neither literature nor high-support phylogeny (`SH-aLRT >= 80` or `UFBoot >= 90`) resolves placement.
4. **Recorded fields:** Update `registry/vdpv_lineage_groups.tsv` (catalog), `registry/decisions.tsv` (`vdpv_lineage_assignment`), and `registry/vdpv_lineage_reconciliation.tsv` (exported to `final/audit/vdpv_lineage_reconciliation.tsv.gz`).
5. **Validation:** Run `scripts/audit_note_claims.py` (archived in `docs/v6-note-claim-audit.tsv`) to verify every factual claim in lineage notes against primary sources and sequence data, then run `evgc build` and `evgc validate-contracts`.
6. **Review-register refresh:** Reconcile updated VDPV records in `registry/review_register.tsv.gz` (`C02`).

### Historical Case Studies

Release 6.0.0 completed the 12-tree phylogenetic reconciliation across all `2,752` eligible VDPV records (`Table S3`), audited every lineage note in `docs/v6-note-claim-audit.tsv`, and separated technical replicate/clone tracking (`specimen_replicate_group`) into `final/audit/vdpv_lineage_reconciliation.tsv.gz` so downstream phylodynamic analyses can deduplicate cleanly without mutating canonical counts.

## T10. Unified Insertion-Preserving Codon-Aware Alignment Stack (POLIO, NPEV, EV)

> **Node:** `T10` (`computational`) | **Supports:** `M4b` | **Requires:** `T07`, `T08` | **References:** none

### Insertion-Preserving Codon-Aware CDS Alignment

`align/codon.py`, `align/exemplars.py`, and `align/build.py` build the three insertion-preserving alignments (`POLIO_unified`: 10,089 × 7,530 nt; `NPEV_unified`: 14,216 × 8,643 nt; `EV_unified`: 24,305 × 8,214 nt) using `MAFFT 7.526` (`registry/toolchain.json`):

1. **Seed selection and clade exemplars:** Up to `2` long polyproteins (`seed_min_aa = 2,000` aa, `seed_per_type = 2`) per represented virus type seed the initial amino-acid alignment. For species/clades whose carved deposits are exclusively short amplicons (e.g., Rhinovirus A/B in a poliovirus-derived carve), `align/exemplars.py` injects curated full-length clade exemplars into the seed so short fragments anchor to homologous columns rather than distant species.
2. **MAFFT alignment passes:** The seed is aligned with default MAFFT parameters (`--anysymbol`), and all remaining coding rows are added via `--add` with `--op 4.5` (`pass1_gap_open = 4.5`) and `--ep 0.5` (`gap_extend = 0.5`; `--keeplength` is statically forbidden by `keeplength: Literal[False] = False` so insertions are never deleted). (Release 6.0.0 carries forward the verified `5.5.0` alignment bytes across all 24 files; future from-scratch `evgc alignment-build` runs route all CDS rows through the single unified `--add` pass.)
3. **Exemplar removal and codon back-translation:** Clade exemplars are stripped from the amino-acid alignment and exemplar-only columns are dropped (`drop_exemplar_only_columns`) before 1-to-3 back-translation to the original nucleotide codons (`orf_nt`), preserving whole-codon column boundaries (`cds_width_is_whole_codons == True`).
4. **Displaced ("flung") outlier-cluster masking:** Short terminal/internal residue clusters separated from a row's main aligned block by `>=200` gap codons (`fling_split_codons = 200`), representing `<=10%` of the row (`fling_max_share = 0.10`), and showing `<50%` amino-acid identity to column consensus (`fling_min_identity = 0.50`) are replaced with gaps (`119` codons gapped across `EV_unified`) and recorded per accession in `flung_clusters_gapped` (`*.provenance.json`); any newly emptied columns are dropped.

### Stitching and Artifact Outputs

`align/stitch.py` concatenates the `cmalign` 5'NCR block (`T08`), the codon-aligned CDS block, and the `cmalign` 3'NCR block (`block_widths` in `Table S4`), gap-padding any record lacking a coding or NCR span. `align/shape.py` audits column occupancy, gap distributions, and row parity before `export/alignment.py` writes `*_aln.fasta.gz`, `*.sto.gz`, `*.coverage.tsv.gz`, and `*.provenance.json`.

## T11. Typed Provenance, Cross-Column Invariants, Dictionaries, and Schema 4.0.0 Contract

> **Node:** `T11` (`computational`) | **Supports:** `M0` | **Requires:** `T03`, `C01`, `C02` | **References:** none

### Typed Field-Level Provenance (`projection_provenance.tsv.gz`)

Every projected column (`16` columns × `24,305` rows = `388,880` provenance records) is emitted via `derive/outcome.py` as a typed outcome rather than an untracked string:

- **Outcome states:** `assigned` (rule or ledger produced a value), `declined` (evidence ambiguous, malformed, or insufficient; value forced blank), or `not_applicable` (out of partition/scope; e.g., `poliovirus_classification` on NPEV).
- **Recorded provenance fields:** `accession`, `field_name`, `rule_id`, `rule_version`, `decision_id` (populated when an active ledger override applied), `outcome_status`, `source_field` (GenBank/canonical inputs consulted), and `evidence_basis` (rule branch identifier). Downstream analysts auditing circularity or data leakage filter on `source_field` and `evidence_basis` directly.

### Cross-Column Invariants (`validation/invariants.py`)

Before any release is written, `validation/invariants.py` enforces deterministic relational and semantic invariants across all canonical and audit tables:

1. **Key & row integrity:** Exact 1-to-1 accession/version parity across `sequence_metadata.tsv.gz`, `sequences.fasta.gz`, `record_disposition.tsv.gz` (carved subset), and `review_outcomes.tsv.gz`; zero duplicate keys; sorted lexicographic order.
2. **Partition & vocabulary closure:** Every non-blank value in a controlled column belongs to `final/dictionaries/controlled_vocabularies.tsv`; `poliovirus_classification` is blank for all `non_polio_enterovirus` rows; `sequence_scope == "not_applicable"` iff `virus_group == "non_polio_enterovirus"`; `vdpv_lineage_group` is non-blank only when `vdpv_lineage_group_status` is `grouped` or `singleton` and `engineered_or_construct == FALSE`.
3. **Date & provenance consistency:** `collection_date_precision == "NA"` iff `collection_date` is blank; `collection_date_range` is non-blank iff `collection_date_precision == "range"`; every `(accession, field_name)` cell in the 16 projected columns has exactly one row in `final/audit/projection_provenance.tsv.gz`.

### Dictionaries and Schema 4.0.0 Contract (`export/dictionaries.py`)

Four machine-readable dictionaries ship under `final/dictionaries/`:
- `canonical_data_dictionary.tsv`: all 28 columns with `nonempty_count` and build-measured `input_dependencies` (the immediate union of observed `source_field` values across all rows—measuring direct computational inputs rather than transitive scientific independence).
- `source_schema_dictionary.tsv` and `audit_data_dictionary.tsv`: normalized source and audit table schemas with `row_count`.
- `controlled_vocabularies.tsv`: closed enums and open-vocabulary definitions (neither `nonempty_count` nor `row_count`).

Schema compatibility is locked via `schema_sha256` (`509c0e1e5416d865eecec3620091afe1dd85580a5ed6cb7a7df0ec2f7b847904`).

## T12. Deterministic Build Execution, Input Sandboxing, and External-Anchor Verification

> **Node:** `T12` (`computational`) | **Supports:** `M0` | **Requires:** `T01`, `T11` | **References:** none

### Deterministic Build Execution and Input Sandboxing

`src/enterovirus_genbank_curated/build.py` executes the full metadata and audit build deterministically from pinned local inputs without network access. `sandbox.py` enforces strict input/output isolation:

- **Read-only input boundary:** The builder reads only authenticated raw GenBank flatfiles (`raw/raw_manifest.json`), versioned registry ledgers (`registry/decisions.tsv`, `registry/rules.json`, `registry/vdpv_lineage_groups.tsv`, `registry/vdpv_lineage_reconciliation.tsv`, `registry/review_register.tsv.gz`, `registry/toolchain.json`), and carried-forward or freshly built alignment artifacts; no build step may mutate `raw/` or `registry/`, and no LLM or external API is invoked at build time.
- **Byte-level determinism:** All TSV/JSON/FASTA outputs use fixed lexicographic row sorting, UTF-8 encoding, Unix `\n` line endings, sorted JSON keys, and deterministic gzip headers (`mtime = 0`), ensuring identical input bytes produce identical SHA-256 digests across platforms.

### Release Promotion, Inventory Digests, and External-Anchor Verification

`export/release.py` and `inventory.py` compute cryptographic provenance manifests for every promoted release:

- **`code_sha256` (`d4467fb7830ae5eba0bff61b315e0beac5dde9c0b667c2504c7e2986fa2c257d`):** SHA-256 over all Python source files under `src/**/*.py` (excluding tests and auxiliary scripts).
- **`schema_sha256` (`509c0e1e5416d865eecec3620091afe1dd85580a5ed6cb7a7df0ec2f7b847904`):** SHA-256 over the canonical schema and dictionary definitions.
- **`final/audit/release_file_manifest.tsv` (`inventory_sha256` `496e0b9f39efa6d5d9e09f05a956aba266639da5a082a77ccef8ce81a0718099`):** Per-file SHA-256 (`file_bytes`) and origin stamp (`built` vs. `carried@<commit>`) for every file under `final/`.
- **`final/audit/build_manifest.json`:** Release metadata (`6.0.0`, Schema `4.0.0`, `2026-12-16`), row counts, column coverage, and rule/decision tallies.

Release promotion runs through a two-stage gate (`scripts/stage_release.py` -> `scripts/install_release.py`): builds are staged outside `final/`, verified by `evgc validate-contracts` and `tests/test_release_integrity.py` against external-anchor expectations (including pinned `CITATION.cff` commit `47e1e92851401491c04513c580784c125c673e06` and git tag `v6.0.0` at `599b49cf558c934cb3b161b2300558b4fab01d78`), and installed atomically into `final/` only when all checks pass.

## T13. Browser Explorer Analytical Algorithms and Binary Raster Format

> **Node:** `T13` (`computational`) | **Supports:** `M6` | **Requires:** `T11` | **References:** `T09`, `T10`

### Static Precomputation and Coordinate Projection

The browser explorer (`site/pipeline/`) is a static, read-only web application whose data payloads are precomputed offline from Release 6.0.0 (`site/pipeline/contract.py`, `frame.py`, `reference.py`):

- **Panel alignment sources:** Poliovirus serotype panels (`PV1`, `PV2`, `PV3`) read directly from the Sabin-anchored per-serotype alignments (`PV1_unified`, `PV2_unified`, `PV3_unified`; `T09`). Non-polio (`NPEV`) and combined (`all`) panels read from `EV_unified` (`T10`, **not** `NPEV_unified`) and project columns onto Sabin 1 (`AY184219.1`) reference coordinates so every panel shares a uniform genomic axis.
- **Divergence profiles (`divergence.py`):** Computes per-record nucleotide and amino-acid divergence against the panel reference over comparable ungapped sites, adding deterministic accession-hashed visual jitter for scatter plots without altering underlying values.

### Pairwise Distances, Landmark MDS Embedding, and Trees

- **Pairwise distances (`distances.py`):** Evaluates Hamming/p-distance over unambiguous `A/C/G/T` shared sites, enforcing a minimum ungapped overlap of `50` nt (`30` nt in `3'NCR`, rounded up to whole codons for coding regions). Pairs below the overlap floor are marked missing (`NaN`).
- **Landmark MDS + Nyström projection (`embed.py`):** Selects up to `LANDMARK_CAP = 1,500` landmarks from a deterministic `CANDIDATE_POOL = 6,000` sequences stratified by coverage and diversity. Missing entries in the landmark distance matrix are filled with transform-specific landmark means prior to double-centering; classical multidimensional scaling clips negative eigenvalues to zero. Non-landmark sequences are projected out-of-sample via Nyström extension, flagging coordinates as confident when a sequence has valid distances to `>= 90%` of landmarks (`CONFIDENT_LANDMARK_FRACTION = 0.9`) or shares `>= 50%` overlap (`CONFIDENT_SHARED_FRACTION = 0.5`, capped at `CONFIDENT_SHARED_CAP = 300`).
- **Trees (`trees.py`):** Constructs Neighbor-Joining trees internally (`neighbor_join`) from pairwise distance matrices, clamps negative branch lengths to zero (`clamp_negative`), and roots either at a designated reference tip (`root_at_tip`) or by midpoint (`midpoint_root`).

### Binary Alignment Raster Format (`alignment.py`)

To render thousands of sequences smoothly in the browser, `alignment.py` packs each row's non-gap nucleotide span (`[first, last]`) into compact byte arrays (`_pack`, `_span_cells`) indexed by `row_offsets` alongside precomputed per-column nucleotide profiles (`column_profiles`), writing gzipped binary containers unpacked on demand client-side (`unpack_row`).

## C07. Historical Lineage (2015-2026) and Human-AI Collaborative Engineering Protocol

> **Node:** `C07` (`curation`) | **Supports:** `M7` | **Requires:** `C01`, `C02` | **References:** `T12`

### Historical Lineage (2015–2026)

This section explicitly separates **maintainer recollection** (`docs/methods/sources/origin.md`) from **contemporaneous 2026 repository evidence** (`docs/history.md`, git history, `registry/decisions.tsv`):

- **Pre-repository origin (2015–2017; maintainer recollection):** The project began in 2015 when Mike Famulare downloaded all poliovirus sequences then in GenBank and manually categorized them by serotype, strain classification (wild, `cVDPV`, `iVDPV`, Sabin-like), ascertainment route, and estimated year—focusing on type 1 and the population-genetic distinction between `cVDPV` and `iVDPV` mutation spectra. In 2017, at the Institute for Disease Modeling (IDM), Famulare presented preliminary directional `dN/dS` classification analyses for immunodeficient shedders to the Global Polio Eradication Initiative (GPEI) Cessation Risk Task Team (CRTT). The effort was subsequently paused because manual curation of incomplete GenBank records did not scale to the labor required.
- **2026 revival and scaling (contemporaneous repository evidence):** Renewed polio-program interest and the availability of agentic coding and literature-research LLMs enabled porting the 2015 curation principles into a deterministic, provenance-locked software pipeline covering all `25,727` GenBank records (`24,305` canonical enterovirus records in Release 6.0.0, documented in `docs/history.md` and git history).

### Human-AI Collaborative Engineering and Curation Protocol

All 2026 AI assistance operated under a strict **deterministic-artifact / human-sign-off** boundary:

1. **Division of labor:** LLM coding and research agents drafted modular Python derivation, alignment, and browser-pipeline code (`src/`, `site/`), triaged primary literature for ambiguous GenBank records, proposed structured `registry/decisions.tsv` and `registry/vdpv_lineage_groups.tsv` entries, and authored contract/regression tests.
2. **Zero build-time AI:** No LLM executes during `evgc build`, `evgc alignment-build`, or `scripts/build_methods_docs.py --build`, and no LLM writes directly into `final/`. Every shipped value derives deterministically from versioned Python rules (`code_sha256` `d4467fb7830ae5eba0bff61b315e0beac5dde9c0b667c2504c7e2986fa2c257d`) or explicit ledger entries carrying primary-source references (`157` formal works in `docs/methods/references.bib`).
3. **Verification and sign-off:** Every agent-proposed code change or curation batch passes automated contract tests (`evgc validate-contracts`, `pytest`), independent cross-model or script audits (e.g., `scripts/audit_note_claims.py`), and external-anchor release verification (`T12`) before human maintainer sign-off (`C02`).

## C08. Legacy Provenance Retirement and Cross-Release Transition Accounting

> **Node:** `C08` (`curation`) | **Supports:** `M7` | **Requires:** `C01` | **References:** `T12`

### Legacy Provenance Retirement

Early releases (v1.x–v3.x) inherited flat manual curation spreadsheets and pre-modular heuristics (`registry/legacy/README.md`). During the transition to Schema 4.0.0 (Releases 4.0.0–6.0.0), legacy artifacts were systematically retired into explicit, verifiable primitives without erasing audit history:

- **Unified decision ledger:** Separate legacy CSV override tables (`manual_review_overrides.csv`, `carve_exclusions_confirmed.csv`, `date_review_overrides.csv`, `isolate_linkage_manual_verified.csv`, etc.) were consolidated into `registry/decisions.tsv` (`C01`), preserving historical rows under `retired` (`210` rows) and `superseded` (`44` rows) statuses rather than deleting them.
- **Retirement of legacy alignment tier heuristics:** In Release 6.0.0, the legacy 2.4.1 `sequence_evidence.tsv.gz` backbone/addon heuristic was formally retired; alignment membership is governed solely by canonical `virus_group` and `virus_type`, and all coding rows enter the unified backbone tier (`T07`, `T10`).
- **Removal of implicit defaults:** Legacy implicit defaults (such as `default_stool` for poliovirus specimens and silent fallback from malformed `/collection_date` to isolate-identifier year heuristics) were replaced by explicit `declined` outcomes logged in `final/audit/projection_provenance.tsv.gz` (`T05`, `T11`).

### Cross-Release Transition Accounting

Every release promotion (`RELEASES.md`, `CHANGELOG.md`, `docs/reproducibility.md`) accounts for record-level and byte-level transitions relative to its predecessor:

- **Carried-forward vs. rebuilt artifacts:** `final/audit/release_file_manifest.tsv` tags every file under `final/` with its exact `origin` (`built` vs. `carried@<commit>`). Release 6.0.0 carries forward the verified `5.5.0` alignment bytes across all 24 alignment files while rebuilding canonical metadata, dictionaries, and audit tables cleanly from pinned inputs (`T12`).
- **Reproducibility across versions:** Downstream manuscripts pin `release_version` (`6.0.0`), `schema_version` (`4.0.0`), `dataset_commit` (`47e1e92851401491c04513c580784c125c673e06`), and `inventory_sha256` (`496e0b9f39efa6d5d9e09f05a956aba266639da5a082a77ccef8ce81a0718099`) so exact historical states remain retrievable via git tags (`v6.0.0` at `599b49cf558c934cb3b161b2300558b4fab01d78`).

## Reference Tables

### Table S1. Corpus Disposition, Enterovirus C Ascertainment, and Schema 4.0.0 Column Coverage

Snapshot: Release `6.0.0` (Schema `4.0.0`, commit `47e1e92`, NCBI GenBank query `2026-05-07`). Archive records: `25,727` (`16,838` explicitly labeled EV-C vs. `16,847` in retrospective NCBI search). Canonical records: `24,305` (`10,089` `vouched` poliovirus [`10,052` explicit EV-C, `37` without]; `14,216` `provisional` non-polio EV [`6,782` explicit EV-C, `7,434` outside EV-C/genus-only]; `16,834` canonical EV-C). Excluded: `1,422` (`1,246` non-Enterovirus, `176` ledger-excluded); capsid-AA rescued: `23`.

| Column | Class | Filled | Blank | Declined | Measured Immediate `input_dependencies` |
|---|---|---:|---:|---:|---|
| `accession` | `transported` | 24,305 | 0 | 0 | `record` |
| `version` | `transported` | 24,305 | 0 | 0 | `record` |
| `sequence_sha256` | `transported` | 24,305 | 0 | 0 | `sequence` |
| `sequence_length_nt` | `transported` | 24,305 | 0 | 0 | `sequence` |
| `sequence_scope` | `projected` | 24,305 | 0 | 0 | `derived;record` |
| `ncbi_taxid` | `transported` | 24,305 | 0 | 0 | `record` |
| `organism_name` | `transported` | 24,305 | 0 | 0 | `record` |
| `virus_group` | `projected` | 24,305 | 0 | 0 | `derived;ledger;record;sequence_evidence` |
| `virus_type` | `projected` | 22,840 | 1,465 | 1,465 | `ledger;record;sequence_evidence` |
| `poliovirus_classification` | `projected` | 9,628 | 14,677 | 461 | `derived;ledger;qualifier;record;sequence_evidence` |
| `curation_status` | `projected` | 24,305 | 0 | 0 | `review_register` |
| `isolate_name` | `transported` | 17,222 | 7,083 | 0 | `qualifier` |
| `strain_name` | `transported` | 7,944 | 16,361 | 0 | `qualifier` |
| `host_name` | `transported` | 17,460 | 6,845 | 0 | `qualifier` |
| `sample_origin` | `projected` | 19,336 | 4,969 | 4,969 | `derived;ledger;qualifier;record` |
| `surveillance_stream` | `projected` | 5,949 | 18,356 | 18,356 | `derived;ledger;qualifier` |
| `specimen_type` | `projected` | 11,688 | 12,617 | 12,617 | `ledger;qualifier` |
| `collection_date` | `projected` | 21,411 | 2,894 | 0 | `identifier;ledger;qualifier` |
| `collection_date_precision` | `projected` | 24,305 | 0 | 0 | `identifier;ledger;qualifier` |
| `collection_year_earliest` | `projected` | 121 | 24,184 | 0 | `ledger;qualifier` |
| `collection_year_latest` | `projected` | 121 | 24,184 | 0 | `ledger;qualifier` |
| `country` | `transported` | 22,253 | 2,052 | 0 | `qualifier` |
| `admin1` | `transported` | 5,266 | 19,039 | 0 | `qualifier` |
| `locality` | `projected` | 1,033 | 23,272 | 0 | `qualifier` |
| `engineered_or_construct` | `projected` | 24,305 | 0 | 0 | `ledger;record` |
| `biosample_accession` | `transported` | 88 | 24,217 | 0 | `record` |
| `vdpv_lineage_group` | `projected` | 2,743 | 21,562 | 9 | `derived;ledger;qualifier` |
| `vdpv_lineage_group_status` | `projected` | 24,305 | 0 | 0 | `derived` |


### Table S2. Active Rule Catalog, Decision Ledger, and Review Register Summary

Active deterministic rules: `17`. Decision ledger (`registry/decisions.tsv`): `7,904` rows (`7,650` active, `210` retired, `44` superseded; `10,414` decision applications; `17,056` source links; `11,399` citation pairs). Review register (`registry/review_register.tsv.gz`): `10,089` `vouched`, `14,216` `provisional` (all `unchanged` in `6.0.0`).

| Rule ID | Version | Target Field | Implementation |
|---|---|---|---|
| `R-PARTITION-1` | `2.4.1` | `virus_group` | `derive.partition.virus_group` |
| `R-REVIEW-1` | `1.0.0` | `curation_status` | `derive.partition.curation_status` |
| `R-EXCLUDE-1` | `2.4.1` | `canonical inclusion` | `derive.carve.canonical_inclusion` |
| `R-MEMBERSHIP-AA-1` | `2.4.1` | `poliovirus_membership_aa_band` | `derive.evidence.poliovirus_membership` |
| `R-DATE-PRECISION-2` | `1.3.0` | `collection_date_precision` | `derive.dates.collection_date_precision` |
| `R-DATE-2` | `1.2.0` | `collection_date` | `derive.dates.collection_date` |
| `R-GEO-LOCALITY-2` | `1.0.0` | `locality` | `derive.geo.locality` |
| `R-SPECIMEN-2` | `1.0.0` | `specimen_type` | `derive.epi.specimen_type` |
| `R-ORIGIN-2` | `1.0.0` | `sample_origin` | `derive.epi.sample_origin` |
| `R-SURVEILLANCE-2` | `1.0.0` | `surveillance_stream` | `derive.epi.surveillance_stream` |
| `R-DATE-RANGE-2` | `1.1.0` | `collection_year_earliest` | `derive.dates.collection_year_bounds` |
| `R-CONSTRUCT-2` | `1.0.0` | `engineered_or_construct` | `derive.engineered.engineered_or_construct` |
| `R-TYPE-2` | `1.1.0` | `virus_type` | `derive.typing.virus_type` |
| `R-CLASS-2` | `1.1.0` | `poliovirus_classification` | `derive.classification.poliovirus_classification` |
| `R-SCOPE-2` | `1.0.0` | `sequence_scope` | `derive.scope.sequence_scope_v2` |
| `R-LINEAGE-1` | `1.0.0` | `vdpv_lineage_group` | `derive.lineage.vdpv_lineage_group` |
| `R-LINEAGE-STATUS-1` | `1.0.0` | `vdpv_lineage_group_status` | `derive.lineage.vdpv_lineage_group_status` |

| Decision Application Outcome | Count |
|---|---:|
| `applied_changed` | 4,679 |
| `applied_exclusion` | 176 |
| `applied_filled_unresolved` | 4,548 |
| `applied_unchanged` | 620 |
| `no_canonical_field` | 123 |
| `not_in_force_retired` | 210 |
| `not_in_force_superseded` | 46 |
| `subject_outside_carve` | 12 |


### Table S3. Poliovirus Classification, VDPV 12-Tree Reconciliation, and Replicate Hygiene

VP1-first / P1-capsid fallback divergence thresholds vs. Sabin 1-3 (`AY184219.1`, `AY184220.1`, `AY184221.1`): Sabin-like `<1.0%` (PV1/PV3) and `<0.6%` (PV2); wild `>=15.0%`. Offline VDPV reconciliation (`IQ-TREE2`, `GTR+G4`, `DEFAULT_THREADS=1`, seed `42`, `1,000` SH-aLRT, `--fast` on non-UFBoot trees, `-B 1000 -nstop 50` on PV1 primary VP1 and all PV3 trees; high support `SH-aLRT >= 80 OR UFBoot >= 90`; gatekeeper VP1 codons PV1 `99, 106, 134`, PV2 `143`, PV3 `6, 54`): `2,743`/`2,752` (`99.67%`) assigned across `357` active groups (`2,523` `grouped`, `220` `singleton`, `9` `unresolved`; `2,494` direct + `249` same-isolate non-VP1 siblings). Replicate/clone hygiene (`vdpv_lineage_reconciliation.tsv.gz`): `581` records across `213` groups.

| Poliovirus Classification (`virus_group=poliovirus`) | Rows |
|---|---:|
| `Sabin-like` | 3,822 |
| `wild` | 2,926 |
| `cVDPV` | 1,972 |
| `VDPV` | 465 |
| `(blank / declined)` | 461 |
| `iVDPV` | 289 |
| `engineered/lab` | 35 |
| `Sabin` | 30 |
| `nOPV-L` | 28 |
| `cVDPV-n` | 25 |
| `defective-interfering particle` | 14 |
| `vaccine` | 10 |
| `chimera` | 4 |
| `nOPV` | 4 |
| `VDPV-n` | 2 |
| `recombinant/lab` | 1 |
| `reference/lab` | 1 |

| VDPV Reconciliation Action | Rows |
|---|---:|
| `concordant_monophyletic` | 1,042 |
| `concordant_via_p1_recombination` | 546 |
| `concordant_low_support_or_sensitivity_caveat` | 402 |
| `singleton_vp1` | 274 |
| `concordant_gpln_split` | 248 |
| `epidemiology_overrides_vp1_topology` | 221 |
| `merged_intrahost_multilineage` | 9 |
| `unresolved_non_vp1_3d_recombination_risk` | 5 |
| `unresolved_non_vp1_unlinked` | 3 |
| `literature_only_non_vp1` | 1 |
| `unresolved_deposit_anomaly` | 1 |


### Table S4. Reference Multiple-Sequence Alignments, NCR Acceptance Windows, and Pinned Toolchain

Pinned native tools (`registry/toolchain.json`): `MAFFT 7.526` and `Infernal 1.1.5` (`cmalign`, `--threads 8`). Release `6.0.0` carries forward the verified `5.5.0` alignment bytes (24 files); future from-scratch `evgc alignment-build` runs route all CDS rows through the unified `--add` pass.

| Artifact | Stack | Rows | Width (nt) | Blocks (5'NCR / CDS / 3'NCR) | 5'NCR Window | 3'NCR Window | `unsequenced_nt` | `flung_codons` |
|---|---|---:|---:|---|---|---|---:|---|
| `PV1_unified` | `anchored` | 4,425 | 7,441 | 742 / 6,630 / 69 | 50-1000 | 20-150 | 0 | not_applicable |
| `PV2_unified` | `anchored` | 3,936 | 7,439 | 747 / 6,624 / 68 | 50-1000 | 20-150 | 159 | not_applicable |
| `PV3_unified` | `anchored` | 1,684 | 7,432 | 742 / 6,621 / 69 | 50-1000 | 20-150 | 0 | not_applicable |
| `POLIO_unified` | `unified` | 10,089 | 7,530 | 746 / 6,714 / 70 | 50-1000 | 20-150 | 159 | 7 |
| `NPEV_unified` | `unified` | 14,216 | 8,643 | 738 / 7,818 / 87 | >=50 (no cap) | >=20 (no cap) | 39,369 | 96 |
| `EV_unified` | `unified` | 24,305 | 8,214 | 738 / 7,389 / 87 | 50-1000 | 20-350 | 39,528 | 119 |
