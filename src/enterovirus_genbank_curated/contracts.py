"""Repository contract *shape* validation, and the curation ledger's contract.

Two things are validated across two modules, and the split is load-bearing:

* *Contract shape* — here. The JSON Schemas and the active parity specification are well-formed,
  internally consistent, and declare nothing undeclared. **Nothing in this module reads `final/`.**
* *Baseline verification* — `oracle/release.py`. The parity specification actually describes the
  release that ships in this repository: hashes are recomputed, rows are counted, and the frozen raw
  archive is authenticated against the release's own build manifest.

Without the second half the parity contract would be self-certifying: a wrong hash or a wrong
row count would sit in the parity spec and never be contradicted by anything. It lives in `oracle/`
rather than here because `build.py` imports this module, so a release read on this side of the line
would be reachable from every build — which is the property `docs/pipeline.md` boundary 1 forbids.

The composed verb behind `evgc validate-contracts` is `oracle.release.validate_contracts`, which
calls `validate_contract_shape` below and then verifies the baseline.

The active baseline is **2.4.1**. `releases/2.1.5/parity.json` and `releases/2.3.0/parity.json`
are retained as the historical record of superseded public releases and are **no longer verified
against the tree** — there is only one `final/`, and once it holds 2.4.1 bytes a spec describing an
earlier release cannot be satisfied by it. Each retired release remains immutable in git history
(2.1.5 at `82f2966`; 2.3.0 at `edbacc6`..`134f899`, the four-commit refresh that retargeted it).

Which specs are retired is recorded in the paragraph above and nowhere in code. A
`HISTORICAL_PARITY_SPEC_PATHS` tuple used to carry the same list, read by nothing and documented as
read by nothing; it was removed on 2026-07-30. A constant that exists only to be prose is prose.

`BASELINE_RELEASE` below is a hardcoded literal on purpose, and `validate_parity_spec` compares
the spec against it rather than trusting the spec's own `baseline_release` field. Reading the
version out of the spec would make retargeting the oracle a data edit instead of a code edit,
which is the self-certification failure this module exists to prevent. Moving the baseline should
require changing this constant deliberately.
"""

from __future__ import annotations

import csv
import datetime
import hashlib
import json
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DECISIONS_SCHEMA_PATH = "registry/schemas/decisions.schema.json"
DECISIONS_LEDGER_PATH = "registry/decisions.tsv"
RULES_SCHEMA_PATH = "registry/schemas/rules.schema.json"
LINEAGE_GROUPS_SCHEMA_PATH = "registry/schemas/vdpv_lineage_groups.schema.json"
LINEAGE_GROUPS_PATH = "registry/vdpv_lineage_groups.tsv"
LINEAGE_RECONCILIATION_SCHEMA_PATH = "registry/schemas/vdpv_lineage_reconciliation.schema.json"
LINEAGE_RECONCILIATION_PATH = "registry/vdpv_lineage_reconciliation.tsv"

LINEAGE_GROUPS_SCHEMA_TITLE = "VDPV lineage group catalog record"
LINEAGE_RECONCILIATION_SCHEMA_TITLE = "VDPV lineage phylogenetic reconciliation record"

LINEAGE_GROUPS_COLUMNS = (
    "lineage_group_id",
    "serotype",
    "status",
    "superseded_by",
    "event_type",
    "gpln_emergence_group",
    "primary_country",
    "countries_spanned",
    "event_first_year",
    "event_last_year",
    "display_label",
    "key_evidence_references",
    "phylogenetic_basis",
    "notes",
)

LINEAGE_RECONCILIATION_COLUMNS = (
    "accession",
    "version",
    "serotype",
    "poliovirus_classification",
    "vdpv_lineage_group",
    "vdpv_lineage_group_status",
    "vp1_unambiguous_nt",
    "p1_unambiguous_nt",
    "primary_tree_extra_tips",
    "primary_tree_support",
    "masked_tree_extra_tips",
    "masked_tree_support",
    "pos3_tree_extra_tips",
    "pos3_tree_support",
    "p1_tree_n",
    "p1_tree_extra_tips",
    "p1_tree_support",
    "exact_vp1_cluster_id",
    "specimen_replicate_group",
    "reconciliation_action",
    "notes",
)

