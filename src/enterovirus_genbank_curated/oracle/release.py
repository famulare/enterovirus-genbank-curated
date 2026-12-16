"""Read the shipped release and verify its contracts against raw_manifest and Git."""

from __future__ import annotations

import csv
import gzip
from pathlib import Path
from typing import Any

from enterovirus_genbank_curated.contracts import (
    ContractError,
    load_raw_manifest,
    validate_contract_shape,
    verify_raw_input,
)
from enterovirus_genbank_curated.inventory import verify_release
from enterovirus_genbank_curated.registry.rules import validate_rule_catalog

BUILD_MANIFEST_PATH = "final/audit/build_manifest.json"
CURATION_STATUS_COLUMN = "curation_status"


def read_tsv_gz(path: Path) -> tuple[list[str], list[list[str]]]:
    """Read a shipped TSV.gz with `csv.QUOTE_MINIMAL`, requiring a non-empty header."""
    try:
        with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
            reader = csv.reader(handle, delimiter="\t", quoting=csv.QUOTE_MINIMAL)
            rows = list(reader)
    except OSError as exc:
        raise ContractError(f"cannot read {path}: {exc}") from exc
    if not rows:
        raise ContractError(f"{path} is empty")
    return rows[0], rows[1:]


def verify_release_baseline(
    repository_root: Path, raw_manifest: dict[str, Any], *, approved_rev: str = "HEAD"
) -> None:
    """Verify `raw/` and the working-tree `final/` against `approved_rev` (default `HEAD`)."""
    verify_raw_input(repository_root, raw_manifest)
    verify_release(
        repository_root,
        repository_root / "final",
        approved_rev=approved_rev,
        check_build_manifest=True,
    )


def validate_contracts(repository_root: Path, *, verify_baseline: bool = True) -> None:
    """Validate schemas, rules, raw manifest, and optionally the shipped release."""
    validate_contract_shape(repository_root)
    validate_rule_catalog(repository_root)
    if verify_baseline:
        raw_manifest = load_raw_manifest(repository_root)
        verify_release_baseline(repository_root, raw_manifest)
