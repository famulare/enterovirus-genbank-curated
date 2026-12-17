# Supplemental Methods (`enterovirus-genbank-curated` v6.0.0)

> Reproduced/adapted from the CC0-1.0 reference methods documentation of `enterovirus-genbank-curated` v6.0.0 (Schema 4.0.0, commit `47e1e92851401491c04513c580784c125c673e06`).
> *Requested:* `M0`, `M1`, `M2`, `M3`, `M4a`, `M4b`, `M5`, `M6`, `M7` | *Closure:* `full` | *Nodes (21):* `T01`, `C01`, `C02`, `T02`, `T03`, `C03`, `T04`, `C04`, `T05`, `C05`, `T07`, `T08`, `T09`, `T06`, `C06`, `T10`, `T11`, `T12`, `T13`, `C07`, `C08`

## T01. GenBank Acquisition, Archive Authentication, and Relational Normalization

> **Node:** `T01` (`computational`) | **Supports:** `M0` | **Requires:** none | **References:** none

### Acquisition and Archive Authentication

Source records were retrieved from the NCBI GenBank Nucleotide database on `2026-05-07`. The submitted user query targeted poliovirus organism and free-text terms; NCBI's query translation expanded the search to include *Enterovirus C* (both forms are preserved in `raw/genbank_query.md`), returning 25,727 records (`16,838` carrying an explicit *Enterovirus C* label in `record_taxonomy.tsv.gz` or `records.tsv.gz`). Raw GenBank flatfiles (`raw/sequence.gb.zip`) are immutable inputs authenticated before every build against SHA-256 checksums in `raw/raw_manifest.json`. No network access occurs after snapshot capture.

### Relational Normalization

`src/enterovirus_genbank_curated/genbank/parse.py` and `export/source.py` (`evgc build-source`) parse each flatfile entry deterministically into 12 normalized TSV tables under `final/source/normalized_tsv/` with explicit parent-child join keys:

| Table | Primary / Join Key | Key Columns |
|---|---|---|
| `records.tsv.gz` | `record_id` (`accession.version`) | `record_ordinal`, `accession`, `version`, `locus_name`, `definition`, `organism_name`, `ncbi_taxid`, `molecule_type`, `topology`, `division`, `record_date`, `sequence_length_nt`, `sequence_sha256` |
| `record_taxonomy.tsv.gz` | `record_id` | `lineage_ordinal`, `taxon_name` |
| `record_accessions.tsv.gz` | `record_id` | `accession_ordinal`, `accession`, `accession_role` |
| `record_keywords.tsv.gz` | `record_id` | `keyword_ordinal`, `keyword` |
| `record_xrefs.tsv.gz` | `record_id` | `xref_ordinal`, `database_name`, `identifier` |
| `features.tsv.gz` | `feature_id` (joins `record_id`) | `feature_ordinal`, `feature_key`, `location_parsed`, `location_operator` |
| `feature_location_parts.tsv.gz` | `feature_id` | `part_ordinal`, `start_1based`, `end_1based_inclusive`, `strand`, `start_position_class`, `end_position_class`, `remote_accession` |
| `feature_qualifiers.tsv.gz` | `feature_id` | `qualifier_ordinal`, `qualifier_name`, `value_ordinal`, `qualifier_value` |
| `references.tsv.gz` | `reference_id` (joins `record_id`) | `reference_ordinal`, `title`, `journal_raw`, `authors_raw`, `pubmed_id`, `medline_id`, `consortium`, `reference_location`, `remark` |
| `reference_authors.tsv.gz` | `reference_id` | `author_ordinal`, `author_raw` |
| `comments.tsv.gz` | `comment_id` (joins `record_id`) | `comment_ordinal`, `comment_type`, `comment_text` |
| `structured_comment_fields.tsv.gz` | `comment_id` | `field_ordinal`, `field_name`, `field_value` |

All normalized tables are sorted deterministically and hashed into `final/audit/release_file_manifest.tsv`. Nucleotide sequences are uppercased, stripped of whitespace, and verified against `sequence_length_nt` and `sequence_sha256`.

## C01. Decision Ledger Contract, Rule Catalog Governance, and Queue Triage

> **Node:** `C01` (`curation`) | **Supports:** `M0` | **Requires:** none | **References:** none

### Decision Ledger Contract and Rule Catalog

All human-adjudicated overrides and exclusions live in a single append-audited table, `registry/decisions.tsv` (`7,904` rows: `7,650` active, `210` retired, `44` superseded), governed alongside `17` deterministic rules in `registry/rules.json` (`Table S2`). The ledger header is `decision_id`, `decision_type` (11 controlled types in `controlled_vocabularies.tsv`), `subject_key`, `accession`, `field_name`, `new_value`, `reason`, `evidence_reference`, `confirmed_by`, `source_artifact`, `status`, `effective_from`, `effective_through`, and `notes`.

`curate/apply.py` applies active ledger rows during `evgc build-metadata`, producing `final/audit/decision_applications.tsv.gz` (`10,414` application rows, including `no_canonical_field` and `subject_outside_carve` outcomes where a decision does not alter a canonical cell), `final/audit/decision_index.tsv.gz`, and `final/audit/decision_sources.tsv.gz` (`17,056` source links; `11,399` citation pairs). Separate decision counts from application counts: `value_without_decision` is computed as a **whole-ledger-withheld counterfactual** (running all rules with the entire decision ledger withheld, not a per-row leave-one-out), allowing curators to audit aggregate rule-vs-ledger divergence.

### Operational Curation Instructions

Follow these six steps when adding or updating a curation decision:

1. **Acquire evidence:** Inspect deterministic triage queues from `curate/queue.py` (`273` queue groups covering `24,736` selected declined cells; review drift is tracked separately via `C02`), along with raw GenBank features, linked publications (`references.tsv.gz`), and external primary literature.
2. **Link records:** Match external evidence to exact `accession` and `version` rows by isolate name, strain designation, collection date, country, and nucleotide/VP1 corroboration (`T02`); reject unverified name collisions.
3. **Adjudicate:** Decide whether a recurring pattern belongs in a general deterministic rule (`registry/rules.json`) or a record-specific row in `registry/decisions.tsv`. Leave ambiguous cases declined when primary evidence is insufficient.
4. **Record fields:** Append an `active` row to `registry/decisions.tsv` with explicit `decision_type`, `new_value`, concise `reason`, and verifiable `evidence_reference`; transition replaced entries to `superseded` or `retired` without deleting them.
5. **Validate ledger and candidate build:** Run `evgc validate-ledger registry/decisions.tsv` and `evgc validate-contracts --skip-baseline-verification`, then follow the scratch-build and review-register workflow in `C02` (and `registry/README.md`) to inspect `<scratch>/audit/decision_applications.tsv.gz` and confirm every active row has an explained outcome.
6. **Refresh review register, commit inputs, and stage release:** Follow `C02` for explicit sign-off flags (`--dry-run` preview plus `--vouch` / `--vouch-file` / `--vouch-changed` as appropriate; omitting vouch flags registers changed vouched records as `provisional`), commit `registry/` before staging, and promote via `scripts/stage_release.py` and `scripts/install_release.py` (`T12`).

## C02. Review Register and Batch-to-Record Sign-Off Governance

> **Node:** `C02` (`curation`) | **Supports:** `M0` | **Requires:** `C01` | **References:** none

### Batch-to-Record Sign-Off Contract

`registry/review_register.tsv.gz` tracks curation coverage across releases (`export/review.py` -> `final/audit/review_outcomes.tsv.gz`). Lookup keys on `accession` and checks both `version` and an input digest against the committed register, emitting four outcomes: `unchanged`, `new`, `version_changed`, and `inputs_changed` (record removals are handled during register refresh). In Release 6.0.0, all `24,305` canonical rows carry `reviewed_release = 6.0.0` and outcome `unchanged` against the committed register—confirming agreement with the committed register rather than proving unchanged values since `5.5.0` or individual human inspection of every cell.

`vouched` (`10,089` poliovirus rows) indicates **batch-level curation coverage**: the record belongs to the poliovirus partition whose rules, conflict queues, and targeted audits were signed off by the maintainer, not a guarantee that every individual metadata cell of that record was manually verified against primary literature. `provisional` (`14,216` non-polio rows) indicates that the comparator partition has not had the systematic batch review applied to poliovirus, even though targeted overrides exist (`1,378` partition decisions, `25` typing outcomes including `21` declines, plus single overrides on origin, stream, and construct status).

### Operational Review-Register Instructions

Follow the authoritative curator workflow in `registry/README.md` when refreshing review status before a release (all intermediate inspection uses candidate outputs in `<scratch>`, distinct from shipped `final/`):

