import json
from pathlib import Path

import pytest

from enterovirus_genbank_curated.contracts import (
    DECISION_COLUMNS,
    DECISIONS_SCHEMA_PATH,
    RAW_MANIFEST_PATH,
    ContractError,
    DecisionContract,
    load_decision_contract,
    load_raw_manifest,
    validate_decision_ledger,
)
from enterovirus_genbank_curated.oracle.release import validate_contracts


def rewrite_fixture(tmp_path: Path, source: Path, *replacements: tuple[str, str]) -> Path:
    text = source.read_text(encoding="utf-8")
    for old, new in replacements:
        assert old in text, f"fixture no longer contains {old!r}"
        text = text.replace(old, new, 1)
    path = tmp_path / "ledger.tsv"
    path.write_text(text, encoding="utf-8")
    return path


def test_repository_contracts_validate(repository_root: Path) -> None:
    validate_contracts(repository_root)


# A companion `test_shape_only_validation_is_available`, calling the same function with
# `verify_baseline=False`, was removed on 2026-07-30. It exercised a strict code subset of the test
# above and reddened only alongside it, and it could not detect the failure worth catching — a
# `verify_baseline` that was ignored and always ran would leave it passing on a clean tree. If the
# flag is to be tested, the check has to be that it *skips* the baseline work, not that it returns.
def test_ledger_contract_is_derived_from_the_published_schema(
    decision_contract: DecisionContract,
) -> None:
    assert decision_contract.columns == DECISION_COLUMNS
    assert decision_contract.non_blank_columns == {
        "decision_type",
        "subject_key",
        "field_name",
        "new_value",
        "source_artifact",
    }
    assert dict(decision_contract.enums)["status"] == {"active", "superseded", "retired"}
    assert [name for name, _ in decision_contract.patterns] == ["decision_id"]
    # The two collection-date fields constrain `new_value`, and an unconditional pattern cannot
    # say so: one column carries every registry field's values. Read from the schema's `allOf`
    # rather than restated, for the same reason the rest of this contract is.
    assert [
        (field, column, pattern.pattern)
        for field, column, pattern in decision_contract.conditional_patterns
    ] == [
        ("collection_year_curated", "new_value", "^[0-9]{4}$"),
        ("collection_date_curated", "new_value", "^[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?$"),
    ]


def test_fixture_ledger_is_human_readable_and_valid(
    fixture_ledger: Path, decision_contract: DecisionContract
) -> None:
    summary = validate_decision_ledger(fixture_ledger, decision_contract)
    assert summary.rows == 2
    assert summary.active_rows == 2


@pytest.mark.parametrize(
    ("replacements", "expected"),
    [
        pytest.param(
            (("D-fedcba9876543210", "D-NOT-HEX"),),
            "does not match",
            id="malformed_decision_id",
        ),
        pytest.param(
            (("D-fedcba9876543210", "D-0123456789abcdef"),),
            "duplicate decision_id",
            id="duplicate_decision_id",
        ),
        pytest.param(
            (("legacy/location.csv\tactive", "legacy/location.csv\tprovisional"),),
            "invalid status",
            id="invalid_status",
        ),
        pytest.param(
            (("\tlocation\t", "\taaa_first\t"),),
            "not in deterministic sort order",
            id="out_of_order",
        ),
        pytest.param(
            (("AF000002\tAF000002\tcountry", "AF000001\tAF000001\tclassification"),),
            "duplicate active assertion",
            id="duplicate_active_assertion",
        ),
        pytest.param(
            (("\tlegacy/location.csv\t", "\t\t"),),
            "source_artifact must not be blank",
            id="blank_source_artifact",
        ),
        pytest.param(
            (("\tcountry\tPakistan\t", "\tcountry\t\t"),),
            "new_value must not be blank",
            id="blank_new_value",
        ),
        pytest.param(
            (("decision_id\tdecision_type", "id\tdecision_type"),),
            "columns must exactly match",
            id="renamed_column",
        ),
        pytest.param(
            (
                (
                    "\tcountry\tPakistan\t",
                    "\tcollection_date_curated\t24-Dec-2020\t",
                ),
            ),
            "collection_date_curated new_value",
            id="curated_date_is_not_iso",
        ),
        pytest.param(
            (
                (
                    "\tcountry\tPakistan\t",
                    "\tcollection_date_curated\t2022-13-45\t",
                ),
            ),
            "not a valid calendar date",
            id="curated_date_is_not_calendar_valid",
        ),
        pytest.param(
            (
                (
                    "\tcountry\tPakistan\t",
                    "\tcollection_date_curated\t2023-02-29\t",
                ),
            ),
            "not a valid calendar date",
            id="curated_date_non_leap_feb_29",
        ),
        pytest.param(
            (
                (
                    "\tcountry\tPakistan\t",
                    "\tcollection_year_curated\t2020-12\t",
                ),
            ),
            "collection_year_curated new_value",
            id="curated_year_carries_a_month",
        ),
        pytest.param(
            (("legacy/location.csv\tactive\t\t\t", "legacy/location.csv\tactive\t\t\t\textra"),),
            "more fields than the header",
            id="extra_field",
        ),
        pytest.param(
            (("legacy/location.csv\tactive\t\t\t", "legacy/location.csv\tactive"),),
            "fewer fields than the header",
            id="missing_field",
        ),
    ],
)
def test_ledger_fails_closed(
    tmp_path: Path,
    fixture_ledger: Path,
    decision_contract: DecisionContract,
    replacements: tuple[tuple[str, str], ...],
    expected: str,
) -> None:
    path = rewrite_fixture(tmp_path, fixture_ledger, *replacements)
    with pytest.raises(ContractError, match=expected):
        validate_decision_ledger(path, decision_contract)