DECISION_COLUMNS = (
    "decision_id",
    "decision_type",
    "subject_key",
    "accession",
    "field_name",
    "new_value",
    "reason",
    "evidence_reference",
    "confirmed_by",
    "source_artifact",
    "status",
    "effective_from",
    "effective_through",
    "notes",
)

# Shipped 2.4.1 26-column prefix, preserved so `oracle/parity.py` compares the shared columns
# against the immutable 2.4.1 baseline while the current release appends additive columns at the
# suffix (`vdpv_lineage_group`, `vdpv_lineage_group_status` since release 5.5.0).
BASELINE_CANONICAL_COLUMNS = (
    "accession",
    "version",
    "sequence_sha256",
    "sequence_length_nt",
    "sequence_scope",
    "ncbi_taxid",
    "organism_name",
    "virus_group",
    "virus_type",
    "poliovirus_classification",
    "curation_status",
    "isolate_name",
    "strain_name",
    "host_name",
    "sample_origin",
    "surveillance_stream",
    "specimen_type",
    "collection_date",
    "collection_date_precision",
    "collection_year_earliest",
    "collection_year_latest",
    "country",
    "admin1",
    "locality",
    "engineered_or_construct",
    "biosample_accession",
)

# Current canonical column order of `canonical/sequence_metadata.tsv.gz`. Declared here rather than
# read from the release, so a column appearing or moving upstream is a code change. It lives with
# the other declared schemas rather than in `derive/metadata.py` because both the transport and the
# rule catalog need it, and routing it through the transport made `registry` and `derive` circular.
CANONICAL_COLUMNS = (
    *BASELINE_CANONICAL_COLUMNS,
    "vdpv_lineage_group",
    "vdpv_lineage_group_status",
)

LEDGER_SORT_COLUMNS = ("decision_type", "subject_key", "field_name", "decision_id")
ACTIVE_STATUS = "active"

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")

# Measured from the shipped 2.4.1 release, not derived from earlier figures. For the record:
# 2.1.5 shipped 25727 / 24546 / 10086 / 14460 / 2753 / 25; 2.3.0 shipped 25727 / 24301 / 10084 /
# 14217 / 2800 / 28 (245 canonical records removed between 2.1.5 and 2.3.0, none added, so
# source_records did not move). Neither 2.4.0 nor 2.4.1 changes any row in or out of the corpus or
# any sequence -- both are classification/origin/reference_label text edits on already-shipped
# records, so all four population counts here are identical to 2.3.0's. manual_decisions moves
# 2800 (2.3.0, last public baseline) -> 2912 (2.4.1): +97 from 2.4.0's 19-record K1-K3 fix (2.4.0
# itself was never a public baseline -- it shipped privately with a defective provenance stamp,
# see docs/decision-log.md in the private repo) and a further +15 from 2.4.1's own fix to 11 of
# those same records (3 regressed or left inconsistent by 2.4.0, plus the 2,643nt/JC0131xx twins
# it never touched).
RAW_MANIFEST_PATH = "raw/raw_manifest.json"
RAW_MANIFEST_REQUIRED_KEYS = frozenset(
    {
        "archive",
        "archive_sha256",
        "archive_member",
        "uncompressed_bytes",
        "uncompressed_sha256",
        "record_count",
        "retrieval_date",
        "genbank_query",
    }
)
HASH_SCOPES = frozenset({"file_bytes", "logical_content"})


class ContractError(ValueError):
    """Raised when a repository contract is invalid."""


@dataclass(frozen=True)
class LedgerSummary:
    rows: int
    active_rows: int


