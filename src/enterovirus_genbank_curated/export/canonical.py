"""Assemble and write the 28-column canonical metadata table and FASTA payload.

Every canonical column is either transported (`derive/metadata.py`, 12 columns) or projected by an
active rule (`derive/`, 16 columns). A blank cell is either a determined blank or a rule decline;
`audit/projection_provenance.tsv.gz` distinguishes the two via `evidence_basis` and
`unresolved_reason`.
"""

from __future__ import annotations

import gzip
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from enterovirus_genbank_curated.contracts import CANONICAL_COLUMNS, ContractError
from enterovirus_genbank_curated.derive.metadata import PENDING_COLUMNS, TRANSPORTED_COLUMNS
from enterovirus_genbank_curated.export.source import deterministic_text_writer, write_tsv

CANONICAL_RELATIVE = "canonical/sequence_metadata.tsv.gz"
SEQUENCES_RELATIVE = "canonical/sequences.fasta.gz"
CURATION_STATUS_COLUMN = "curation_status"
VOUCHED = "vouched"
FASTA_WRAP = 70


def assemble_canonical_rows(
    transport: Iterable[Mapping[str, str]], provenance: Iterable[Mapping[str, str]]
) -> list[dict[str, str]]:
    """One 26-column row per carved record, transported values plus projected values.

    A declined projection contributes nothing — the cell stays blank — because a declined cell has
    no value by definition. `RuleOutcome.__post_init__` already guarantees an unresolved outcome
    carries no value, so this cannot silently drop one that did.
    """
    projected: dict[str, dict[str, str]] = {}
    for row in provenance:
        if row["canonical_field"] not in CANONICAL_COLUMNS:
            raise ContractError(
                f"rule {row['winning_rule_id']} projects {row['canonical_field']!r}, which is not "
                f"a canonical column; its values would land in no column at all"
            )
        if row.get("unresolved_reason"):
            continue
        projected.setdefault(row["version"], {})[row["canonical_field"]] = row["final_value"]

    rows: list[dict[str, str]] = []
    for source in transport:
        row = dict.fromkeys(CANONICAL_COLUMNS, "")
        row.update({c: source[c] for c in TRANSPORTED_COLUMNS})
        row.update(projected.get(source["version"], {}))
        rows.append(row)
    return rows


def assert_every_column_is_accounted_for(rows: list[dict[str, str]]) -> dict[str, int]:
    """Every canonical column is transported, projected, or declared pending. Returns fill counts.

    Without this a column dropped from the rule catalog would ship as 24,285 blanks and look like a
    column whose values happen to be empty.
    """
    filled = {c: sum(1 for row in rows if row[c]) for c in CANONICAL_COLUMNS}
    unexplained = [
        c
        for c in CANONICAL_COLUMNS
        if not filled[c] and c not in TRANSPORTED_COLUMNS and c not in PENDING_COLUMNS
    ]
    if unexplained:
        raise ContractError(
            f"these canonical columns are blank on every row and are neither transported nor "
            f"declared pending: {unexplained}. A column cannot become empty by being forgotten."
        )
    return filled


def write_canonical_table(
    output_dir: Path,
    rows: list[dict[str, str]],
    sequences: Mapping[str, str],
) -> dict[str, Any]:
    """Write the canonical metadata table and FASTA payload."""
    assert_every_column_is_accounted_for(rows)
    write_tsv(output_dir / CANONICAL_RELATIVE, CANONICAL_COLUMNS, rows)
    vouched_count = sum(1 for row in rows if row[CURATION_STATUS_COLUMN] == VOUCHED)

    missing = [row["version"] for row in rows if row["version"] not in sequences]
    if missing:
        raise ContractError(
            f"{len(missing)} carved records have no sequence to write ({missing[:5]}); the FASTA "
            f"payload and the metadata table must cover the same records exactly"
        )
    path = output_dir / SEQUENCES_RELATIVE
    path.parent.mkdir(parents=True, exist_ok=True)
    with deterministic_text_writer(path) as handle:
        for row in rows:
            sequence = sequences[row["version"]]
            handle.write(f">{row['version']}\n")
            for start in range(0, len(sequence), FASTA_WRAP):
                handle.write(sequence[start : start + FASTA_WRAP] + "\n")
    return {
        "canonical_rows": len(rows),
        "vouched_records": vouched_count,
        "provisional_records": len(rows) - vouched_count,
    }


def read_canonical_table(output_dir: Path) -> list[dict[str, str]]:
    """Read a written canonical table back, requiring the declared header exactly."""
    import csv

    path = output_dir / CANONICAL_RELATIVE
    try:
        with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_MINIMAL)
            if tuple(reader.fieldnames or ()) != CANONICAL_COLUMNS:
                raise ContractError(f"{path} header is {reader.fieldnames}, not CANONICAL_COLUMNS")
            return list(reader)
    except OSError as exc:
        raise ContractError(f"cannot read {path}: {exc}") from exc