def test_missing_ledger_fails_closed(
    tmp_path: Path, decision_contract: DecisionContract
) -> None:
    with pytest.raises(ContractError, match="cannot read decision ledger"):
        validate_decision_ledger(tmp_path / "absent.tsv", decision_contract)


def test_schema_column_drift_fails_closed(tmp_path: Path, repository_root: Path) -> None:
    """The published schema and the documented column order cannot diverge silently."""
    schema = json.loads(
        (repository_root / DECISIONS_SCHEMA_PATH).read_text(encoding="utf-8")
    )
    schema["required"] = list(reversed(schema["required"]))
    path = tmp_path / "decisions.schema.json"
    path.write_text(json.dumps(schema), encoding="utf-8")
    with pytest.raises(ContractError, match="must match the documented ledger column order"):
        load_decision_contract(path)


@pytest.mark.parametrize(
    ("mutate", "expected"),
    [
        pytest.param(
            lambda clause: clause.pop("description"),
            "must declare exactly title, description, if and then",
            id="undocumented_clause",
        ),
        pytest.param(
            lambda clause: clause["if"]["properties"].update({"status": {"const": "active"}}),
            "must require and constrain field_name alone",
            id="conditioned_on_another_column",
        ),
        pytest.param(
            lambda clause: clause["then"]["properties"]["new_value"].update({"minLength": 1}),
            "must carry a pattern and nothing else",
            id="unenforced_keyword",
        ),
        pytest.param(
            lambda clause: clause["then"]["properties"].update(
                {"collection_date": {"pattern": "^.$"}}
            ),
            "is not a ledger column",
            id="unknown_column",
        ),
    ],
)
def test_a_conditional_the_loader_cannot_enforce_fails_closed(
    tmp_path: Path, repository_root: Path, mutate, expected: str
) -> None:
    """Published as a constraint and enforced by nothing is the one outcome worth refusing.

    `load_decision_contract` reads one shape of conditional — `if` pins `field_name` to a const,
    `then` puts a pattern on a column — and silently skipping anything else would let the schema
    promise a rule the ledger never checks.
    """
    schema = json.loads((repository_root / DECISIONS_SCHEMA_PATH).read_text(encoding="utf-8"))
    mutate(schema["allOf"][1])
    path = tmp_path / "decisions.schema.json"
    path.write_text(json.dumps(schema), encoding="utf-8")
    with pytest.raises(ContractError, match=expected):
        load_decision_contract(path)


def test_raw_manifest_validates_and_rejects_missing_keys(
    tmp_path: Path, repository_root: Path
) -> None:
    manifest = load_raw_manifest(repository_root)
    assert manifest["record_count"] == 25727
    assert manifest["archive"] == "raw/sequence.gb.zip"

    broken = dict(manifest)
    broken.pop("archive_sha256")
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    (tmp_path / RAW_MANIFEST_PATH).write_text(json.dumps(broken), encoding="utf-8")
    with pytest.raises(ContractError, match="missing required keys"):
        load_raw_manifest(tmp_path)
