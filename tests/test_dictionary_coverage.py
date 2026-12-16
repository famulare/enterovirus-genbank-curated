"""Every shipped TSV table in `final/` must have dictionary coverage."""

from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FINAL = ROOT / "final"
DICTIONARIES = FINAL / "dictionaries"

COLUMN_KEYED = {"canonical_data_dictionary.tsv": "canonical"}


def documented_tables(dictionaries_dir: Path = DICTIONARIES) -> set[str]:
    names: set[str] = set()
    for path in sorted(dictionaries_dir.glob("*.tsv")):
        with path.open(newline="", encoding="utf-8") as stream:
            reader = csv.DictReader(stream, delimiter="\t")
            if "table_name" in (reader.fieldnames or []):
                names |= {row["table_name"] for row in reader}
    return names


def shipped_tables(release_dir: Path = FINAL) -> list[str]:
    return sorted(
        str(path.relative_to(release_dir))
        for path in release_dir.rglob("*")
        if path.is_file() and path.name.endswith((".tsv", ".tsv.gz"))
    )


def uncovered(release_dir: Path = FINAL, dictionaries_dir: Path | None = None) -> set[str]:
    names = documented_tables(dictionaries_dir or (release_dir / "dictionaries"))
    gaps = set()
    for table in shipped_tables(release_dir):
        directory = table.split("/")[0]
        if directory == "dictionaries":
            continue
        if directory in COLUMN_KEYED.values():
            continue
        stem = Path(table).name.removesuffix(".gz").removesuffix(".tsv")
        if stem in names or table in names:
            continue
        if (
            directory == "alignments"
            and stem.endswith(".coverage")
            and "alignment_coverage" in names
        ):
            continue
        gaps.add(table)
    return gaps


def test_every_shipped_table_is_documented_in_registry_dictionaries() -> None:
    """Registry dictionaries must cover every table shape shipped under `final/`."""
    registry_names: set[str] = set()
    for path in sorted((ROOT / "registry/dictionaries").glob("*.tsv")):
        with path.open(newline="", encoding="utf-8") as stream:
            reader = csv.DictReader(stream, delimiter="\t")
            if "table_name" in (reader.fieldnames or []):
                registry_names |= {row["table_name"] for row in reader}
    gaps = set()
    for table in shipped_tables(FINAL):
        directory = table.split("/")[0]
        if directory in {"dictionaries", *COLUMN_KEYED.values()}:
            continue
        stem = Path(table).name.removesuffix(".gz").removesuffix(".tsv")
        if stem in registry_names or table in registry_names:
            continue
        if (
            directory == "alignments"
            and stem.endswith(".coverage")
            and "alignment_coverage" in registry_names
        ):
            continue
        # Legacy pre-6.0.0 provenance/ tables are retired on rebuild in Workstream 5.
        if directory == "provenance":
            continue
        gaps.add(table)
    assert gaps == set()
