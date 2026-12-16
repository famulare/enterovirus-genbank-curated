"""Source-layer parity, guarded build runner, declared declines, and shipped release paths."""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

from enterovirus_genbank_curated.build import build_metadata_layer, build_source_layer
from enterovirus_genbank_curated.contracts import ContractError, sha256_file
from enterovirus_genbank_curated.export.metadata import read_projection_provenance
from enterovirus_genbank_curated.inventory import source_hashes

SHIPPED_SOURCE_DIR = "final/source"
SHIPPED_CANONICAL_METADATA = "final/canonical/sequence_metadata.tsv.gz"
SHIPPED_CANONICAL_FASTA = "final/canonical/sequences.fasta.gz"
SHIPPED_RECORD_DISPOSITION = "final/audit/record_disposition.tsv.gz"
SHIPPED_SOURCE_FEATURES = "final/source/normalized_tsv/features.tsv.gz"
SHIPPED_SOURCE_FEATURE_PARTS = "final/source/normalized_tsv/feature_location_parts.tsv.gz"
SHIPPED_SOURCE_FEATURE_QUALIFIERS = "final/source/normalized_tsv/feature_qualifiers.tsv.gz"

VERSION_COLUMN = "version"
GUARD_PASS_MARKER = "undeclared-input guard: PASS"

UNRESOLVED_PARTITION_ROWS = 0
UNRESOLVED_SPECIMEN_ROWS = 12617
UNRESOLVED_ORIGIN_ROWS = 4969
UNRESOLVED_STREAM_ROWS = 18356
UNRESOLVED_ENGINEERED_ROWS = 0
UNRESOLVED_TYPE_ROWS = 1465
UNRESOLVED_CLASSIFICATION_ROWS = 461
UNRESOLVED_LINEAGE_ROWS = 9
UNRESOLVED_LINEAGE_STATUS_ROWS = 0

EXPECTED_LINEAGE_STATUS_COUNTS = {
    "grouped": 2523,
    "singleton": 220,
    "unresolved": 9,
    "not_applicable": 21553,
}

DECLARED_DECLINES = {
    "virus_group": UNRESOLVED_PARTITION_ROWS,
    "curation_status": UNRESOLVED_PARTITION_ROWS,
    "specimen_type": UNRESOLVED_SPECIMEN_ROWS,
    "sample_origin": UNRESOLVED_ORIGIN_ROWS,
    "surveillance_stream": UNRESOLVED_STREAM_ROWS,
    "engineered_or_construct": UNRESOLVED_ENGINEERED_ROWS,
    "virus_type": UNRESOLVED_TYPE_ROWS,
    "poliovirus_classification": UNRESOLVED_CLASSIFICATION_ROWS,
    "vdpv_lineage_group": UNRESOLVED_LINEAGE_ROWS,
    "vdpv_lineage_group_status": UNRESOLVED_LINEAGE_STATUS_ROWS,
}


def run_guarded_build(repository_root: Path, verb: str, output_dir: Path) -> None:
    """Run one build verb in a guarded child process and require the guard pass marker."""
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "enterovirus_genbank_curated.cli",
            verb,
            "--repository-root",
            str(repository_root),
            "--output",
            str(output_dir),
            "--guard-inputs",
        ],
        capture_output=True,
        text=True,
        cwd=repository_root,
        timeout=1800,
        check=False,
    )
    combined = result.stdout + result.stderr
    if result.returncode != 0:
        raise ContractError(f"guarded `evgc {verb}` failed:\n{combined}")
    if GUARD_PASS_MARKER not in result.stdout:
        raise ContractError(
            f"guarded `evgc {verb}` exited 0 without reporting {GUARD_PASS_MARKER!r}:\n{combined}"
        )


def compare_source_to_release(repository_root: Path, built_dir: Path) -> dict[str, str]:
    """Check each regenerated source file against its approved digest."""
    declared = source_hashes(repository_root)
    results: dict[str, str] = {}
    for relative, expected in sorted(declared.items()):
        built = built_dir / Path(relative).relative_to("source")
        shipped = repository_root / SHIPPED_SOURCE_DIR / Path(relative).relative_to("source")
        if not built.is_file():
            results[relative] = f"not produced by the build: {built}"
            continue
        built_hash = sha256_file(built)
        if built_hash != expected:
            results[relative] = f"rebuilt sha256 {built_hash} != pinned {expected}"
            continue
        if not shipped.is_file():
            results[relative] = f"shipped artifact missing: {shipped}"
            continue
        shipped_hash = sha256_file(shipped)
        if shipped_hash != expected:
            results[relative] = (
                f"shipped artifact does not match its pinned hash ({shipped_hash} != {expected})"
            )
            continue
        results[relative] = "match"
    return results


def verify_source_parity(repository_root: Path, *, guarded: bool = False) -> dict[str, str]:
    """Rebuild the source layer and compare it against the approved inventory."""
    with tempfile.TemporaryDirectory(prefix="evgc-parity-") as scratch:
        if guarded:
            run_guarded_build(repository_root, "build-source", Path(scratch))
        else:
            build_source_layer(repository_root, Path(scratch), relational=True)
        results = compare_source_to_release(repository_root, Path(scratch))

    mismatches = {k: v for k, v in results.items() if v != "match"}
    if mismatches:
        detail = "; ".join(f"{k}: {v}" for k, v in sorted(mismatches.items()))
        raise ContractError(f"source layer does not reproduce the shipped release — {detail}")
    return results


def count_declines(provenance: list[dict[str, str]]) -> dict[str, int]:
    """Declined cells per canonical field over one build's projection provenance."""
    counts: dict[str, int] = {}
    for row in provenance:
        if row["unresolved_reason"]:
            field = row["canonical_field"]
            counts[field] = counts.get(field, 0) + 1
    return counts


def verify_metadata_declines(
    repository_root: Path, *, guarded: bool = False
) -> dict[str, int]:
    """Rebuild the metadata layer and require its declines to match `DECLARED_DECLINES`."""
    with tempfile.TemporaryDirectory(prefix="evgc-declines-") as scratch:
        if guarded:
            run_guarded_build(repository_root, "build-metadata", Path(scratch))
            provenance = read_projection_provenance(Path(scratch))
        else:
            provenance = build_metadata_layer(repository_root, Path(scratch)).provenance

    counts = count_declines(list(provenance))
    observed = {field: counts.get(field, 0) for field in DECLARED_DECLINES}
    undeclared = {f: n for f, n in counts.items() if f not in DECLARED_DECLINES and n}
    if undeclared:
        raise ContractError(
            f"fields declined that no count is declared for: {sorted(undeclared)}"
        )
    if observed != DECLARED_DECLINES:
        differing = {
            f: (observed[f], DECLARED_DECLINES[f])
            for f in DECLARED_DECLINES
            if observed[f] != DECLARED_DECLINES[f]
        }
        detail = "; ".join(
            f"{f}: built {b}, declared {d}" for f, (b, d) in sorted(differing.items())
        )
        raise ContractError(f"declined-cell counts moved — {detail}")
    return observed