@dataclass(frozen=True)
class DecisionContract:
    """The ledger contract, derived from the JSON Schema rather than restated in code."""

    columns: tuple[str, ...]
    non_blank_columns: frozenset[str]
    patterns: tuple[tuple[str, re.Pattern[str]], ...]
    enums: tuple[tuple[str, frozenset[str]], ...]
    # `(field_name value, column, pattern)`: the shape one registry field requires of another
    # column, read from the schema's `allOf` conditionals rather than restated here. An
    # unconditional pattern on `new_value` cannot express this, because that one column carries
    # the values of every registry field.
    conditional_patterns: tuple[tuple[str, str, re.Pattern[str]], ...] = ()


def load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ContractError(f"cannot read JSON contract {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ContractError(f"JSON contract must contain an object: {path}")
    return value


def require_exact_keys(value: dict[str, Any], expected: frozenset[str], label: str) -> None:
    actual = set(value)
    missing = sorted(expected - actual)
    undeclared = sorted(actual - expected)
    if missing or undeclared:
        raise ContractError(f"{label}: missing keys {missing}, undeclared keys {undeclared}")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1 << 20), b""):
                digest.update(chunk)
    except OSError as exc:
        raise ContractError(f"cannot hash {path}: {exc}") from exc
    return digest.hexdigest()


def validate_schema_document(path: Path, *, required_title: str) -> dict[str, Any]:
    schema = load_json(path)
    if schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
        raise ContractError(f"{path} must use JSON Schema draft 2020-12")
    if schema.get("title") != required_title:
        raise ContractError(f"{path} title must be {required_title!r}")
    if schema.get("type") != "object":
        raise ContractError(f"{path} root type must be object")
    if schema.get("additionalProperties") is not False:
        raise ContractError(f"{path} must reject undeclared properties")
    required = schema.get("required")
    properties = schema.get("properties")
    if not isinstance(required, list) or not required:
        raise ContractError(f"{path} must declare required properties")
    if not isinstance(properties, dict):
        raise ContractError(f"{path} must declare properties")
    missing = set(required) - set(properties)
    if missing:
        raise ContractError(f"{path} requires undeclared properties: {sorted(missing)}")
    return schema


def load_decision_contract(schema_path: Path) -> DecisionContract:
    """Derive the executable ledger contract from the published JSON Schema.

    The schema is the single source of truth for which columns exist, which must be non-blank,
    which are pattern-constrained, and which are enumerated. Restating any of that in Python
    would let the published schema and the enforced contract drift apart.
    """
    schema = validate_schema_document(schema_path, required_title="Curation decision record")
    properties: dict[str, Any] = schema["properties"]
    columns = tuple(schema["required"])
    if columns != DECISION_COLUMNS:
        raise ContractError(
            f"{schema_path}: required properties must match the documented ledger column order; "
            f"schema declares {list(columns)}"
        )
    if set(properties) != set(columns):
        raise ContractError(
            f"{schema_path}: properties and required must describe exactly the same fields"
        )

    non_blank: set[str] = set()
    patterns: list[tuple[str, re.Pattern[str]]] = []
    enums: list[tuple[str, frozenset[str]]] = []
    for name in columns:
        spec = properties[name]
        if not isinstance(spec, dict) or spec.get("type") != "string":
            raise ContractError(f"{schema_path}: property {name!r} must be a string type")
        if int(spec.get("minLength", 0)) >= 1:
            non_blank.add(name)
        pattern = spec.get("pattern")
        if pattern is not None:
            try:
                patterns.append((name, re.compile(pattern)))
            except re.error as exc:
                raise ContractError(f"{schema_path}: {name} pattern is invalid: {exc}") from exc
        allowed = spec.get("enum")
        if allowed is not None:
            if not isinstance(allowed, list) or not allowed:
                raise ContractError(f"{schema_path}: {name} enum must be a non-empty list")
            enums.append((name, frozenset(allowed)))

    status_enum = dict(enums).get("status")
    if status_enum is None or ACTIVE_STATUS not in status_enum:
        raise ContractError(f"{schema_path}: status must enumerate {ACTIVE_STATUS!r}")
    unknown_sort = set(LEDGER_SORT_COLUMNS) - set(columns)
    if unknown_sort:
        raise ContractError(
            f"{schema_path}: sort columns not in the ledger: {sorted(unknown_sort)}"
        )

    return DecisionContract(
        columns=columns,
        non_blank_columns=frozenset(non_blank),
        patterns=tuple(patterns),
        enums=tuple(enums),
        conditional_patterns=_conditional_patterns(schema_path, schema, columns),
    )


