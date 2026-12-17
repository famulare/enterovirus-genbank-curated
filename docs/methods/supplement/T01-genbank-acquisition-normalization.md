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