1. **Acquire candidate diffs:** Run `evgc build-metadata --output <scratch> --guard-inputs --allow-review-downgrade` whenever previously vouched inputs may have changed (without `--allow-review-downgrade`, a build stops before writing `review_outcomes.tsv.gz`), then inspect `<scratch>/audit/review_outcomes.tsv.gz` for `new`, `version_changed`, or `inputs_changed` rows.
2. **Link causes:** Join changed accessions against `<scratch>/audit/projection_provenance.tsv.gz` (`winning_rule_id`, `evidence_basis`) and `<scratch>/audit/decision_applications.tsv.gz` to identify the triggering rule or ledger edit.
3. **Adjudicate batches:** Review every `new` or changed poliovirus batch and any cross-partition movement between `poliovirus` and `non_polio_enterovirus`; open corrective rule or ledger entries for unintended drift.
4. **Preview and record sign-off:** Preview the **intended** sign-off selections with `evgc refresh-review-register --outcomes <scratch>/audit/review_outcomes.tsv.gz --dry-run` together with explicit vouch flags (`--vouch`, `--vouch-file`, or `--vouch-changed`; running without a vouch flag registers changed vouched records as `provisional`, and an ordinary build will then pass with those records provisional). Pass `--allow-removals` only for intentional exclusions, then rerun without `--dry-run` to update `registry/review_register.tsv.gz`.
5. **Confirm unflagged build and commit `registry/` before staging:** Verify an unflagged `evgc build-metadata --output <scratch> --guard-inputs` succeeds without `--allow-review-downgrade`, then commit the updated `registry/` files (`decisions.tsv`, `rules.json`, `review_register.tsv.gz`) **before** staging (`scripts/stage_release.py` rejects a dirty `registry/`).
6. **Stage, install, and validate release:** Stage and install via `scripts/stage_release.py` and `scripts/install_release.py` (`T12`); run `evgc validate-contracts` once the installed `final/` release and updated manifest are committed to `HEAD`.

## T02. Sabin Reference Coordinate Frame and Ungapped k-mer Sequence Evidence Engine

> **Node:** `T02` (`computational`) | **Supports:** transitive prerequisite | **Requires:** `T01` | **References:** none

### Sabin Reference Coordinate Frame

`derive/regions.py` defines the fixed reference coordinate system from Sabin 1 (`AY184219.1`, 7,441 nt), Sabin 2 (`AY184220.1`, 7,439 nt), and Sabin 3 (`AY184221.1`, 7,432 nt). Each genome is partitioned into 13 non-overlapping intervals—two untranslated regions labeled `5UTR` and `3UTR` and 11 mature peptides (`VP4`, `VP2`, `VP3`, `VP1`, `2A`, `2B`, `2C`, `3A`, `3B`, `3C`, `3D`, with `3D` absorbing the terminal stop codon)—yielding 39 coordinate rows in `final/alignments/reference_region_coordinates.tsv`.

### Ungapped k-mer Sequence Evidence Engine

To measure Sabin divergence without circular dependence on multiple-sequence alignments, `derive/evidence.py` compares each query sequence (forward and reverse-complement orientations) against a selected Sabin reference (determined by organism serotype or capsid homology; absent when no serotype can be selected) using an ungapped diagonal seed-and-extend matcher:

| Parameter | Constant | Value | Role |
|---|---|---:|---|
| Seed length | `SEED` | `12` nt | Exact ungapped k-mer match to selected Sabin reference |
| Diagonal support floor | `MIN_DIAGONAL_ANCHORS` | `5` anchors | Minimum collinear seeds on a dominant diagonal to accept placement |
| Minimum VP1 overlap | `MIN_VP1_NT` | `50` nt | Floor of unambiguous `A/C/G/T` bases for VP1 divergence |
| Minimum P1 capsid overlap | `MIN_CAPSID_NT` | `50` nt | Floor for P1-capsid fallback when VP1 `<50` nt |
| Implausible divergence ceiling | `IMPLAUSIBLE_DIVERGENCE_PCT` | `> 40.0%` | Strict greater-than cutoff; above ceiling, placement is rejected |
| Homogeneity chunk width | `CAPSID_HOMOGENEITY_CHUNK_NT` | `150` nt | Non-overlapping sub-windows for localized-artifact screening |
| Minimum chunk length | `MIN_HOMOGENEITY_CHUNK_NT` | `30` nt | Minimum unambiguous bases per chunk |
| Minimum chunks required | `MIN_HOMOGENEITY_CHUNKS` | `2` chunks | Fewer than two qualifying chunks declines the homogeneity check |
| Maximum chunk deviation | `MAX_CAPSID_CHUNK_DEVIATION_PCT` | `15.0%` | Every qualifying chunk must lie within `15.0%` of the whole window's divergence rate |
| VP1 homogeneity bypass floor | `VP1_HOMOGENEITY_FLOOR_NT` | `300` nt | VP1 spans `>=300` nt bypass `_capsid_homogeneous` |

Nucleotide divergence is computed over unambiguous `A/C/G/T` sites, rounded to 3 decimal places, and compared against thresholds using exact `Decimal` arithmetic. All per-record measurements are exported to `final/audit/classification_divergence.tsv.gz`.

## T03. Canonical Inclusion (Carve), Partitioning, and Transported Columns

> **Node:** `T03` (`computational`) | **Supports:** `M0` | **Requires:** `T01`, `T02`, `C01` | **References:** none

### Canonical Inclusion (Carve) and Membership Rescue

Starting from 25,727 normalized GenBank records (`T01`), `derive/partition.py` evaluates Enterovirus membership and active ledger exclusions (`C01`) to produce `final/audit/record_disposition.tsv.gz`:

1. **Taxonomic inclusion:** Records whose NCBI lineage (`record_taxonomy.tsv.gz`) includes genus *Enterovirus* (or whose `organism_name` names an *Enterovirus* / *Poliovirus* taxon) enter the candidate enterovirus pool.
2. **Membership rescue:** 23 records lacking an *Enterovirus* taxonomic label are retained inside the 24,305 canonical set via `final/audit/membership_rescue.tsv`: 14 via `byte_identical_to_a_carved_enterovirus_record` and 9 via `capsid_aa_distance_below_rescue_threshold`.
3. **Exclusions:** 1,246 non-Enterovirus records (out-of-genus hits pulled by free-text `"polio"` query terms) and 176 ledger-excluded records (172 `membership_exclusion` and 4 `carve_exclusion` in `registry/decisions.tsv`) are removed from the canonical corpus (`1,422` total excluded), leaving 24,305 canonical records. Ledger exclusions remove records from the corpus entirely, distinct from `membership_confirmation_not_polio` decisions that retain a record in the non-polio enterovirus partition.

### Partitioning and Review-Status Assignment

Canonical records split into two disjoint `virus_group` partitions (`derive/partition.py`):

- **`poliovirus` (10,089 rows, `curation_status = vouched`):** Evaluated in strict precedence order: (1) explicit partition decision (`curated_partition`: `24` rows); (2) entailed by a curated poliovirus classification decision (`entailed_by_classification_decision`: `2,662` rows); (3) NCBI `organism_name` (`7,268` rows); (4) capsid amino-acid membership band fallback for uninformative organism names (`135` rows). The definition line can inform typing elsewhere (`T04`) but is absent from partition membership. For `2,662` records, the curators' classification also established that the record belonged in the poliovirus set; membership provides no independent corroboration of those classifications (`T11`). Across the `10,089` poliovirus rows, `10,052` carry an explicit *Enterovirus C* label in GenBank and `37` do not.
- **`non_polio_enterovirus` (14,216 rows, `curation_status = provisional`):** All remaining canonical enterovirus records (`6,782` explicitly labeled *Enterovirus C*; `7,434` outside EV-C or genus-only), including records assigned to non-polio enterovirus by `membership_confirmation_not_polio`.

### Transported vs. Projected Schema Columns

`derive/metadata.py` writes the 28-column `final/canonical/sequence_metadata.tsv.gz` table (`Table S1`): 12 **transported** columns drawn directly from source tables or light parsing (e.g., `country` and `admin1` split from `/geo_loc_name`): `accession`, `version`, `sequence_sha256`, `sequence_length_nt`, `ncbi_taxid`, `organism_name`, `isolate_name`, `strain_name`, `host_name`, `country`, `admin1`, `biosample_accession`; and 16 **projected** columns derived by versioned rules and decision-ledger overrides (`T04`, `T05`, `T06`, `T11`). Canonical sequences ship in matching order in `final/canonical/sequences.fasta.gz`.

## C03. Corpus Scope Definition, EV-C Ascertainment Audit, and Membership Curation

> **Node:** `C03` (`curation`) | **Supports:** `M0`, `M5` | **Requires:** `T01`, `T02`, `C01` | **References:** none

### Scope Origin and EV-C Ascertainment

The 2026-05-07 GenBank search was submitted for poliovirus; NCBI's query translation expanded the search to include *Enterovirus C* (`raw/genbank_query.md`, `docs/history.md`), and the curators retained the resulting non-polio enteroviruses as a comparator partition. Exact *Enterovirus C* ascertainment (`record_taxonomy.tsv.gz` `taxon_name` or `records.tsv.gz` `organism_name` in `{"Enterovirus C", "Enterovirus coxsackiepol"}`, excluding *Rhinovirus C* `"Enterovirus cerhino"`) yields `16,838` labeled EV-C records in the `25,727`-record archive and `16,834` canonical EV-C records (`10,052` poliovirus + `6,782` non-polio), compared with `16,847` records returned by a retrospective NCBI Nucleotide EV-C search. The counts are similar; the overlap in accessions remains unverified. An additional `37` poliovirus records lack an explicit EV-C label in GenBank, and `7,434` non-polio records lie outside EV-C or are genus-only (`Table S1`). Coverage outside EV-C is incomplete by construction, and GenBank is not a surveillance denominator.

### Operational Membership Curation Instructions

Follow these six steps when auditing corpus inclusion and partition boundaries:

1. **Acquire evidence:** Screen archive records for non-Enterovirus taxonomy hits (`1,246` excluded automatically), rescued records lacking an *Enterovirus* label (`23` in `final/audit/membership_rescue.tsv`: `14` byte-identical to a carved enterovirus and `9` below the capsid-AA distance threshold, all already inside the `24,305` retained rows), and records whose organism/definition conflicts with sequence evidence (`T02`).
2. **Link records:** Inspect GenBank features, linked publications (`references.tsv.gz`), and capsid homology profiles to distinguish polioviruses, non-polio enteroviruses, and non-viral constructs or contaminants.
3. **Adjudicate:** Exclude non-viral contaminants/vectors from the corpus (`membership_exclusion`: `172` active; `carve_exclusion`: `4` active; `176` total), confirm mislabeled polioviruses (`membership_confirmation_polio` / `polio_recovery_confirmation`), or retain confirmed non-polio records in the comparator partition (`membership_confirmation_not_polio`).
4. **Record fields:** Append rows to `registry/decisions.tsv` (`C01`) documenting `decision_type`, `new_value`, `reason`, and `evidence_reference`.
5. **Validate candidate:** Follow the scratch-build sequence in `C02` (`registry/README.md`) and verify `<scratch>/audit/record_disposition.tsv.gz`, `<scratch>/audit/membership_rescue.tsv`, and partition totals (`10,089` poliovirus + `14,216` non-polio = `24,305` canonical).
6. **Refresh review register and stage:** Complete explicit sign-off, commit `registry/`, and stage per `C02`.

### Historical Case Studies

Across Releases 5.0.0–5.4.0, membership audits excluded three non-enterovirus `FV5370xx` patent deposits, moved `M30213` and `M30219` into `poliovirus` (5.3.0), and retired 14 placeholder `confirmed_serotype = unknown` CAVA patent overrides while restoring 324 poliovirus serotypes via capsid-AA homology (5.4.0).

## T04. Enterovirus Typing, Poliovirus Classification, Isolate Linkage, and Construct Rules

> **Node:** `T04` (`computational`) | **Supports:** `M1`, `M5` | **Requires:** `T02`, `T03`, `C01` | **References:** none | **Companion curation:** `C04`

### Enterovirus Typing (`virus_type`)

`derive/typing.py` normalizes enterovirus types into an open canonical nomenclature (`PV1`–`PV3`, `CVA`/`CVB`, `E`, `EV-`, `RV-`). Typing follows: (1) active `registry/decisions.tsv` override; (2) NCBI `organism_name` or depositor `definition` parse (a name can supply `virus_type` on its own without requiring sequence corroboration); (3) capsid amino-acid serotype evidence (`T02`) for poliovirus records lacking a typed name. Unresolvable records decline (`44` poliovirus and `1,421` non-polio records blank; `1,465` total).

### Poliovirus Classification (`poliovirus_classification`)

`derive/classification.py` implements repository-defined classification rules (informed by, rather than strictly prescribed by, GPLN thresholds) for `virus_group == "poliovirus"` (blank for non-polio records) in strict precedence order:

| Precedence | Branch | Condition / Rule | Outcome |
|---:|---|---|---|
| 1 | Ledger override | Active curated classification override in `registry/decisions.tsv` | Curated tier (`manual_override=TRUE`) |
| 2 | Named wild reference | `/strain` or `/isolate` matches declared `wild_reference_strains` | `wild` (`20` rows) |
| 3 | Serotype gate | Requires usable serotype from `organism_name` or sequence evidence | Blank classification, `unresolved` evidence basis if absent |
| 4 | Text fallback (no measurement) | When VP1/P1 divergence is absent, parses deposit text and deposited `references.tsv.gz` titles | Emits only `wild` (`504`), `VDPV` (`47`), or `Sabin-like` (`16`); `567` total; otherwise declines |
| 5 | Sequence divergence (`T02`) | Exact `Decimal` comparison on VP1 (or P1 fallback): `<1.0%` (PV1/PV3) or `<0.6%` (PV2) vs. `>=15.0%` | `<` ceiling: `cVDPV`/`iVDPV` if attested (`ATTESTED_OVER_SABIN_LIKE`, `22` rows), else `Sabin-like`. `>=15.0%`: `wild`. Intermediate band: refined to `cVDPV`/`iVDPV` by record text (`247` rows), otherwise emits broad `VDPV` (`395` rows) |
| 6 | Automatic isolate linkage | `derive/isolate_linkage.py` propagates an unambiguous non-generic isolate/strain classification to unmeasured siblings | `isolate_linked_inference` (`188` rows; distinct from `249` lineage inferences and from explicit `isolate_linkage_approval` overrides) |

Distinct from the `395` unrefined `VDPV` calls, `461` poliovirus records are declined (`final_value = ""`).

### Engineered Constructs (`engineered_or_construct`)

`derive/engineered.py` evaluates construct status across all `24,305` canonical records in order: (1) active curated ledger adjudication; (2) an `ADJUDICATION_OPEN` fallback branch (`LY501105`, `LZ216100`) that declines if no ledger ruling exists (superseded in Release 6.0.0 by active ledger rulings shipping both records as `FALSE` with `curated_adjudication`, leaving zero blank construct flags); (3) structural signal (`division == "SYN"` or `organism_name == "synthetic construct"`), promoted across byte-identical sequence deposits. No patent-division (`PAT`) shortcut is used (that legacy heuristic was retired; see `docs/history.md`). Across Release 6.0.0, `46` records ship `TRUE` (`41` poliovirus, `5` non-polio); `FALSE` can reflect either an explicit curator ruling or absence of a positive construct signal and does not alone establish natural infection.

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
5. **Validate candidate:** Run `evgc validate-ledger registry/decisions.tsv`, then follow the scratch-build sequence in `C02` (`registry/README.md`) and inspect `<scratch>/audit/classification_divergence.tsv.gz` and `<scratch>/audit/decision_applications.tsv.gz`.
6. **Refresh review register and stage:** Complete explicit sign-off, commit `registry/`, and stage per `C02`.

### Historical Case Studies

Full-population construct readjudications (`docs/engineered-readjudication.md`, `docs/engineered-full-population-readjudication.md`) retired the legacy `\bPAT\b` division shortcut (which had flagged all 506 patent-division records `TRUE`) and separated natural OPV/NPEV recombinants from laboratory chimeras and infectious clones, while `docs/classification-migration-gap.md` reconciled pre-v4 classification discrepancies.

## T05. Temporal, Geographic, Epidemiologic, and Sequence-Scope Derivation Rules

> **Node:** `T05` (`computational`) | **Supports:** `M2`, `M5` | **Requires:** `T03`, `C01` | **References:** none | **Companion curation:** `C05`

### Collection Dates (`collection_date`, `collection_date_precision`, `collection_year_earliest`, `collection_year_latest`)

`derive/dates.py` and `derive/date_identifiers.py` parse temporal metadata while keeping precision and source distinct:

1. **Ledger override:** Active `date_override` entries in `registry/decisions.tsv` take precedence (`9` year, `4` day, `1` month curated dates).
2. **Deposited `/collection_date`:** Parsed into `day` (`YYYY-MM-DD`: `6,837` deposited, `6,841` total including curated), `month` (`YYYY-MM`: `1,456` deposited, `1,457` total including curated), `year` (`YYYY`: `11,311` deposited), or bounded `range` (`121` rows, where `collection_date` stores the midpoint year rounded down and `collection_year_earliest` / `collection_year_latest` store the interval bounds). **Refusal rule:** if `/collection_date` is present but malformed or unparseable, the parser declines without falling through to isolate-identifier year extraction (zero malformed-date refusals occurred in Release 6.0.0).
3. **Surveillance-identifier year recovery:** Invoked only when `/collection_date` is absent, recovering `1,672` year-precision dates (bringing total year-precision rows to `12,992`) while suppressing ambiguous numeric serials; an explicit-designation second pass can recover a year after the numeric-token suppressor. After curation and recovery, `2,894` records remain undated (`collection_date_precision = NA`, all carrying `no_date_deposited`; zero date declines in `Table S1`).

### Geography (`country`, `admin1`, `locality`)

`derive/geo.py` parses `/geo_loc_name` using the grammar `country[: region[, finer detail]]`. `country` and `admin1` are transported directly as parsed deposit names (no ISO-3166 crosswalk is applied). `locality` is projected by `R-GEO-LOCALITY-2`, holding the full remainder after the first colon when a comma supplies finer sub-admin1 detail and blanking duplicates under three explicit provenance bases: `duplicate_of_admin1_suppressed`, `no_admin1_deposited`, and `no_geography_deposited`.

### Epidemiologic Metadata (`sample_origin`, `surveillance_stream`, `specimen_type`)

`derive/epi.py` applies evidence-first rules across both partitions (`11,975` NPEV `sample_origin`, `3,316` `surveillance_stream`, and `8,279` `specimen_type` populated; `4,969`, `18,356`, and `12,617` declined corpus-wide):

- **`sample_origin`:** Curated override (`vaccine` is ledger-only), `/host` pattern (`human` or `non-human`), GenBank division (`ENV` -> `human`, `PAT` -> `non-human`), and finally specimen-text inference from `/isolation_source`—which is **restricted to `virus_group == "poliovirus"`** (non-polio records lacking `/host` and division decline rather than applying an uncalibrated heuristic).
- **`surveillance_stream`:** Curated override (`vaccine/reference` and `engineered/lab` are ledger-only), then `/isolation_source` tested in strict order: (1) `environmental`, (2) `healthy/community` (tested before clinical because healthy contacts of AFP cases mention both), (3) `AFP/clinical`; if none match, the valueless `/environmental_sample` qualifier emits `environmental` unless `/isolation_source` names an individual clinical specimen.
- **`specimen_type`:** `stool` (emitted only when named; legacy `default_stool` is not inherited), `respiratory`, `environmental`, `CNS`, or `serum`.