def _conditional_patterns(
    schema_path: Path, schema: dict[str, Any], columns: tuple[str, ...]
) -> tuple[tuple[str, str, re.Pattern[str]], ...]:
    """The schema's `allOf` conditionals, as `(field_name value, column, pattern)` triples.

    Only the one shape the ledger needs is accepted: `if` pins `field_name` to a constant and
    `then` puts a pattern on another column. Anything else raises, because a conditional the
    loader quietly skipped would be published as a constraint and enforced by nothing.
    """
    found: list[tuple[str, str, re.Pattern[str]]] = []
    for index, clause in enumerate(schema.get("allOf", ())):
        where = f"{schema_path}: allOf[{index}]"
        if not isinstance(clause, dict) or set(clause) != {"title", "description", "if", "then"}:
            raise ContractError(f"{where} must declare exactly title, description, if and then")
        condition, consequent = clause["if"], clause["then"]
        if (
            not isinstance(condition, dict)
            or condition.get("required") != ["field_name"]
            or set(condition.get("properties", {})) != {"field_name"}
        ):
            raise ContractError(f"{where}: if must require and constrain field_name alone")
        asserted = condition["properties"]["field_name"]
        if not isinstance(asserted, dict) or set(asserted) != {"const"}:
            raise ContractError(f"{where}: if must pin field_name to a const")
        if not isinstance(consequent, dict) or set(consequent) != {"properties"}:
            raise ContractError(f"{where}: then must declare properties alone")
        constrained = consequent["properties"]
        if not isinstance(constrained, dict) or not constrained:
            raise ContractError(f"{where}: then must constrain at least one column")
        for column, spec in constrained.items():
            if column not in columns:
                raise ContractError(f"{where}: {column!r} is not a ledger column")
            if not isinstance(spec, dict) or set(spec) != {"pattern"}:
                raise ContractError(f"{where}: {column!r} must carry a pattern and nothing else")
            try:
                compiled = re.compile(spec["pattern"])
            except re.error as exc:
                raise ContractError(f"{where}: {column} pattern is invalid: {exc}") from exc
            found.append((asserted["const"], column, compiled))
    return tuple(found)


def validate_calendar_date(value: str, *, context: str = "collection_date_curated") -> None:
    """Reject syntactically ISO dates absent from the Gregorian calendar (e.g. 2022-13-45)."""
    parts = value.split("-")
    try:
        year = int(parts[0])
        month = int(parts[1]) if len(parts) >= 2 else 1
        day = int(parts[2]) if len(parts) == 3 else 1
        datetime.date(year, month, day)
    except (IndexError, ValueError) as exc:
        raise ContractError(f"{context} {value!r} is not a valid calendar date: {exc}") from exc


