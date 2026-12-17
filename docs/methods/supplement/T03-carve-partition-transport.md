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