### Genomic Coverage (`sequence_scope`)

`derive/scope.py` assigns `sequence_scope` by annotation and length (not observed aligned coverage) for `virus_group == "poliovirus"`: `complete_genome`, `capsid`, `vp1_complete`, `vp1_partial`, or `other_fragment`. All `14,216` non-polio records receive `not_applicable`.

## C05. Temporal and Epidemiologic Metadata Curation Policy

> **Node:** `C05` (`curation`) | **Supports:** `M2`, `M5` | **Requires:** `T05`, `C01` | **References:** none

### Non-Imputation Policy for Temporal and Epidemiologic Fields

Temporal (`collection_date`, `collection_date_precision`, `collection_year_earliest`, `collection_year_latest`) and epidemiologic (`sample_origin`, `surveillance_stream`, `specimen_type`) curation enforces non-imputation: ambiguous or missing metadata stay blank rather than inheriting legacy defaults (such as assuming `stool` for poliovirus isolates or substituting publication years for collection dates).

### Operational Temporal and Epidemiologic Curation Instructions

Follow these six steps when curating temporal or epidemiologic metadata:

1. **Acquire evidence:** Triage poliovirus records with missing or malformed `/collection_date` (`2,894` undated corpus-wide), implausible collection years, or declined epidemiologic fields (`4,969` origin, `18,356` stream, `12,617` specimen) using linked publications (`references.tsv.gz`) and surveillance reports.
2. **Link records:** Verify that any published sampling date, host status, clinical presentation (`AFP/clinical` vs. `healthy/community`), or environmental sampling site maps unambiguously to the specific GenBank `accession` and `version` via isolate identifier and `country` / `admin1` / `locality`.
3. **Adjudicate:** Preserve the exact reported temporal granularity (`day`, `month`, `year`, or `range` with midpoint year rounded down in `collection_date` and explicit bounds in `collection_year_earliest` and `collection_year_latest`). Assign `vaccine`, `vaccine/reference`, or `engineered/lab` tiers only when primary documentation establishes non-surveillance origin; never infer `stool` or `AFP/clinical` from absence of evidence.
4. **Record fields:** Append `date_override` or `manual_override` rows to `registry/decisions.tsv` (`C01`) with `new_value`, `reason`, and `evidence_reference`.
5. **Validate candidate:** Follow the scratch-build sequence in `C02` (`registry/README.md`, using `--allow-review-downgrade` when previously vouched inputs changed) and run `pytest tests/test_curated_date_precision.py` to verify precision-field coupling (`collection_date_precision == "NA"` iff `collection_date == ""`; `collection_year_earliest` and `collection_year_latest` populated for interval records).
6. **Refresh review register and stage:** Complete explicit sign-off, commit `registry/`, and stage per `C02`.

### Historical Case Studies

In transitioning to Schema 4.0.0, the `default_stool` assumption was removed from `derive/epi.py`, malformed `/collection_date` strings were barred from falling through to isolate-identifier year recovery (`T05`), and non-polio records received the same rule-based epidemiologic extraction (except specimen-text origin inference, which remains poliovirus-only) outside the systematic batch review applied to poliovirus (`11,975` origin, `3,316` stream, `8,279` specimen populated; single targeted manual overrides exist on origin and stream).

## T07. Alignment Population Derivation and Homology-Guided Sequence Segmentation

> **Node:** `T07` (`computational`) | **Supports:** transitive prerequisite | **Requires:** `T01`, `T03`, `T04` | **References:** none

### Alignment Population Derivation

`align/population.py` and `align/contract.py` derive each alignment's member list directly from canonical metadata (`final/canonical/sequence_metadata.tsv.gz`, `T03`, `T04`), guaranteeing 1-to-1 row correspondence:

- **Per-serotype anchored artifacts:** `PV1_unified` (`4,425` rows), `PV2_unified` (`3,936` rows), and `PV3_unified` (`1,684` rows), covering the `10,045` typed poliovirus records. The `44` untyped poliovirus records carry sentinel `PV?` and appear in `POLIO_unified` and `EV_unified` only.
- **Unified artifacts:** `POLIO_unified` (`10,089` rows), `NPEV_unified` (`14,216` rows, blank-type sentinel `unknown`), and `EV_unified` (`24,305` rows).
- **Carried-forward vs. future rebuild tiers:** Release 6.0.0 carries forward the verified `5.5.0` alignment bytes, whose provenance still records historical tier labels (including `5,152` `addon` rows in `EV_unified`). In `align/population.py`, the legacy 2.4.1 `sequence_evidence.tsv.gz` backbone/addon heuristic is retired so future from-scratch `evgc alignment-build` runs route all coding rows through the unified backbone tier.

### Homology-Guided Sequence Segmentation

`align/segment.py` partitions every record into `(ncr5, orf_nt, aa, ncr3)` with full IUPAC reverse-complement handling (`ACGTNRYWSKMBDHV` <-> `TGCANYRWSMKVHDB`) and whole-codon translation (any non-ACGT or partial codon translates to `X`):

1. **Annotated CDS path (`method = "annotated"`):** Extracts the primary `CDS` feature (`_primary_cds`, splicing multi-part joins via `_splice`, applying `/codon_start`, stripping terminal stop codons, and masking internal stops). Accepted if `n_internal_stops <= 1` (`accept_annotated_max_internal_stops = 1`) and `len(aa) >= 20` (`accept_annotated_min_aa = 20`). Leading and trailing flanks become `ncr5` and `ncr3`.
2. **Corpus homology pool:** Built from accepted annotated records: protein 6-mer set (`infer_kmer_size = 6`) from annotated polyproteins `>=600` aa (`infer_pool_min_aa = 600`; `5,356` proteins), and 5'NCR 12-mer set (`noncoding_orient_kmer = 12`) from annotated `ncr5` spans.
3. **Six-frame inference path (`method = "inferred"`):** Enumerates stop-free ORFs across 6 frames (`len(aa) >= 20`, `X`-fraction `<= 0.40`), scoring each by 6-mer containment against the protein pool. **Two-regime ranking switch (`infer_confident_homology = 0.30`):** if any candidate clears `0.30`, the longest such candidate wins (ties broken by containment, then coordinate order); otherwise the highest-containment candidate wins. Accepted as coding if containment `>= 0.15` (`infer_min_homology = 0.15`) and not beaten by the 5'NCR pool by `> 0.30` (`noncoding_homology_margin = 0.30`). If a 5' head of an inferred ORF reads as 5'NCR rather than protein, `_boundary_cut` splits it into `ncr5` (`ncr3` remains empty).
4. **Non-coding and unplaceable paths:** Unaccepted records are oriented against the 5'NCR 12-mer pool; if 5'NCR containment `>= 0.40` (`noncoding_min_ncr_homology = 0.40`), `method = "noncoding"` routes the whole oriented sequence to `ncr5`; otherwise `method = "none"` (`absence_reason` logged in provenance) yields an all-gap row.
5. **Padded assembly-gap removal (`_drop_ambiguous_runs`):** Any run of `>=30` wholly-ambiguous codons (`drop_ambiguous_run_aa = 30`) is removed from `orf_nt`/`aa` before alignment (`39,528` nt across `EV_unified`) and recorded per row as `unsequenced_nt` in `*.coverage.tsv.gz` (block-level counts; a gap in the alignment alone does not establish a deletion).

## T08. Structural Non-Coding Region (5'NCR and 3'NCR) Covariance-Model Alignment

> **Node:** `T08` (`computational`) | **Supports:** transitive prerequisite | **Requires:** `T07` | **References:** none

### Structural Covariance Models and Match-Column Projection

Enterovirus 5' and 3' non-coding regions (NCRs) evolve under conserved RNA secondary structure (cloverleaf, IRES domains II–VI, 3' stem-loops). `align/structural.py` aligns NCR fragments using `Infernal 1.1.5` (`cmalign`, pinned in `registry/toolchain.json`, with `--cpu` pinned to the build worker count—`8` in carried `5.5.0` provenance—rather than leaving Infernal's thread count unpinned) against SHA-256-pinned covariance models (`registry/alignment_seeds/`, managed by `align/seeds.py`):

- **Serotype-specific models (`PV1`, `PV2`, `PV3`):** `pv{1,2,3}_ncr_5p.cm` and `pv{1,2,3}_ncr_3p.cm`.
- **Poliovirus and cross-species models (`POLIO`, `NPEV`, `EV`):** `polio_ncr_{5p,3p}.cm` for `POLIO_unified` and `npev_ncr_{5p,3p}.cm` for `NPEV_unified` and `EV_unified`.

After `cmalign` emits Stockholm output, `_match_columns` retains only model consensus/match columns (`#=GC RF`, non-gap) and **discards insert-column residues**. Consequently, NCR blocks are fixed-width structural projections rather than insertion-preserving alignments even inside the unified stack (`T10`).

### Artifact-Specific NCR Acceptance Windows

Before invoking `cmalign`, `align/structural.py` filters segmented `ncr5` and `ncr3` fragments (`T07`) against length windows declared in `align/contract.py` (`Table S4`):