def validate_decision_ledger(path: Path, contract: DecisionContract) -> LedgerSummary:
    try:
        handle = path.open("r", encoding="utf-8", newline="")
    except OSError as exc:
        raise ContractError(f"cannot read decision ledger {path}: {exc}") from exc

    # Read with standard csv quoting, but require that nothing was actually quoted. The ledger's
    # value proposition is that `cut -f5`, `awk -F'\t'`, a spreadsheet import and
    # `pandas.read_csv(sep='\t')` all agree; a single escaped field would break the naive tools
    # silently. The migration converts curator double quotes to typographic pairs precisely so this
    # holds, and this check is what keeps it holding.
    with handle:
        text = path.read_text(encoding="utf-8")
        if '"' in text:
            raise ContractError(
                f"{path} contains a double quote, so some field is escaped and naive "
                f"tab-splitting is no longer safe; use typographic quotes in ledger text"
            )
        reader = csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_MINIMAL)
        if tuple(reader.fieldnames or ()) != contract.columns:
            raise ContractError(
                "decision ledger columns must exactly match the documented contract"
            )

        seen_ids: set[str] = set()
        seen_active_assertions: set[tuple[str, str]] = set()
        previous_sort_key: tuple[str, ...] | None = None
        rows = 0
        active_rows = 0

        for line_number, row in enumerate(reader, start=2):
            rows += 1
            if None in row:
                raise ContractError(f"line {line_number}: more fields than the header declares")
            if any(value is None for value in row.values()):
                raise ContractError(f"line {line_number}: fewer fields than the header declares")

            for column, pattern in contract.patterns:
                if not pattern.fullmatch(row[column]):
                    raise ContractError(
                        f"line {line_number}: {column} {row[column]!r} does not match "
                        f"{pattern.pattern}"
                    )
            for column, allowed in contract.enums:
                if row[column] not in allowed:
                    raise ContractError(f"line {line_number}: invalid {column} {row[column]!r}")
            for field_name, column, pattern in contract.conditional_patterns:
                if row["field_name"] == field_name and not pattern.fullmatch(row[column]):
                    raise ContractError(
                        f"line {line_number}: {field_name} {column} {row[column]!r} does not "
                        f"match {pattern.pattern}"
                    )
            if row["field_name"] == "collection_date_curated":
                validate_calendar_date(
                    row["new_value"],
                    context=f"line {line_number}: collection_date_curated new_value",
                )
            for column in sorted(contract.non_blank_columns):
                if not row[column].strip():
                    raise ContractError(f"line {line_number}: {column} must not be blank")

            decision_id = row["decision_id"]
            if decision_id in seen_ids:
                raise ContractError(f"line {line_number}: duplicate decision_id {decision_id}")
            seen_ids.add(decision_id)

            sort_key = tuple(row[column] for column in LEDGER_SORT_COLUMNS)
            if previous_sort_key is not None and sort_key < previous_sort_key:
                raise ContractError(
                    f"line {line_number}: ledger is not in deterministic sort order"
                )
            previous_sort_key = sort_key

            if row["status"] == ACTIVE_STATUS:
                active_rows += 1
                assertion_key = (row["subject_key"], row["field_name"])
                if assertion_key in seen_active_assertions:
                    raise ContractError(
                        "line "
                        f"{line_number}: duplicate active assertion for {assertion_key!r}"
                    )
                seen_active_assertions.add(assertion_key)

    return LedgerSummary(rows=rows, active_rows=active_rows)


def load_raw_manifest(repository_root: Path) -> dict[str, Any]:
    """Load and validate `raw/raw_manifest.json` as the authoritative raw-snapshot descriptor."""
    path = repository_root / RAW_MANIFEST_PATH
    manifest = load_json(path)
    if not isinstance(manifest, dict):
        raise ContractError(f"{path}: expected a JSON object")
    missing = sorted(RAW_MANIFEST_REQUIRED_KEYS - set(manifest))
    if missing:
        raise ContractError(f"{path}: missing required keys {missing}")
    for key in ("archive", "archive_member", "retrieval_date", "genbank_query"):
        if not isinstance(manifest[key], str) or not manifest[key].strip():
            raise ContractError(f"{path}: {key} must be a non-blank string")
    archive_path = Path(manifest["archive"])
    if archive_path.is_absolute() or ".." in archive_path.parts:
        raise ContractError(f"{path}: archive path must be repository-relative: {archive_path}")
    for key in ("archive_sha256", "uncompressed_sha256"):
        if not isinstance(manifest[key], str) or not SHA256_RE.fullmatch(manifest[key]):
            raise ContractError(f"{path}: {key} must be a 64-character lowercase hex SHA-256")
    for key in ("record_count", "uncompressed_bytes"):
        val = manifest[key]
        if isinstance(val, bool) or not isinstance(val, int) or val < 1:
            raise ContractError(f"{path}: {key} must be a positive integer")
    return manifest


