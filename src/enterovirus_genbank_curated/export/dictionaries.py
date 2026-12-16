"""Generate the four release data dictionaries with build-measured counts and dependencies.

Per-column prose lives in `registry/dictionaries/`; row counts, non-empty counts, and
`input_dependencies` are measured directly from the build output so dictionary metadata cannot
drift from the shipped tables.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from enterovirus_genbank_curated.contracts import CANONICAL_COLUMNS, ContractError
from enterovirus_genbank_curated.export.source import write_tsv

REGISTRY_DIR = "registry/dictionaries"
CANONICAL_FIELDS_PATH = f"{REGISTRY_DIR}/canonical_fields.tsv"
AUDIT_FIELDS_PATH = f"{REGISTRY_DIR}/audit_fields.tsv"
SOURCE_FIELDS_PATH = f"{REGISTRY_DIR}/source_fields.tsv"
VOCABULARIES_PATH = f"{REGISTRY_DIR}/controlled_vocabularies.tsv"

CANONICAL_RELATIVE = "dictionaries/canonical_data_dictionary.tsv"
AUDIT_RELATIVE = "dictionaries/audit_data_dictionary.tsv"
SOURCE_RELATIVE = "dictionaries/source_schema_dictionary.tsv"
VOCABULARIES_RELATIVE = "dictionaries/controlled_vocabularies.tsv"

CANONICAL_PROSE_COLUMNS = (
    "column_name", "definition", "logical_type", "physical_type", "nullable", "key_role",
    "controlled_vocabulary", "missing_value_semantics", "unit", "source_or_curated", "derivation",
    "example",
)
CANONICAL_DICT_COLUMNS = (
    *CANONICAL_PROSE_COLUMNS,
    "input_dependencies",
    "nonempty_count",
    "row_count",
)

# Literal upstream input classes for the 12 transported canonical columns.
TRANSPORTED_INPUT_DEPENDENCIES: Mapping[str, str] = {
    "accession": "record",
    "version": "record",
    "sequence_sha256": "sequence",
    "sequence_length_nt": "sequence",
    "ncbi_taxid": "record",
    "organism_name": "record",
    "isolate_name": "qualifier",
    "strain_name": "qualifier",
    "host_name": "qualifier",
    "country": "qualifier",
    "admin1": "qualifier",
    "biosample_accession": "record",
}

_SOURCE_PREFIX_TO_DEPENDENCY: Mapping[str, str] = {
    "qualifier:": "qualifier",
    "record:": "record",
    "evidence:": "sequence_evidence",
    "identifier:": "identifier",
    "derived:": "derived",
    "ledger:": "ledger",
}

# Tables documented in `audit_fields.tsv` whose files are carried or assembled outside
# `build-metadata` (alignments coverage sidecars and release_file_manifest).
EXTERNAL_AUDIT_TABLES = frozenset({"alignment_coverage", "release_file_manifest"})

TABLE_PROSE_COLUMNS = (
    "table_name", "column_name", "definition", "logical_type", "physical_type", "nullable",
    "key_role",
)
TABLE_DICT_COLUMNS = (*TABLE_PROSE_COLUMNS, "row_count")

VOCABULARY_COLUMNS = ("field", "value", "definition")


def read_declared(path: Path, columns: Sequence[str]) -> list[dict[str, str]]:
    """A registry dictionary table, requiring its declared header exactly.

    Hand-parsed rather than through `csv`, for the same reason `registry/decisions.tsv` is: what
    these files are worth is that `cut -f2` and a spreadsheet import agree, and a quoted field would
    break the naive tools silently. A tab inside a definition is a hard error, not an escape.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ContractError(f"cannot read {path}: {exc}") from exc
    if '"' in text:
        raise ContractError(
            f"{path} contains a double quote, so some field is escaped and naive tab-splitting is "
            f"no longer safe; use typographic quotes in dictionary prose"
        )
    lines = text.rstrip("\n").split("\n")
    if tuple(lines[0].split("\t")) != tuple(columns):
        raise ContractError(f"{path} header is {lines[0].split(chr(9))}, not {list(columns)}")
    out: list[dict[str, str]] = []
    for number, line in enumerate(lines[1:], start=2):
        fields = line.split("\t")
        if len(fields) != len(columns):
            raise ContractError(
                f"{path}:{number} has {len(fields)} fields, not {len(columns)}"
            )
        out.append(dict(zip(columns, fields, strict=True)))
    return out


