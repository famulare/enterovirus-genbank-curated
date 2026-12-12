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
BASELINE_RELEASE = "2.4.1"
PARITY_SPEC_PATH = f"releases/{BASELINE_RELEASE}/parity.json"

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
# The five fields `raw/raw_manifest.json` and the parity contract both declare about the archive.
# Nothing compared them until 2026-08-14: two independently-written files describing the same 137 MB
# of GenBank, either of which could have been edited alone.
RAW_MANIFEST_SHARED_KEYS = (
    "record_count",
    "archive_member",
    "archive_sha256",
    "uncompressed_bytes",
    "uncompressed_sha256",
)

PARITY_TOP_LEVEL_KEYS = frozenset(
    {
        "contract_version",
        "baseline_release",
        "public_release_commit",
        "source_release_commit",
        "source_schema_version",
        "raw_input",
        "expected_counts",
        "expected_artifacts",
        "policy",
    }
)
PARITY_RAW_INPUT_KEYS = frozenset(
    {
        "path",
        "record_count",
        "archive_member",
        "archive_sha256",
        "uncompressed_bytes",
        "uncompressed_sha256",
    }
)
PARITY_ARTIFACT_KEYS = frozenset({"path", "hash_scope", "sha256"})
PARITY_POLICY_KEYS = frozenset(
    {
        "existing_final_is_pipeline_input",
        "baseline_release_mutable",
        "scientific_changes_require_explicit_review",
        "undeclared_external_inputs_allowed",
    }
)
HASH_SCOPES = frozenset({"file_bytes", "logical_content"})

# The prefix every parity artifact path must carry. This is the one place a build-side module names
# the release tree, and it names it as a string to validate rather than a path to open — see the
# exemption in `tests/test_module_boundaries.py`.
RELEASE_PATH_PREFIX = "final/"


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
    )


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


def validate_parity_spec(path: Path) -> dict[str, Any]:
    spec = load_json(path)
    require_exact_keys(spec, PARITY_TOP_LEVEL_KEYS, f"{path}")
    if spec["contract_version"] != 1:
        raise ContractError("parity contract_version must be 1")
    if spec["baseline_release"] != BASELINE_RELEASE:
        raise ContractError(f"parity baseline_release must be {BASELINE_RELEASE}")
    for key in ("public_release_commit", "source_release_commit"):
        if not COMMIT_RE.fullmatch(str(spec[key])):
            raise ContractError(f"parity {key} must be a full 40-character commit SHA")

    # `expected_counts` is shape-validated and not otherwise checked, deliberately. It was compared
    # to `EXPECTED_BASELINE_COUNTS`, a hardcoded copy of the same six numbers in this module: two
    # frozen constants checked against each other, which cannot fail unless somebody edits exactly
    # one of them. It said `manual_decisions: 2912` and `rules: 28`, and both describe artifacts
    # this pipeline has since replaced, with no check noticing because neither number was ever
    # compared to anything built. The copy is gone; the release's own record of what it shipped
    # stays in `releases/2.4.1/parity.json`, where it is history rather than a live assertion.
    if not isinstance(spec["expected_counts"], dict) or not spec["expected_counts"]:
        raise ContractError("parity expected_counts must be a non-empty object")

    raw = spec["raw_input"]
    if not isinstance(raw, dict):
        raise ContractError("parity raw_input must be an object")
    require_exact_keys(raw, PARITY_RAW_INPUT_KEYS, f"{path} raw_input")
    for key in ("archive_sha256", "uncompressed_sha256"):
        if not SHA256_RE.fullmatch(str(raw[key])):
            raise ContractError(f"parity raw_input.{key} must be a lowercase SHA-256")

    artifacts = spec["expected_artifacts"]
    if not isinstance(artifacts, list) or not artifacts:
        raise ContractError("parity expected_artifacts must be a non-empty list")
    seen_paths: set[str] = set()
    for artifact in artifacts:
        if not isinstance(artifact, dict):
            raise ContractError("each parity artifact must be an object")
        require_exact_keys(artifact, PARITY_ARTIFACT_KEYS, f"{path} expected_artifacts entry")
        artifact_path = artifact["path"]
        if not isinstance(artifact_path, str) or not artifact_path.startswith(RELEASE_PATH_PREFIX):
            raise ContractError(f"invalid parity artifact path: {artifact_path!r}")
        if artifact_path in seen_paths:
            raise ContractError(f"duplicate parity artifact path: {artifact_path}")
        seen_paths.add(artifact_path)
        if artifact["hash_scope"] not in HASH_SCOPES:
            raise ContractError(f"invalid hash_scope for {artifact_path}")
        if not SHA256_RE.fullmatch(str(artifact["sha256"])):
            raise ContractError(f"invalid SHA-256 for {artifact_path}")

    policy = spec["policy"]
    if not isinstance(policy, dict):
        raise ContractError("parity policy must be an object")
    require_exact_keys(policy, PARITY_POLICY_KEYS, f"{path} policy")
    if policy["existing_final_is_pipeline_input"] is not False:
        raise ContractError("existing final/ must never be a pipeline input")
    if policy["baseline_release_mutable"] is not False:
        raise ContractError(f"the {BASELINE_RELEASE} baseline must be immutable")
    return spec