def verify_raw_input(
    repository_root: Path, raw: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Authenticate the raw GenBank zip archive and member against `raw/raw_manifest.json`."""
    manifest = load_raw_manifest(repository_root) if raw is None else raw
    archive_rel = manifest.get("archive")
    if not isinstance(archive_rel, str) or not archive_rel.strip():
        raise ContractError("raw manifest declares no archive path")
    if Path(archive_rel).is_absolute() or ".." in Path(archive_rel).parts:
        raise ContractError(f"archive path must be repository-relative: {archive_rel!r}")
    archive = repository_root / archive_rel
    if not archive.is_file():
        raise ContractError(f"declared raw archive is missing: {archive_rel}")
    actual_archive = sha256_file(archive)
    if actual_archive != manifest["archive_sha256"]:
        raise ContractError(
            f"{archive_rel} sha256 {actual_archive} does not match {RAW_MANIFEST_PATH} "
            f"{manifest['archive_sha256']}"
        )

    member = manifest["archive_member"]
    try:
        with zipfile.ZipFile(archive) as handle:
            try:
                info = handle.getinfo(member)
            except KeyError as exc:
                raise ContractError(
                    f"{archive_rel} does not contain the declared member {member!r}"
                ) from exc
            if info.file_size != manifest["uncompressed_bytes"]:
                raise ContractError(
                    f"{member} is {info.file_size} bytes, {RAW_MANIFEST_PATH} declares "
                    f"{manifest['uncompressed_bytes']}"
                )
            digest = hashlib.sha256()
            with handle.open(info) as stream:
                for chunk in iter(lambda: stream.read(1 << 20), b""):
                    digest.update(chunk)
    except (OSError, zipfile.BadZipFile) as exc:
        raise ContractError(f"cannot authenticate {archive_rel}: {exc}") from exc
    if digest.hexdigest() != manifest["uncompressed_sha256"]:
        raise ContractError(
            f"{member} sha256 {digest.hexdigest()} does not match {RAW_MANIFEST_PATH} "
            f"{manifest['uncompressed_sha256']}"
        )
    return manifest


@dataclass(frozen=True)
class TableContract:
    """Schema-derived contract for a plain-TSV registry table."""

    columns: tuple[str, ...]
    non_blank_columns: frozenset[str]
    patterns: tuple[tuple[str, re.Pattern[str]], ...]
    enums: tuple[tuple[str, frozenset[str]], ...]


def load_table_contract(
    schema_path: Path,
    *,
    required_title: str,
    expected_columns: tuple[str, ...],
) -> TableContract:
    """Derive an executable plain-TSV table contract from its JSON Schema."""
    schema = validate_schema_document(schema_path, required_title=required_title)
    properties: dict[str, Any] = schema["properties"]
    columns = tuple(schema["required"])
    if columns != expected_columns:
        raise ContractError(
            f"{schema_path}: required properties must match declared column order; "
            f"schema declares {list(columns)}"
        )
    if set(properties) != set(columns):
        raise ContractError(
            f"{schema_path}: properties and required must describe exactly the same fields"
        )

    non_blank: set[str] = set()
    patterns: list[tuple[str, re.Pattern[str]]] = []
    enums: list[tuple[str, frozenset[str]]] = []
    for name in columns:
        spec = properties[name]
        if not isinstance(spec, dict) or spec.get("type") != "string":
            raise ContractError(f"{schema_path}: property {name!r} must be a string type")
        if int(spec.get("minLength", 0)) >= 1:
            non_blank.add(name)
        pattern = spec.get("pattern")
        if pattern is not None:
            try:
                patterns.append((name, re.compile(pattern)))
            except re.error as exc:
                raise ContractError(f"{schema_path}: {name} pattern is invalid: {exc}") from exc
        allowed = spec.get("enum")
        if allowed is not None:
            if not isinstance(allowed, list) or not allowed:
                raise ContractError(f"{schema_path}: {name} enum must be a non-empty list")
            enums.append((name, frozenset(allowed)))

    return TableContract(
        columns=columns,
        non_blank_columns=frozenset(non_blank),
        patterns=tuple(patterns),
        enums=tuple(enums),
    )


def _read_plain_tsv_rows(
    path: Path, contract: TableContract, *, label: str
) -> list[dict[str, str]]:
    """Read and schema-validate a naive-tab-split-safe registry TSV (zero ASCII quotes)."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ContractError(f"cannot read {label} {path}: {exc}") from exc
    if '"' in text:
        raise ContractError(
            f"{path} contains a double quote, so naive tab-splitting is no longer safe; "
            f"use typographic quotes in registry text"
        )
    lines = text.splitlines()
    if not lines:
        raise ContractError(f"{label} {path} is empty")
    header = tuple(lines[0].split("\t"))
    if header != contract.columns:
        raise ContractError(f"{label} columns must exactly match the documented contract")

    rows: list[dict[str, str]] = []
    for line_number, line in enumerate(lines[1:], start=2):
        fields = line.split("\t")
        if len(fields) > len(contract.columns):
            raise ContractError(f"{label} line {line_number}: more fields than the header declares")
        if len(fields) < len(contract.columns):
            raise ContractError(
                f"{label} line {line_number}: fewer fields than the header declares"
            )
        row = dict(zip(contract.columns, fields, strict=True))
        for column, pattern in contract.patterns:
            if not pattern.fullmatch(row[column]):
                raise ContractError(
                    f"{label} line {line_number}: {column} {row[column]!r} does not match "
                    f"{pattern.pattern}"
                )
        for column, allowed in contract.enums:
            if row[column] not in allowed:
                raise ContractError(f"{label} line {line_number}: invalid {column} {row[column]!r}")
        for column in sorted(contract.non_blank_columns):
            if not row[column].strip():
                raise ContractError(f"{label} line {line_number}: {column} must not be blank")
        rows.append(row)
    return rows


def validate_lineage_groups(
    path: Path, contract: TableContract
) -> dict[str, dict[str, str]]:
    """Validate `registry/vdpv_lineage_groups.tsv` and return `{lineage_group_id: row}`."""
    rows = _read_plain_tsv_rows(path, contract, label="VDPV lineage group catalog")
    catalog: dict[str, dict[str, str]] = {}
    previous_id: str | None = None
    seen_active_gpln: set[tuple[str, str]] = set()
    for line_number, row in enumerate(rows, start=2):
        gid = row["lineage_group_id"]
        if gid in catalog:
            raise ContractError(f"lineage catalog line {line_number}: duplicate {gid!r}")
        if previous_id is not None and gid < previous_id:
            raise ContractError(
                f"lineage catalog line {line_number}: not in deterministic lineage_group_id order"
            )
        previous_id = gid
        if not gid.startswith(f"{row['serotype']}-"):
            raise ContractError(
                f"lineage catalog line {line_number}: {gid!r} prefix disagrees with serotype "
                f"{row['serotype']!r}"
            )
        first_yr, last_yr = row["event_first_year"], row["event_last_year"]
        if bool(first_yr) != bool(last_yr):
            raise ContractError(
                f"lineage catalog line {line_number}: event_first_year ({first_yr!r}) and "
                f"event_last_year ({last_yr!r}) must either both be populated or both be blank"
            )
        if first_yr and int(first_yr) > int(last_yr):
            raise ContractError(
                f"lineage catalog line {line_number}: event_first_year {first_yr} "
                f"> event_last_year {last_yr}"
            )
        spanned = {part.strip() for part in row["countries_spanned"].split(";") if part.strip()}
        if row["primary_country"] not in spanned:
            raise ContractError(
                f"lineage catalog line {line_number}: primary_country {row['primary_country']!r} "
                f"absent from countries_spanned {row['countries_spanned']!r}"
            )
        if row["status"] == ACTIVE_STATUS:
            if row["superseded_by"]:
                raise ContractError(
                    f"lineage catalog line {line_number}: active group {gid!r} must not set "
                    f"superseded_by"
                )
            gpln = row["gpln_emergence_group"]
            if gpln:
                key = (row["serotype"], gpln)
                if key in seen_active_gpln:
                    raise ContractError(
                        f"lineage catalog line {line_number}: duplicate active GPLN code {key!r}"
                    )
                seen_active_gpln.add(key)
        elif row["status"] == "merged" and not row["superseded_by"]:
            raise ContractError(
                f"lineage catalog line {line_number}: merged group {gid!r} must set superseded_by"
            )
        catalog[gid] = row

    for gid, row in catalog.items():
        target = row["superseded_by"]
        if target and (target == gid or target not in catalog):
            raise ContractError(
                f"lineage catalog: {gid!r} superseded_by {target!r} does not reference "
                f"another catalog group"
            )
    return catalog


def validate_lineage_reconciliation(
    path: Path,
    contract: TableContract,
    catalog: dict[str, dict[str, str]],
) -> list[dict[str, str]]:
    """Validate `registry/vdpv_lineage_reconciliation.tsv` against schema and lineage catalog."""
    rows = _read_plain_tsv_rows(path, contract, label="VDPV lineage reconciliation")
    seen_accessions: set[str] = set()
    previous_acc: str | None = None
    for line_number, row in enumerate(rows, start=2):
        acc = row["accession"]
        version = row["version"]
        if not re.fullmatch(r"[A-Za-z0-9_]+\.\d+", version) or not version.startswith(f"{acc}."):
            raise ContractError(
                f"lineage reconciliation line {line_number}: version {version!r} is inconsistent "
                f"with accession {acc!r}"
            )
        if acc in seen_accessions:
            raise ContractError(f"lineage reconciliation line {line_number}: duplicate {acc!r}")
        if previous_acc is not None and acc < previous_acc:
            raise ContractError(
                f"lineage reconciliation line {line_number}: not in deterministic accession order"
            )
        seen_accessions.add(acc)
        previous_acc = acc
        gid = row["vdpv_lineage_group"]
        status = row["vdpv_lineage_group_status"]
        if status == "unresolved":
            if gid:
                raise ContractError(
                    f"lineage reconciliation line {line_number}: unresolved {acc!r} must leave "
                    f"vdpv_lineage_group blank"
                )
        else:
            if not gid:
                raise ContractError(
                    f"lineage reconciliation line {line_number}: status {status!r} on {acc!r} "
                    f"requires a non-blank vdpv_lineage_group"
                )
            entry = catalog.get(gid)
            if entry is None or entry["status"] != ACTIVE_STATUS:
                raise ContractError(
                    f"lineage reconciliation line {line_number}: {acc!r} references missing or "
                    f"non-active lineage group {gid!r}"
                )
            if entry["serotype"] != row["serotype"]:
                raise ContractError(
                    f"lineage reconciliation line {line_number}: {acc!r} serotype "
                    f"{row['serotype']!r} disagrees with {gid!r} serotype {entry['serotype']!r}"
                )
    return rows


def validate_contract_shape(repository_root: Path) -> None:
    """Validate the schemas, lineage registries, and parity spec. Reads nothing under `final/`."""
    load_decision_contract(repository_root / DECISIONS_SCHEMA_PATH)
    validate_schema_document(
        repository_root / RULES_SCHEMA_PATH,
        required_title="Deterministic curation rule",
    )
    groups_contract = load_table_contract(
        repository_root / LINEAGE_GROUPS_SCHEMA_PATH,
        required_title=LINEAGE_GROUPS_SCHEMA_TITLE,
        expected_columns=LINEAGE_GROUPS_COLUMNS,
    )
    catalog = validate_lineage_groups(repository_root / LINEAGE_GROUPS_PATH, groups_contract)
    rec_contract = load_table_contract(
        repository_root / LINEAGE_RECONCILIATION_SCHEMA_PATH,
        required_title=LINEAGE_RECONCILIATION_SCHEMA_TITLE,
        expected_columns=LINEAGE_RECONCILIATION_COLUMNS,
    )
    validate_lineage_reconciliation(
        repository_root / LINEAGE_RECONCILIATION_PATH, rec_contract, catalog
    )
    load_raw_manifest(repository_root)
