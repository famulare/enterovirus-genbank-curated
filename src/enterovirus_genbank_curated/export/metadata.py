"""Read back written TSV.gz artifacts for guarded verification runs."""

from __future__ import annotations

import csv
import gzip
from pathlib import Path

from enterovirus_genbank_curated.contracts import ContractError


def read_written_tsv(path: Path, columns: tuple[str, ...]) -> list[dict[str, str]]:
    """Read back an artifact written by this package, requiring the declared header exactly."""
    try:
        with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_MINIMAL)
            if tuple(reader.fieldnames or ()) != columns:
                raise ContractError(
                    f"{path} header is {reader.fieldnames}, not the declared columns {columns}"
                )
            return list(reader)
    except OSError as exc:
        raise ContractError(f"cannot read {path}: {exc}") from exc


def read_projection_provenance(output_dir: Path) -> list[dict[str, str]]:
    """Read `audit/projection_provenance.tsv.gz` from a build output directory."""
    from enterovirus_genbank_curated.export.audit import (
        PROVENANCE_OUTPUT_COLUMNS,
        PROVENANCE_RELATIVE,
    )

    return read_written_tsv(output_dir / PROVENANCE_RELATIVE, PROVENANCE_OUTPUT_COLUMNS)