def assert_raw_manifest_agrees(repository_root: Path, raw: dict[str, Any]) -> None:
    """`raw/raw_manifest.json` and the parity contract must describe the same archive.

    These are two hand-maintained files carrying five of the same fields about the same 137 MB of
    GenBank, and until 2026-08-14 nothing compared them — so either could be edited alone and the
    build would authenticate against whichever one it happened to read. This is the check
    `EXPECTED_BASELINE_COUNTS` stood in for and could not perform: that comparison was between a
    constant and a copy of itself, while this one is between two independently-written files.

    The manifest is not otherwise a build input. It is the retrieval record — query, date, download
    provenance — and this makes its archive fields load-bearing rather than decorative.
    """
    path = repository_root / RAW_MANIFEST_PATH
    manifest = load_json(path)
    disagreements = {
        key: (manifest.get(key), raw[key])
        for key in RAW_MANIFEST_SHARED_KEYS
        if manifest.get(key) != raw[key]
    }
    if disagreements:
        raise ContractError(
            f"{RAW_MANIFEST_PATH} and the parity contract disagree about the raw archive: "
            f"{disagreements}. Both describe the same download, so one of them has been edited "
            f"alone."
        )


def verify_raw_input(repository_root: Path, raw: dict[str, Any]) -> None:
    archive = repository_root / raw["path"]
    if not archive.is_file():
        raise ContractError(f"declared raw archive is missing: {raw['path']}")
    actual_archive = sha256_file(archive)
    if actual_archive != raw["archive_sha256"]:
        raise ContractError(
            f"{raw['path']} sha256 {actual_archive} does not match the parity contract "
            f"{raw['archive_sha256']}"
        )

    member = raw["archive_member"]
    try:
        with zipfile.ZipFile(archive) as handle:
            try:
                info = handle.getinfo(member)
            except KeyError as exc:
                raise ContractError(
                    f"{raw['path']} does not contain the declared member {member!r}"
                ) from exc
            if info.file_size != raw["uncompressed_bytes"]:
                raise ContractError(
                    f"{member} is {info.file_size} bytes, contract declares "
                    f"{raw['uncompressed_bytes']}"
                )
            digest = hashlib.sha256()
            with handle.open(info) as stream:
                for chunk in iter(lambda: stream.read(1 << 20), b""):
                    digest.update(chunk)
    except (OSError, zipfile.BadZipFile) as exc:
        raise ContractError(f"cannot authenticate {raw['path']}: {exc}") from exc
    if digest.hexdigest() != raw["uncompressed_sha256"]:
        raise ContractError(
            f"{member} sha256 {digest.hexdigest()} does not match the parity contract "
            f"{raw['uncompressed_sha256']}"
        )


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
    validate_parity_spec(repository_root / PARITY_SPEC_PATH)
