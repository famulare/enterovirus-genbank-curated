"""Stamp a metadata build with its build manifest (`build_manifest.json`) and artifact list.

`build_manifest.json` hashes all inputs (raw archive, decision ledger, rule catalog, review
register, VDPV lineage registries, dictionaries) and all `.py` files under `src/`, with no
wall-clock timestamp so identical inputs produce byte-identical manifests.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

from enterovirus_genbank_curated.contracts import (
    CANONICAL_COLUMNS,
    DECISIONS_LEDGER_PATH,
    LINEAGE_GROUPS_PATH,
    LINEAGE_RECONCILIATION_PATH,
    ContractError,
    sha256_file,
)
from enterovirus_genbank_curated.derive.metadata import PENDING_COLUMNS, TRANSPORTED_COLUMNS
from enterovirus_genbank_curated.export.dictionaries import (
    AUDIT_FIELDS_PATH,
    CANONICAL_FIELDS_PATH,
    SOURCE_FIELDS_PATH,
    VOCABULARIES_PATH,
)
from enterovirus_genbank_curated.export.review import (
    PUBLICATIONS,
    REVIEW_REGISTER_PATH,
)
from enterovirus_genbank_curated.export.source import deterministic_text_writer
from enterovirus_genbank_curated.registry.rules import RULES_CATALOG_PATH

RELEASE_VERSION = "6.0.0"
SCHEMA_VERSION = "4.0.0"
DICTIONARIES = (
    CANONICAL_FIELDS_PATH,
    VOCABULARIES_PATH,
    SOURCE_FIELDS_PATH,
    AUDIT_FIELDS_PATH,
)


def schema_digest(root: Path) -> str:
    """Pin ordered fields, their definitions and the vocabulary independently of release ID."""
    contract = [list(CANONICAL_COLUMNS), *[sha256_file(root / name) for name in DICTIONARIES]]
    return hashlib.sha256(json.dumps(contract, separators=(",", ":")).encode()).hexdigest()


BUILD_MANIFEST_RELATIVE = "audit/build_manifest.json"
FILE_MANIFEST_RELATIVE = "audit/release_file_manifest.tsv"
BUILD_ARTIFACT_RELATIVES = (
    *PUBLICATIONS,
    "alignments/reference_region_coordinates.tsv",
    "audit/build_manifest.json",
    "audit/classification_divergence.tsv.gz",
    "audit/decision_applications.tsv.gz",
    "audit/membership_rescue.tsv",
    "audit/projection_provenance.tsv.gz",
    "audit/record_disposition.tsv.gz",
    "audit/rules.tsv.gz",
    "audit/vdpv_lineage_groups.tsv.gz",
    "audit/vdpv_lineage_reconciliation.tsv.gz",
    "canonical/sequence_metadata.tsv.gz",
    "canonical/sequences.fasta.gz",
    "curation/curation_queue.tsv",
    "dictionaries/audit_data_dictionary.tsv",
    "dictionaries/canonical_data_dictionary.tsv",
    "dictionaries/controlled_vocabularies.tsv",
    "dictionaries/source_schema_dictionary.tsv",
)


def code_digest(repository_root: Path) -> str:
    """One digest over every `.py` file under `src/`, identifying the code that produced the build.

    This replaces the git sha an earlier draft recorded, and the replacement is not a workaround.
    Reading `.git` fails under `--guard-inputs` in a git worktree, where `.git` is a pointer to
    `<main repo>/.git/worktrees/<name>/` and really is outside the clone — and the guard records the
    *attempt*, so catching the error is not enough; the read must not happen.

    It is also the better stamp. A commit identifies a checkout, including changes to documentation
    and tests that cannot alter an artifact, and says nothing about uncommitted edits. This says
    exactly what it means: these bytes of code, over the inputs hashed beside it, produce this
    release.
    """
    digest = hashlib.sha256()
    for path in sorted((repository_root / "src").rglob("*.py")):
        digest.update(path.relative_to(repository_root).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def column_coverage(
    rows: Sequence[Mapping[str, str]], provenance: Iterable[Mapping[str, str]]
) -> dict[str, dict[str, object]]:
    """Per canonical column: how it was reached, how many cells it filled, how many it declined.

    This is the block that makes a partial release honest rather than merely incomplete. A blank
    cell in the table cannot say whether a rule chose blank or declined; here the two are separate
    numbers, and `declined` counts the cells whose value a curator still owes.
    """
    declined: dict[str, int] = {}
    rules: dict[str, set[str]] = {}
    for row in provenance:
        field = row["canonical_field"]
        rules.setdefault(field, set()).add(row["winning_rule_id"])
        if row["unresolved_reason"]:
            declined[field] = declined.get(field, 0) + 1

    coverage: dict[str, dict[str, object]] = {}
    for column in CANONICAL_COLUMNS:
        filled = sum(1 for row in rows if row[column])
        # `locality` is both: `derive/metadata.py` fills it from `/geo_loc_name` and
        # R-GEO-LOCALITY-2 projects the same closed-form rule with provenance. Reporting only one of
        # the two would make a reader think the other did not happen.
        if column in TRANSPORTED_COLUMNS and column in rules:
            source = "transported_and_projected"
        elif column in TRANSPORTED_COLUMNS:
            source = "transported"
        elif column in rules:
            source = "projected"
        else:
            source = "pending"
        entry: dict[str, object] = {
            "source": source,
            "filled": filled,
            "blank": len(rows) - filled,
            "declined": declined.get(column, 0),
        }
        if column in rules:
            entry["rules"] = sorted(rules[column])
        if column in PENDING_COLUMNS:
            entry["pending_reason"] = PENDING_COLUMNS[column]
        coverage[column] = entry
    return coverage


def write_build_manifest(
    output_dir: Path,
    repository_root: Path,
    *,
    rows: Sequence[Mapping[str, str]],
    provenance: Sequence[Mapping[str, str]],
    row_counts: Mapping[str, int],
    application_tally: Mapping[str, int],
    raw_input: Mapping[str, object],
) -> None:
    """Stamp the metadata build. Assembly writes the complete inventory."""
    coverage = column_coverage(rows, provenance)
    empty = sorted(name for name, entry in coverage.items() if entry["filled"] == 0)
    undeclared = [name for name in empty if name not in PENDING_COLUMNS]
    if undeclared:
        raise ContractError(
            f"refusing to stamp a release whose columns {undeclared} are empty without a declared "
            f"reason; add them to PENDING_COLUMNS or find out why they emptied"
        )

    register_path = repository_root / REVIEW_REGISTER_PATH
    manifest = {
        "release_version": RELEASE_VERSION,
        "schema_version": SCHEMA_VERSION,
        "schema_sha256": schema_digest(repository_root),
        "code_sha256": code_digest(repository_root),
        "inputs": {
            "dictionaries": {
                name: sha256_file(repository_root / name) for name in DICTIONARIES
            },
            "raw_archive_sha256": raw_input["archive_sha256"],
            "raw_uncompressed_sha256": raw_input["uncompressed_sha256"],
            "raw_record_count": raw_input["record_count"],
            "decisions_sha256": sha256_file(repository_root / DECISIONS_LEDGER_PATH),
            "rules_sha256": sha256_file(repository_root / RULES_CATALOG_PATH),
            "review_register_sha256": sha256_file(register_path),
            "vdpv_lineage_groups_sha256": sha256_file(repository_root / LINEAGE_GROUPS_PATH),
            "vdpv_lineage_reconciliation_sha256": sha256_file(
                repository_root / LINEAGE_RECONCILIATION_PATH
            ),
        },
        "row_counts": dict(row_counts),
        "decision_applications": dict(application_tally),
        "completeness": {
            "canonical_columns": len(CANONICAL_COLUMNS),
            "transported": len(TRANSPORTED_COLUMNS),
            "projected": sum(
                1 for e in coverage.values() if str(e["source"]).endswith("projected")
            ),
            "pending": sorted(PENDING_COLUMNS),
            "columns_with_declined_cells": {
                name: entry["declined"]
                for name, entry in sorted(coverage.items())
                if entry["declined"]
            },
            "reading_a_blank_cell": (
                "A blank is not a claim that the value is absent in nature. It is either a value a "
                "rule chose (a locality that would repeat admin1) or a cell no rule could decide. "
                "audit/projection_provenance.tsv.gz carries unresolved_reason per cell and "
                "curation/curation_queue.tsv groups the undecided ones into questions."
            ),
        },
        "column_coverage": coverage,
    }
    path = output_dir / BUILD_MANIFEST_RELATIVE
    path.parent.mkdir(parents=True, exist_ok=True)
    with deterministic_text_writer(path) as handle:
        handle.write(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