def _dependency_class(source_field: str) -> str:
    if not source_field:
        return ""
    if source_field == "review_register":
        return "review_register"
    for prefix, label in _SOURCE_PREFIX_TO_DEPENDENCY.items():
        if source_field.startswith(prefix):
            return label
    raise ContractError(f"cannot classify provenance source_field {source_field!r}")


def measure_input_dependencies(
    provenance: Sequence[Mapping[str, str]],
) -> dict[str, str]:
    """Compute build-measured `input_dependencies` per canonical column."""
    observed: dict[str, set[str]] = {}
    for row in provenance:
        dep = _dependency_class(row.get("source_field", ""))
        if dep:
            observed.setdefault(row["canonical_field"], set()).add(dep)
    dependencies: dict[str, str] = {}
    for column in CANONICAL_COLUMNS:
        if column in observed:
            dependencies[column] = ";".join(sorted(observed[column]))
        elif column in TRANSPORTED_INPUT_DEPENDENCIES:
            dependencies[column] = TRANSPORTED_INPUT_DEPENDENCIES[column]
        else:
            dependencies[column] = ""
    return dependencies


def canonical_dictionary_rows(
    declared: Sequence[Mapping[str, str]],
    rows: Sequence[Mapping[str, str]],
    provenance: Sequence[Mapping[str, str]] = (),
) -> list[dict[str, str]]:
    """One row per canonical column, with `input_dependencies` and `nonempty_count` measured."""
    prose = {row["column_name"]: row for row in declared}
    undocumented = [column for column in CANONICAL_COLUMNS if column not in prose]
    if undocumented:
        raise ContractError(
            f"these canonical columns have no dictionary entry: {undocumented}. A shipped column "
            f"with no definition is a column nobody can read."
        )
    orphaned = sorted(set(prose) - set(CANONICAL_COLUMNS))
    if orphaned:
        raise ContractError(
            f"{CANONICAL_FIELDS_PATH} documents columns the canonical table does not have: "
            f"{orphaned}"
        )
    dependencies = measure_input_dependencies(provenance)
    total = len(rows)
    return [
        {
            **{name: prose[column][name] for name in CANONICAL_PROSE_COLUMNS},
            "input_dependencies": dependencies[column],
            "nonempty_count": str(sum(1 for row in rows if row.get(column, ""))),
            "row_count": str(total),
        }
        for column in CANONICAL_COLUMNS
    ]


def table_dictionary_rows(
    declared: Sequence[Mapping[str, str]],
    shapes: Mapping[str, tuple[Sequence[str], int]],
    where: str,
    *,
    optional_tables: frozenset[str] = frozenset(),
) -> list[dict[str, str]]:
    """Per-table column documentation plus that table's measured row count."""
    documented = {(row["table_name"], row["column_name"]) for row in declared}
    documented_tables = {row["table_name"] for row in declared}
    missing_tables = sorted(set(shapes) - documented_tables)
    extra_tables = sorted(documented_tables - set(shapes) - optional_tables)
    if missing_tables or extra_tables:
        raise ContractError(
            f"{where} documents tables {extra_tables} that are not written and omits "
            f"{missing_tables} that are"
        )
    gaps = sorted(
        (table, column)
        for table, (columns, _) in shapes.items()
        for column in columns
        if (table, column) not in documented
    )
    if gaps:
        raise ContractError(f"{where} has no entry for these written columns: {gaps}")
    stale = sorted(
        (table, column)
        for table, column in documented
        if table in shapes and column not in shapes[table][0]
    )
    if stale:
        raise ContractError(f"{where} documents columns that are not written: {stale}")
    return [
        {
            **{name: row[name] for name in TABLE_PROSE_COLUMNS},
            "row_count": str(shapes[row["table_name"]][1]) if row["table_name"] in shapes else "",
        }
        for row in declared
    ]


