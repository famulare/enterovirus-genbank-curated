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