| Artifact(s) | 5'NCR Acceptance Window (nt) | 3'NCR Acceptance Window (nt) | Out-of-Window Handling |
|---|---|---|---|
| `PV1_unified`, `PV2_unified`, `PV3_unified`, `POLIO_unified` | `50–1,000` | `20–150` | Excluded NCR block is gap-padded; canonical row is retained |
| `EV_unified` | `50–1,000` | `20–350` | Excluded NCR block is gap-padded; canonical row is retained |
| `NPEV_unified` | `>=50` (no upper ceiling) | `>=20` (no upper ceiling) | Excluded NCR block is gap-padded; canonical row is retained |

Every `method = "noncoding"` record passing the 5'NCR homology floor (`T07`) is offered directly to the 5'NCR block (never 3'NCR). Excluded or absent fragments never drop a canonical row; `align/stitch.py` pads the block with gaps and records the omission in provenance and coverage sidecars.

## T09. Sabin-Anchored Pairwise Codon-Aware Alignment Stack (PV1, PV2, PV3)

> **Node:** `T09` (`computational`) | **Supports:** `M4a` | **Requires:** `T02`, `T07`, `T08` | **References:** none

### Fixed Sabin Reference Coordinate Projection

`align/anchored.py` constructs the three per-serotype poliovirus alignments covering the `10,045` typed poliovirus records (`PV1_unified`: 4,425 × 7,441 nt on Sabin 1 `AY184219.1`; `PV2_unified`: 3,936 × 7,439 nt on Sabin 2 `AY184220.1`; `PV3_unified`: 1,684 × 7,432 nt on Sabin 3 `AY184221.1`). Every column maps 1-to-1 to a Sabin reference nucleotide coordinate; mature-peptide coordinates apply across the coding block, with `5UTR` and `3UTR` outside (`T02`, `final/alignments/reference_region_coordinates.tsv`).

### Coding-Block Assignment Routes and Scoring

Coding spans (`T07`) are aligned pairwise to the homologous Sabin polyprotein using codon-aware protein dynamic programming (`BLOSUM62`, internal gap open `-11.0` / extend `-1.0`, free end gaps `0.0`, forward deterministic tie-break) with nucleotide dynamic programming (`+2.0` match / `-1.0` mismatch, internal gap open `-50.0` / extend `-10.0`, free end gaps `0.0`) as fallback or frameshift recovery. Shipped `*.provenance.json` (`anchored_audit.methods`) records six distinct coding assignment routes: `codon`, `codon_ref_inferred`, `recovered` (frameshift-recovered), `nt_fallback`, `nt_cds_fallback`, and `nt_better`. Separately, 5' and 3' NCR blocks aligned by structural `cmalign` (`T08`) are projected onto Sabin `5UTR` and `3UTR` coordinates and concatenated with the projected CDS block by `align/stitch.py`:

- **Measured block widths (5'NCR / CDS / 3'NCR):** `PV1` `742` / `6,630` / `69` nt; `PV2` `747` / `6,624` / `68` nt; `PV3` `742` / `6,621` / `69` nt (`Table S4`).
- **Insertion clipping:** Columns representing insertions relative to Sabin are clipped to preserve fixed reference width. A historical audit benchmark (`align/anchored.py`, `docs/methods/sources/external_benchmarks.json`) measured `7,245` clipped nucleotides across `118` full-length PV1 rows out of `6,207,875` artifact-wide placed residues; shipped per-row coverage tables do not carry a separate clipped-insertion column.
- **Documented exception:** `OR538733` retains an explicit p-distance guard bypass preserved from upstream adjudication (`align/contract.py`).

### Export and Validation

`export/alignment.py` emits four files per artifact (`*_aln.fasta.gz`, `*.sto.gz` with Stockholm `#=GC RF` mask, `*.coverage.tsv.gz`, and `*.provenance.json`), checked by `validation/alignment.py` for exact Sabin width, 1-to-1 canonical row parity, codon-frame integrity, and SHA-256 manifest consistency. `flung_clusters_gapped` applies only to the unified stack (`T10`) and is absent from anchored provenance files (`Table S4`).

## T06. VDPV Lineage Projection, Offline 12-Tree Phylogenetic Audit, and Replicate Grouping

> **Node:** `T06` (`computational`) | **Supports:** `M3` | **Requires:** `T02`, `T04`, `T05`, `C01` | **References:** `T09` | **Companion curation:** `C06`

### Lineage Scope and Projection (`vdpv_lineage_group`, `vdpv_lineage_group_status`)

`derive/lineage.py` projects `vdpv_lineage_group` and `vdpv_lineage_group_status` across canonical records:

- **In-scope population (`2,752` rows):** `virus_group == "poliovirus"`, `engineered_or_construct == FALSE`, and `poliovirus_classification` in `{cVDPV, iVDPV, VDPV, cVDPV-n, VDPV-n}`. The remaining `21,553` canonical records lie outside lineage scope (including one engineered VDPV) and receive `vdpv_lineage_group = ""` and `vdpv_lineage_group_status = "not_applicable"`.
- **Assignment paths:** (1) Direct active `vdpv_lineage_assignment` rows in `registry/decisions.tsv` (`2,494` records); (2) deterministic same-isolate inferences (`249` records sharing an unambiguous isolate with a directly assigned record: `240` with zero unambiguous VP1 bases and `9` with unambiguous VP1 material in the reconciliation table).
- **Status calculation:** Across `357` active groups in `registry/vdpv_lineage_groups.tsv`, `2,743`/`2,752` records (`99.67%`) resolve to `grouped` (`>=2` carved records in the group across eligible classifications jointly; `2,523` rows) or `singleton` (exactly `1` retained record in this release, which says nothing about infection count; `220` rows); `9` remain `unresolved`.

### Offline 12-Tree Phylogenetic Sensitivity Audit

`scripts/reconcile_vdpv_lineages.py` audits lineage groupings offline against `scripts/vdpv_study_partitions.json` using Sabin-anchored alignments (`T09`) across 12 `IQ-TREE2` maximum-likelihood trees—**four views per serotype**: (1) `primary` VP1 (`>=250` unambiguous nt), (2) gatekeeper-`masked` VP1 (the single masked view, removing reversion codons PV1 `99, 106, 134`; PV2 `143`; PV3 `6, 54`), (3) 3rd-codon-position VP1 (`pos3`), and (4) `p1` capsid (`>=1,500` unambiguous nt):

| Parameter | Value / Rule |
|---|---|
| Substitution model & seed | `GTR+G4`; `DEFAULT_THREADS = 1` (single-threaded execution binds `--seed 42` deterministically) |
| Search & support flags | `1,000` SH-aLRT replicates on all 12 trees; `--fast` on non-UFBoot trees; `-B 1000 -nstop 50` on PV1 primary VP1 and all PV3 trees |
| High-support clade criterion | `SH-aLRT >= 80` OR `UFBoot >= 90` |
| Audit vs. curator ruling | Phylogenetic observations inform rather than dictate grouping; epidemiology superseded VP1 topology on `221` records (`Table S3`) |

Coverage eligibility varies across the `2,752` records in `final/audit/vdpv_lineage_reconciliation.tsv.gz`: `1,050` meet both the VP1 (`>=250` nt) and P1 (`>=1,500` nt) minima, `1,342` meet the VP1 minimum alone, `9` meet the P1 minimum alone, and `351` meet neither (eligibility counts from the reconciliation table without assuming actual tree inclusion).

### Replicate and Clone Flags (`specimen_replicate_group`)

`compute_specimen_replicate_groups()` assigns deterministic flags exported in `final/audit/vdpv_lineage_reconciliation.tsv.gz` (`581` records across `213` groups) in four ordered tiers: (1) curated cross-submission technical replicates (`TECH-*`/`REP-*`: `72` records in `26` groups, absorbing compatible unassigned same-isolate siblings); (2) curated multi-clone intrahost co-variants (`CLONE-*`) and (3) regex-matched same-day clone sets (`CLONE-*` combined: `48` records in `13` groups); (4) automatic `ISO-*` matching (`461` records in `174` groups) for same-lineage-group records sharing a normalized non-generic isolate/strain token. Within replicate grouping (not lineage merging), `_vp1_and_year_compatible` vetoes grouping whenever canonical collection years are disjoint OR pairwise VP1 overlap is `>=50` nt with `>2` nt differences. Because `ISO-*` can include complementary fragments of one isolate and `CLONE-*` can include distinct within-host variants, deduplication depends on the downstream unit of analysis.

## C06. VDPV Emergence and Longitudinal Patient Lineage Curation and Note-Claim Auditing

> **Node:** `C06` (`curation`) | **Supports:** `M3` | **Requires:** `T06`, `C01` | **References:** none

### VDPV Lineage Catalog and Note-Claim Audit

Every active VDPV emergence or longitudinal immunodeficient-patient lineage is cataloged in `registry/vdpv_lineage_groups.tsv` (`357` active groups: `239` `unclassified_vdpv_cluster`, `68` `cVDPV_emergence`, `45` `iVDPV_patient`, `4` `cVDPV_n_emergence`, and `1` `mixed_iVDPV_cVDPV`). The catalog header is `lineage_group_id`, `serotype`, `status`, `superseded_by`, `event_type`, `gpln_emergence_group`, `primary_country`, `countries_spanned`, `event_first_year`, `event_last_year`, `display_label`, `key_evidence_references`, `phylogenetic_basis`, and `notes` (distinguishing group-level `event_type` from per-record `poliovirus_classification`). Per-record membership combines `2,494` direct `vdpv_lineage_assignment` rows in `registry/decisions.tsv` with `249` same-isolate inferences (`240` with zero unambiguous VP1, `9` with unambiguous VP1), resolving `2,743`/`2,752` eligible records (`99.67%`; `9` `unresolved`).

### Operational VDPV Lineage Curation Instructions

Follow these six steps when curating VDPV lineage assignments:

1. **Acquire evidence:** Identify in-scope non-engineered VDPV records (`T06`), compile published outbreak/patient-series reports (PubMed/PMC, dissertations such as `Vollnberg2008_Charite`, WHO IHR statements such as `WHO2025_IHR43`), and run the offline 12-tree `IQ-TREE2` sensitivity audit (`scripts/reconcile_vdpv_lineages.py`, `scripts/vdpv_study_partitions.json`).
2. **Link records:** Compare each assignment with the phylogenetic evidence available for that record or its group (`T06`; `351` of the `2,752` reconciled records meet neither the VP1 nor P1 tree coverage minimum), keeping replicate/clone flags (`ISO-*`, `TECH-*`/`REP-*`, `CLONE-*`; guarded by `_vp1_and_year_compatible`) separate from lineage grouping.
3. **Adjudicate:** Record each accession's reconciliation action in `registry/vdpv_lineage_reconciliation.tsv` (exported to `final/audit/vdpv_lineage_reconciliation.tsv.gz`; exact shipped action labels in `Table S3`, including `221` `epidemiology_overrides_vp1_topology` rows), editorially confirming, splitting, or merging groups as warranted, or leaving ambiguous records `unresolved` (`9` rows).
4. **Record fields:** Update `registry/vdpv_lineage_groups.tsv`, `registry/decisions.tsv` (`vdpv_lineage_assignment`), and `registry/vdpv_lineage_reconciliation.tsv`.
5. **Validate candidate:** Run `scripts/audit_note_claims.py --check` to compare selected quoted tree statistics and monophyly claims in lineage notes against shipped registry tables, then follow the scratch-build sequence in `C02` (`registry/README.md`, using `--allow-review-downgrade` when previously vouched inputs changed).
6. **Refresh review register and stage:** Complete explicit sign-off, commit `registry/`, and stage per `C02`.

### Historical Case Studies

Release 6.0.0 completed the reconciliation audit across all `2,752` eligible VDPV records (`Table S3`), where `1,050` met both VP1 and P1 coverage minima, `1,342` met VP1 alone, `9` met P1 alone, and `351` met neither. `scripts/audit_note_claims.py` is a mechanical check of quoted tree statistics against registry tables rather than a full verification of every note claim against primary literature; its Release 6.0.0 check passed because all 16 findings in `docs/v6-note-claim-audit.tsv` (8 stale, 3 contradicted, 3 rounded, and 2 unscoped) were explicitly recorded, retaining historical notes with annotated discrepancies where membership was unaffected (see `docs/data.md`). Replicate flags (`581` records across `213` groups) were exported in `final/audit/vdpv_lineage_reconciliation.tsv.gz`.

## T10. Unified Insertion-Preserving Codon-Aware Alignment Stack (POLIO, NPEV, EV)

> **Node:** `T10` (`computational`) | **Supports:** `M4b` | **Requires:** `T07`, `T08` | **References:** none

### Coding-Block Insertion-Preserving Alignment

`align/codon.py`, `align/exemplars.py`, and `align/build.py` construct the three unified alignments (`POLIO_unified`: 10,089 × 7,530 nt; `NPEV_unified`: 14,216 × 8,643 nt; `EV_unified`: 24,305 × 8,214 nt) using `MAFFT 7.526` (`registry/toolchain.json`). Insertion preservation applies specifically to the **coding block** (structural NCR `cmalign` blocks drop insert columns, `T08`, and outlier codon clusters can be gapped below):

1. **Seed selection and clade exemplars:** Up to `2` long polyproteins (`seed_min_aa = 2,000` aa, `seed_per_type = 2`) per represented virus type seed the amino-acid alignment. For clades whose carved deposits are exclusively short amplicons (e.g., Rhinovirus A/B), `align/exemplars.py` injects curated full-length clade exemplars into the seed so short fragments anchor to homologous columns.
2. **MAFFT passes (carried-forward 5.5.0 bytes vs. future rebuilds):** Release 6.0.0 carries forward the verified `5.5.0` alignment bytes across all 24 files, which were produced under the historical backbone/addon split (`5,152` `addon` rows recorded in `EV_unified.provenance.json`). In current `align/build.py`, the legacy addon heuristic is retired so future from-scratch `evgc alignment-build` runs align the seed with default MAFFT parameters (`--anysymbol`) and add all remaining coding rows via a single `--add` pass (`--op 4.5`, `--ep 0.5`; `--keeplength` is forbidden by `keeplength: Literal[False] = False`). As documented in `docs/reproducibility.md`, fresh `MAFFT` rebuilds of `EV_unified` and `NPEV_unified` exhibit run-to-run variation.
3. **Exemplar removal and codon back-translation:** Clade exemplars and exemplar-only columns are dropped (`drop_exemplar_only_columns`) before 1-to-3 back-translation to `orf_nt`, preserving whole-codon boundaries (`cds_width_is_whole_codons == True`).
4. **Displaced ("flung") outlier-cluster masking:** Short residue clusters separated from a row's main aligned block by `>=200` gap codons (`fling_split_codons = 200`), representing `<=10%` of the row (`fling_max_share = 0.10`), and showing `<50%` amino-acid identity to column consensus (`fling_min_identity = 0.50`) are replaced with gaps (`119` codons gapped across `EV_unified`) and logged per accession in `flung_clusters_gapped`; newly emptied columns are dropped.

### Stitching and Gap Interpretation

`align/stitch.py` concatenates the `cmalign` 5'NCR block (`T08`), the codon-aligned CDS block, and the `cmalign` 3'NCR block (`Table S4`), gap-padding missing or out-of-window spans. For each block, `*.coverage.tsv.gz` records `absence_reason`, `unsequenced_nt`, and `unplaced_nt` per record, while `*.provenance.json` aggregates `absence_reasons`. Because a block total cannot locate or explain an individual gap, a gap in the alignment alone does not establish a deletion.

## T11. Typed Provenance, Cross-Column Invariants, Dictionaries, and Schema 4.0.0 Contract

> **Node:** `T11` (`computational`) | **Supports:** `M0` | **Requires:** `T03`, `C01`, `C02` | **References:** none

### Field-Level Provenance (`final/audit/projection_provenance.tsv.gz`)

Every projected cell (`16` projected columns × `24,305` canonical rows = `388,880` rows) is emitted via `derive/outcome.py` with the exact 10-column header:

`accession`, `version`, `canonical_field`, `final_value`, `source_field`, `source_value`, `winning_rule_id`, `evidence_basis`, `manual_override`, `unresolved_reason`.

- **Cell identity and companion joins:** Each cell is keyed by `(version, canonical_field)`. Rule versions ship in `final/audit/rules.tsv.gz`, joined on `projection_provenance.winning_rule_id = rules.rule_id`. Ledger applications ship in `final/audit/decision_applications.tsv.gz` (joined on `accession` and `canonical_field`) and `final/audit/decision_index.tsv.gz`. Because `decision_applications.tsv.gz` retains historical outcomes—`59` canonical `(accession, canonical_field)` pairs carry multiple application rows (e.g., `CS406483` has two superseded classification decisions and one value-changing decision)—analysts must filter on `application_status` before treating a decision as current. A current decision need not be unique for a given cell: even after removing retired and superseded outcomes, two current `applied_unchanged` entries can share one `(accession, canonical_field)` pair (e.g., `KP793687` carries both `serotype` and `confirmed_serotype` entries for type 1), so joins must deduplicate before counting observations.
- **Blanks vs. refusals:** The file carries no `outcome_status` column; distinguish an assigned value, a refusal/decline, and an out-of-scope blank by inspecting `final_value`, `evidence_basis`, and `unresolved_reason`.
- **Analytical independence warnings:** Neither `manual_override=FALSE` nor immediate `source_field` alone establishes independence of a label from sequence or from another curated field. First, in Release 6.0.0, `247` text-refined VDPV calls (`vdpv_refinement_in_record_text`) and `22` attested low-divergence calls (`transmission_or_host_attestation_over_sabin_like`) record `source_field = record:definition` even though a Sabin divergence measurement entered the branch, and `188` automatic sibling calls (`isolate_linked_inference`) record `qualifier:isolate` or `qualifier:strain`—all with `manual_override=FALSE`. Second, as documented in `T03`, for `2,662` records the curators' classification decision also established poliovirus membership (`entailed_by_classification_decision`), so membership provides no independent corroboration of those classifications.

### Mechanical Invariants vs. Release Checks

Separate row-level mechanical checks in `validation/invariants.py` from cross-file release parity checks:

- **Provenance contract invariants (`validation/invariants.py::assert_provenance_contract_invariants`):** Enforces five row-level checks across every provenance row: (1) `evidence_basis` is non-blank; (2) `(unresolved_reason != "") == (evidence_basis == "unresolved")` with `final_value == ""`; (3) `(manual_override == "TRUE") == source_field.startswith("ledger:")`; (4) every non-blank `source_field` equals `"review_register"` or starts with an allowed typed prefix (`qualifier:`, `record:`, `ledger:`, `evidence:`, `derived:`, `identifier:`) and never equals `canonical_field`; (5) every non-unresolved `evidence_basis` is declared by its winning rule.
- **Cross-table and release checks (`validation/invariants.py`, `oracle/release.py`, `build.py`):** Enforce controlled-vocabulary membership, partition and date-precision coupling (`collection_date_precision == "NA"` iff `collection_date == ""`; `collection_year_earliest` and `collection_year_latest` populated for interval records), and cross-file ordering. In release 6.0.0, the 24,305 versions marked `canonical_included = TRUE` in `final/audit/record_disposition.tsv.gz` occur in the same order in `sequence_metadata.tsv.gz`, `sequences.fasta.gz`, and `review_outcomes.tsv.gz`. The disposition table also records the 1,422 exclusions (25,727 rows total).

### Dictionaries and Schema 4.0.0 Contract (`export/dictionaries.py`)

Four dictionaries ship under `final/dictionaries/`:
- `canonical_data_dictionary.tsv`: all 28 columns with `nonempty_count`, `row_count`, and `input_dependencies`. The `input_dependencies` column reports grouped **source classes** computed by `_dependency_class` from immediate `source_field` prefixes for projected fields and from a declared mapping for transported fields; these classes are coarser than raw `source_field` and measure direct computational inputs rather than transitive scientific independence.
- `source_schema_dictionary.tsv` and `audit_data_dictionary.tsv`: normalized source and audit schemas with `row_count`.
- `controlled_vocabularies.tsv`: closed enums and open-vocabulary definitions.

Schema compatibility is locked via `schema_sha256` (`509c0e1e5416d865eecec3620091afe1dd85580a5ed6cb7a7df0ec2f7b847904`).

## T12. Deterministic Build Execution, Input Sandboxing, and External-Anchor Verification

> **Node:** `T12` (`computational`) | **Supports:** `M0` | **Requires:** `T01`, `T11` | **References:** none

### Deterministic Build Commands and Input Sandboxing

The pipeline exposes separate build commands in `src/enterovirus_genbank_curated/cli.py`: `evgc build-source` (normalized source layer), `evgc build-metadata` (canonical metadata, dictionaries, and audit tables), `evgc parity-source` (byte comparison of rebuilt source outputs against `final/`), and `evgc alignment-build` (multiple-sequence alignments).

- **Input guard (`sandbox.py`):** Passing the optional `--guard-inputs` flag (used during release staging) restricts reads to repository inputs (`raw/`, `registry/`), forbids writes into `final/` or `raw/`, and blocks network access; its documented boundary limits are recorded in `docs/reproducibility.md`. No LLM or external API runs during any build command.
- **Scope of byte-reproducibility:** The normalized source (`evgc build-source`) and metadata (`evgc build-metadata`) builds have documented byte-reproducibility checks (sorted rows, UTF-8, `\n` line endings, sorted JSON keys, gzip `mtime = 0`). By contrast, fresh `MAFFT` rebuilds of `EV_unified` and `NPEV_unified` exhibit run-to-run variation (`docs/reproducibility.md`). Release 6.0.0 carries forward the verified `5.5.0` alignment files (24 files) and DuckDB archive rather than rebuilding them.

### Release Manifests, Staging, and Installation

`export/release.py` and `inventory.py` produce cryptographic provenance manifests:

- **`code_sha256` (`d4467fb7830ae5eba0bff61b315e0beac5dde9c0b667c2504c7e2986fa2c257d`):** SHA-256 over all Python files under `src/**/*.py`.
- **`schema_sha256` (`509c0e1e5416d865eecec3620091afe1dd85580a5ed6cb7a7df0ec2f7b847904`):** SHA-256 over the canonical schema and dictionary definitions.
- **`final/audit/release_file_manifest.tsv` (`inventory_sha256` `496e0b9f39efa6d5d9e09f05a956aba266639da5a082a77ccef8ce81a0718099`):** Contains `69` `file_bytes` SHA-256 hashes plus one self entry, tagging each file's `origin` (`build-source`, `build-metadata`, `carried@<commit>`, or `assembly`).
- **`final/audit/build_manifest.json`:** Release version (`6.0.0`), Schema `4.0.0`, release date (`2026-12-16`), row counts, column coverage, and rule/decision tallies.

`scripts/stage_release.py` requires a clean committed `registry/` tree, stages a candidate release outside `final/`, and verifies the candidate against its own manifest digest. `scripts/install_release.py` verifies the candidate against its approved digest (independent of any later `CITATION.cff` commit or git tag) and, under `replace_final=True`, installs via a two-step backup-and-rename swap that removes the backup only after post-install verification succeeds. Default `evgc validate-contracts` compares the installed `final/` release against `HEAD` (including the committed manifest and `registry/review_register.tsv.gz`) and passes once the installed release and updated manifest are committed to `HEAD`.

## T13. Browser Explorer Analytical Algorithms and Binary Raster Format

> **Node:** `T13` (`computational`) | **Supports:** `M6` | **Requires:** `T11` | **References:** `T09`, `T10`

### Static Precomputation, Region Projection, and Reference Selection

The browser explorer (`site/pipeline/`) is a static, read-only web application fed by offline payloads precomputed from Release 6.0.0 (`site/pipeline/contract.py`, `frame.py`, `reference.py`):

- **Panel alignment sources and region boundaries:** Poliovirus serotype panels (`PV1`, `PV2`, `PV3`) read from the Sabin-anchored per-serotype alignments (`PV1_unified`–`PV3_unified`, `T09`). Non-polio (`NPEV`) and combined (`all`) panels read from `EV_unified` (`T10`, not `NPEV_unified`), projecting Sabin 1 (`AY184219.1`) coordinates solely to locate region boundaries across the combined alignment.
- **Biological reference selection (`reference.py`):** Poliovirus divergence comparisons use the homologous serotype Sabin reference; non-polio comparisons use a per-type consensus where available. Because a type consensus can span the union of fragment coverage across partial deposits, apparent indels against consensus can reflect coverage heterogeneity rather than biological deletions.
- **Divergence profiles (`divergence.py`):** Computes per-record synonymous and nonsynonymous differences per assessable codon (not a `dN/dS` ratio), adding deterministic accession-hashed visual jitter for scatter display without altering underlying measurements.

### Pairwise Distances, Landmark MDS Embedding, and Trees

- **Pairwise distances (`distances.py`):** Computes Hamming/p-distance over unambiguous shared sites, requiring a minimum ungapped overlap of `50` nt (`30` nt in `3'NCR`; rounded up to whole codons in protein views). Pairs below the overlap floor are marked missing (`NaN`).
- **Landmark MDS + Nyström placement (`embed.py`, `scaling.py`):** Selects up to `LANDMARK_CAP = 1,500` mutually comparable landmarks from a `CANDIDATE_POOL = 6,000` sequences ordered by coverage and mutual overlap degree so the **landmark distance matrix is complete** (no missing landmark-to-landmark entries). Classical multidimensional scaling runs under both **linear** and **square-root** distance transforms, clipping negative eigenvalues to zero and reporting the negative eigenvalue share. Non-landmark sequences are projected out-of-sample via Nyström extension, filling missing query-to-landmark entries with transform-specific landmark means (pulling weakly overlapping points toward the centroid). Out-of-sample placement is flagged confident only when **both** conditions hold (`AND`, not `OR`): resolved-landmark fraction `>= 0.9` (`CONFIDENT_LANDMARK_FRACTION = 0.9`) **AND** median shared overlap among resolved landmarks `>= confident_shared(columns)` (`CONFIDENT_SHARED_FRACTION = 0.5`, capped at `CONFIDENT_SHARED_CAP = 300`).
- **Trees (`trees.py`):** Builds Neighbor-Joining trees internally (`neighbor_join`) over a mutually comparable sequence subset, clamps negative branch lengths to zero (`clamp_negative`), and roots at a designated reference tip (`root_at_tip`) or by midpoint (`midpoint_root`).

### Binary Alignment Raster Format (`alignment.py`)

`alignment.py` packs each row's non-gap nucleotide span (`[first, last]`) into compact byte arrays (`_pack`, `_span_cells`) indexed by `row_offsets` alongside per-column nucleotide profiles (`column_profiles`), serializing gzipped binary containers unpacked client-side (`unpack_row`).

## C07. Historical Lineage (2015-2026) and Human-AI Collaborative Engineering Protocol

> **Node:** `C07` (`curation`) | **Supports:** `M7` | **Requires:** `C01`, `C02` | **References:** `T12`

### Historical Lineage (2015–2026)

This account separates **maintainer recollection** (`docs/methods/sources/origin.md`) from **contemporaneous 2026 repository evidence** (`docs/history.md`, git history, `registry/decisions.tsv`):

- **Pre-repository origin (2015–2017; maintainer recollection):** Mike Famulare recalls starting the manual curation in 2015 by downloading all poliovirus sequences then in GenBank and categorizing them by serotype, strain classification (wild, `cVDPV`, `iVDPV`, Sabin-like), ascertainment route, and estimated year to test whether population-genetic mutation spectra distinguished `cVDPV` from `iVDPV`. In 2017, at the Institute for Disease Modeling (IDM), Famulare presented preliminary directional `dN/dS` classification work for immunodeficient shedders to the Global Polio Eradication Initiative (GPEI) Cessation Risk Task Team (CRTT). GenBank records often lacked the information he needed, and he could not read the primary literature for thousands of records manually, so the project paused.
- **2026 revival and scaling (contemporaneous repository evidence):** Renewed polio-program interest and agentic coding/research LLMs enabled scaling the 2015 curation template into a deterministic, provenance-locked pipeline covering all `25,727` retrieved GenBank records (`24,305` canonical enterovirus records in Release 6.0.0, documented in `docs/history.md`).

### Division of Scientific Labor (Human vs. AI Agents)

Recorded project history (`docs/history.md`) documents a clear separation between scientific judgment and automated execution:

1. **Human scientific authorship:** The maintainer defined corpus membership and evidence precedence (e.g., overturning an agent-calibrated capsid protein-distance membership rule on 2026-06-24 so organism calls govern membership while sequence adjudicates ambiguous names), wrote and revised the `engineered_or_construct` definition after agents exposed the broken `\bPAT\b` division shortcut, adjudicated panel-level misclassifications where divergence thresholds lacked power on short windows, and decided what belonged in data curation versus downstream science.
2. **AI agent execution:** LLM coding and research agents screened primary literature, measured corpus-wide discrepancies, proposed structured entries for `registry/decisions.tsv` and `registry/vdpv_lineage_groups.tsv`, drafted deterministic Python modules (`src/`, `site/`), and authored contract and regression tests.
3. **Zero build-time AI:** No language model executes during `evgc build-source`, `evgc build-metadata`, `evgc alignment-build`, or `scripts/build_methods_docs.py --build`, and no LLM writes directly into `final/`. Release verification checks build outputs against manifest digests and contract invariants (`T12`), while scientific truth of individual ledger entries remains subject to ongoing curation audit (e.g., GitHub #18).

## C08. Legacy Provenance Retirement and Cross-Release Transition Accounting

> **Node:** `C08` (`curation`) | **Supports:** `M7` | **Requires:** `C01` | **References:** `T12`

### Legacy Provenance Retirement

Early releases (v1.x–v3.x) inherited flat manual spreadsheets and pre-modular heuristics (`registry/legacy/README.md`). Across Releases 4.0.0–6.0.0, legacy artifacts were consolidated into verifiable primitives without erasing audit history:

- **Unified decision ledger:** Separate legacy CSV override tables (`manual_review_overrides.csv`, `carve_exclusions_confirmed.csv`, `date_review_overrides.csv`, `isolate_linkage_manual_verified.csv`, etc.) were merged into `registry/decisions.tsv` (`C01`), retaining replaced entries under `retired` (`210` rows) and `superseded` (`44` rows) statuses rather than deleting them.
- **Retirement of legacy alignment tier heuristics:** In `align/population.py`, the legacy 2.4.1 `sequence_evidence.tsv.gz` backbone/addon heuristic was retired for future `evgc alignment-build` runs (`T07`, `T10`); the 24 alignment files carried forward from `5.5.0` in Release 6.0.0 retain their historical tier labels (including `5,152` `addon` rows in `EV_unified`).
- **Removal of implicit defaults:** Legacy defaults (`default_stool` for poliovirus specimens, the `\bPAT\b` construct shortcut, and silent fallback from malformed `/collection_date` to isolate-identifier year heuristics) were replaced by explicit rules and recorded blanks in `final/audit/projection_provenance.tsv.gz` (`T04`, `T05`, `T11`).

### Cross-Release Transition Accounting

Release records (`RELEASES.md`, `CHANGELOG.md`, `docs/reproducibility.md`) document byte-level and record-level transitions between versions:

- **Built vs. carried-forward files:** `final/audit/release_file_manifest.tsv` records `69` `file_bytes` SHA-256 hashes (plus one self entry) with exact `origin` stamps (`build-source`, `build-metadata`, `carried@<commit>`, or `assembly`). Release 6.0.0 carries forward the verified `5.5.0` alignment bytes (24 files) and DuckDB archive while rebuilding canonical metadata, dictionaries, and audit tables via `evgc build-metadata` (`T12`).
- **Pinning across revisions:** Manuscripts cite `release_version` (`6.0.0`), `schema_version` (`4.0.0`), data commit `47e1e92851401491c04513c580784c125c673e06` (tag `v6.0.0` at `599b49cf558c934cb3b161b2300558b4fab01d78`), and `inventory_sha256` (`496e0b9f39efa6d5d9e09f05a956aba266639da5a082a77ccef8ce81a0718099`) so the exact data snapshot remains retrievable independently of subsequent documentation commits.

## Reference Tables

### Table S1. Corpus Disposition, Enterovirus C Ascertainment, and Schema 4.0.0 Column Coverage

Snapshot: Release `6.0.0` (Schema `4.0.0`, commit `47e1e92`, NCBI GenBank query `2026-05-07`). Archive records: `25,727` (`16,838` explicitly labeled EV-C vs. `16,847` in retrospective NCBI search; count comparison only, exact record-level overlap unverified). Canonical records: `24,305` (`10,089` `vouched` poliovirus [`10,052` explicit EV-C, `37` without]; `14,216` `provisional` non-polio EV [`6,782` explicit EV-C, `7,434` outside EV-C/genus-only]; `16,834` canonical EV-C). Excluded: `1,422` (`1,246` non-Enterovirus, `172` `membership_exclusion`, `4` `carve_exclusion`); rescued within retained set: `23` (`14` byte-identical, `9` capsid-AA distance).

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

Active deterministic rules: `17`. Decision ledger (`registry/decisions.tsv`): `7,904` rows (`7,650` active, `210` retired, `44` superseded; `10,414` decision applications; `17,056` source links; `11,399` citation pairs). The bibliography links `152` works to `4,647` of `7,650` active decisions and `253` of `357` active lineage groups; 86 erroneous citation links were excluded from the export (GitHub #18), and a release-wide audit of the remaining links is pending. Review register (`registry/review_register.tsv.gz`): `10,089` `vouched`, `14,216` `provisional` (all `unchanged` against the `6.0.0` committed register).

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


### Table S3. Poliovirus Classification, VDPV 12-Tree Reconciliation, and Replicate Flags

Divergence thresholds vs. Sabin 1-3 (`AY184219.1`, `AY184220.1`, `AY184221.1`): Sabin-like `<1.0%` for PV1/PV3 and `<0.6%` for PV2; wild `>=15.0%`; unattested intermediate divergence emits `VDPV` (`395` of `465` total `VDPV` rows). Across `2,752` eligible VDPV records, `2,743` (`99.67%`) resolve to `357` active groups and `9` remain unresolved (tree settings and coverage eligibility in `T06`). Readers counting singletons should use `vdpv_lineage_group_status = singleton` (`220` rows: `219` `singleton_vp1` + `1` `literature_only_non_vp1`), whereas the `219` + `55` = `274` `singleton_vp1` reconciliation actions also include grouped records.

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

| Assignment source | Grouped | Singleton | Unresolved | Records |
|---|---:|---:|---:|---:|
| Direct ledger decision | 2,274 | 220 | 0 | 2,494 |
| Same-isolate inference | 249 | 0 | 0 | 249 |
| No assignment | 0 | 0 | 9 | 9 |
| **Total** | **2,523** | **220** | **9** | **2,752** |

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

| Replicate Flag Category (`vdpv_lineage_reconciliation.tsv.gz`) | Rows | Groups |
|---|---:|---:|
| `ISO-*` (automatic same-isolate match) | 461 | 174 |
| `TECH-*` / `REP-*` (technical replicate) | 72 | 26 |
| `CLONE-*` (intrahost clone) | 48 | 13 |
| Total flagged | 581 | 213 |


### Table S4. Reference Multiple-Sequence Alignments, NCR Acceptance Windows, and Pinned Toolchain

Pinned native tools (`registry/toolchain.json`): `MAFFT 7.526` and `Infernal 1.1.5` (`cmalign`, `--cpu` pinned to build worker count, `8` in carried provenance). Unified alignments preserve insertions in the coding block only; structural NCR `cmalign` retains model match columns and drops inserts. Release `6.0.0` carries forward the verified `5.5.0` alignment bytes (24 files, retaining `5,152` historical `addon` rows in `EV_unified`); future from-scratch `evgc alignment-build` runs route all CDS rows through the unified `--add` pass.

| Artifact | Stack | Rows | Width (nt) | Blocks (5'NCR / CDS / 3'NCR) | 5'NCR Window | 3'NCR Window | `unsequenced_nt` | `flung_codons` |
|---|---|---:|---:|---|---|---|---:|---|
| `PV1_unified` | `anchored` | 4,425 | 7,441 | 742 / 6,630 / 69 | 50-1000 | 20-150 | 0 | not_applicable |
| `PV2_unified` | `anchored` | 3,936 | 7,439 | 747 / 6,624 / 68 | 50-1000 | 20-150 | 159 | not_applicable |
| `PV3_unified` | `anchored` | 1,684 | 7,432 | 742 / 6,621 / 69 | 50-1000 | 20-150 | 0 | not_applicable |
| `POLIO_unified` | `unified` | 10,089 | 7,530 | 746 / 6,714 / 70 | 50-1000 | 20-150 | 159 | 7 |
| `NPEV_unified` | `unified` | 14,216 | 8,643 | 738 / 7,818 / 87 | >=50 (no cap) | >=20 (no cap) | 39,369 | 96 |
| `EV_unified` | `unified` | 24,305 | 8,214 | 738 / 7,389 / 87 | 50-1000 | 20-350 | 39,528 | 119 |