def source_table_shapes(
    tables: Mapping[str, Sequence[Mapping[str, str]]],
) -> dict[str, tuple[Sequence[str], int]]:
    """`(columns, rows)` per normalized source table, from the parser's own declaration.

    `TABLE_COLUMNS` is what the writer uses, so reading the shape from the same place means a table
    gaining a column cannot leave its dictionary entry behind — the check in
    `table_dictionary_rows` fires instead.
    """
    from enterovirus_genbank_curated.genbank.parse import TABLE_COLUMNS

    return {name: (TABLE_COLUMNS[name], len(tables[name])) for name in TABLE_COLUMNS}


def written_audit_shapes(output_dir: Path) -> dict[str, tuple[Sequence[str], int]]:
    """`(columns, rows)` per written audit, curation, and reference-region table."""
    import csv
    import gzip

    from enterovirus_genbank_curated.export.release import BUILD_ARTIFACT_RELATIVES

    csv.field_size_limit(1 << 30)
    shapes: dict[str, tuple[Sequence[str], int]] = {}
    prefixes = ("audit/", "curation/", "alignments/")
    for relative in BUILD_ARTIFACT_RELATIVES:
        if not relative.startswith(prefixes) or not relative.endswith((".tsv", ".tsv.gz")):
            continue
        path = output_dir / relative
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "rt", encoding="utf-8", newline="") as handle:  # type: ignore[operator]
            reader = csv.DictReader(handle, delimiter="\t")
            shapes[path.name.split(".")[0]] = (
                tuple(reader.fieldnames or ()),
                sum(1 for _ in reader),
            )
    return shapes


def write_dictionaries(
    repository_root: Path,
    output_dir: Path,
    canonical_rows: Sequence[Mapping[str, str]],
    source_shapes: Mapping[str, tuple[Sequence[str], int]],
    audit_shapes: Mapping[str, tuple[Sequence[str], int]],
    provenance: Sequence[Mapping[str, str]] = (),
) -> dict[str, int]:
    """Write all four dictionaries. Returns row counts for the build manifest."""
    canonical = canonical_dictionary_rows(
        read_declared(repository_root / CANONICAL_FIELDS_PATH, CANONICAL_PROSE_COLUMNS),
        canonical_rows,
        provenance,
    )
    write_tsv(output_dir / CANONICAL_RELATIVE, CANONICAL_DICT_COLUMNS, canonical)

    source = table_dictionary_rows(
        read_declared(repository_root / SOURCE_FIELDS_PATH, TABLE_PROSE_COLUMNS),
        source_shapes,
        SOURCE_FIELDS_PATH,
    )
    write_tsv(output_dir / SOURCE_RELATIVE, TABLE_DICT_COLUMNS, source)

    audit = table_dictionary_rows(
        read_declared(repository_root / AUDIT_FIELDS_PATH, TABLE_PROSE_COLUMNS),
        audit_shapes,
        AUDIT_FIELDS_PATH,
        optional_tables=EXTERNAL_AUDIT_TABLES,
    )
    write_tsv(output_dir / AUDIT_RELATIVE, TABLE_DICT_COLUMNS, audit)

    vocabularies = read_declared(repository_root / VOCABULARIES_PATH, VOCABULARY_COLUMNS)
    write_tsv(output_dir / VOCABULARIES_RELATIVE, VOCABULARY_COLUMNS, vocabularies)

    return {
        "canonical_dictionary_rows": len(canonical),
        "source_dictionary_rows": len(source),
        "audit_dictionary_rows": len(audit),
        "controlled_vocabulary_rows": len(vocabularies),
    }
