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
