"""`R-DATE-2` 1.2.0's curated branch: a correction at the precision the evidence supports.

Until 1.2.0 one ledger field could correct a collection date, `collection_year_curated`, and it
published year precision whatever the curator knew. That was deliberate in one respect and wrong
in another. Deliberate, because the rule reads *nothing* from the deposited qualifier when a
decision speaks, so a submitter month or day the curator has rejected cannot reappear — the
`06-Jul-1909` on two 2013 Israeli isolates is the case that shaped it. Wrong, because a curator
who *had* corroborated the month had no way to say so, and Brazil `KU198435` shipped `2014` where
Cassemiro et al. establish January 2014.

`collection_date_curated` closes that without giving the first property up. It carries the whole
corrected date and its shape is the published precision; the deposited qualifier is still never
consulted. The tests below are organised around exactly that pair of claims:

* **the shape decides the precision**, on both canonical columns and in the provenance;
* **nothing is inherited**, proved against a deposited day date that a year-only correction
  rejects and against a curated year that sits on a record whose deposit carries a month;
* **the two fields cannot both govern one record** — a build failure, not a precedence rule,
  because two unreconciled assertions about one cell are the disagreement itself.

The corpus-level results these produce are pinned elsewhere: the two moved cells in
`tests/test_canonical_transitions.py` and `oracle/parity.py`, and the ledger rows that assert them
in `tests/test_decision_ledger.py`.
"""

from __future__ import annotations

import pytest

from enterovirus_genbank_curated.contracts import ContractError
from enterovirus_genbank_curated.derive.dates import (
    BASIS_CURATED_DATE,
    BASIS_CURATED_YEAR,
    BASIS_DEPOSITED_MONTH,
    BASIS_DEPOSITED_PRECISION,
    LEDGER_DATE_FIELD,
    LEDGER_YEAR_FIELD,
    QUALIFIER_DATE_SOURCE,
    collection_date,
    collection_date_precision,
    collection_year_bounds,
    curated_precision,
)
from enterovirus_genbank_curated.derive.outcome import RecordView

PARAMETERS = {
    "output_pattern": "^[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?$",
    "precisions": ["day", "month", "year", "range"],
    "not_applicable": "NA",
    "minimum_inferred_year": "1930",
    "maximum_inferred_year": "2026",
    "two_digit_year_pivot": "50",
    "enforce_submission_year_ceiling": "true",
}
BOUNDS_PARAMETERS = {"populated_when_precision_is": "range"}


def view(*, date: str = "", decisions: dict[str, str] | None = None) -> RecordView:
    held = {"collection_date": date} if date else {}
    return RecordView(
        version="X00001.1",
        accession="X00001",
        record={"definition": "", "organism_name": "Poliovirus 1"},
        qualifiers=held,
        decisions={"is_poliovirus": "TRUE", **(decisions or {})},
    )


def projected(record: RecordView) -> tuple[str, str]:
    """`(collection_date, collection_date_precision)` for one record."""
    return (
        collection_date(PARAMETERS, record).value,
        collection_date_precision(PARAMETERS, record).value,
    )


@pytest.mark.parametrize(
    ("asserted", "precision"),
    [("2014", "year"), ("2014-01", "month"), ("2014-01-06", "day")],
)
def test_the_shape_of_a_curated_date_is_the_precision_it_publishes(
    asserted: str, precision: str
) -> None:
    """One assertion, two columns, and no second field for the curator to keep in step."""
    assert curated_precision(asserted) == precision
    assert projected(view(date="Jan-2015", decisions={LEDGER_DATE_FIELD: asserted})) == (
        asserted,
        precision,
    )


def test_a_shape_the_schema_forbids_is_refused_rather_than_guessed() -> None:
    """The ledger schema constrains this, so reaching here means something bypassed validation."""
    with pytest.raises(ContractError, match="declares no precision"):
        curated_precision("Jan-2014")


@pytest.mark.parametrize(
    "bad_date",
    ["0000", "2022-00", "2022-13", "2022-13-45", "2022-02-29", "2022-04-31"],
)
def test_an_impossible_calendar_date_is_refused(bad_date: str) -> None:
    """Shape regex alone accepts `2022-13-45`; calendar validation closes that hole."""
    with pytest.raises(ContractError, match="not a valid calendar date"):
        curated_precision(bad_date)


def test_a_valid_leap_day_is_accepted() -> None:
    assert curated_precision("2024-02-29") == "day"


def test_the_month_of_a_rejected_date_is_not_carried_into_a_year_correction() -> None:
    """The property the year-only override had, kept: `2013` does not become `2013-07-06`.

    `KP004228` is the record this protects. Its `/collection_date=06-Jul-1909` is a submitter
    error, the curator established 2013 from the isolate name and the source paper, and the ledger
    says in as many words that the day and the month are not corroborated.
    """
    record = view(date="06-Jul-1909", decisions={LEDGER_YEAR_FIELD: "2013"})
    assert projected(record) == ("2013", "year")


def test_a_curated_year_overrides_a_deposited_month_down_to_year_precision() -> None:
    """A curated *year* is still year precision even where the deposit carries more.

    The direction that could have been got wrong while fixing the other one: reading the deposit
    for a month the curator did not assert would reinstate `Jan` from a date whose year the
    curator has just rejected.
    """
    record = view(date="Jan-2015", decisions={LEDGER_YEAR_FIELD: "2014"})
    assert projected(record) == ("2014", "year")


def test_a_curated_day_stands_on_a_record_whose_deposit_carries_only_a_year() -> None:
    """Senegal `ON604878`: the deposit says `2021`, the paper dates collection to 24 Dec 2020."""
    record = view(date="2021", decisions={LEDGER_DATE_FIELD: "2020-12-24"})
    assert projected(record) == ("2020-12-24", "day")


def test_both_date_fields_on_one_record_is_a_build_failure() -> None:
    record = view(
        date="Jan-2015",
        decisions={LEDGER_DATE_FIELD: "2014-01", LEDGER_YEAR_FIELD: "2014"},
    )
    with pytest.raises(ContractError, match="reconciled in the ledger"):
        collection_date(PARAMETERS, record)


def test_a_curated_date_names_the_ledger_field_on_both_columns() -> None:
    """The audit trail has to say where a precision came from, now that a curator can set it.

    `canonical_projection` of the precision the rule just produced would be circular here, and
    `manual_override` alone says an override happened without saying which assertion made it.
    """
    record = view(date="2021", decisions={LEDGER_DATE_FIELD: "2020-12-24"})
    for outcome in (
        collection_date(PARAMETERS, record),
        collection_date_precision(PARAMETERS, record),
    ):
        assert outcome.evidence_basis == BASIS_CURATED_DATE
        assert outcome.source_field == f"ledger:{LEDGER_DATE_FIELD}"
        assert outcome.source_value == "2020-12-24"
        assert outcome.manual_override is True


def test_a_curated_month_does_not_claim_the_source_date_it_replaced() -> None:
    outcome = collection_date(PARAMETERS, view(date="Jan-2015", decisions={
        LEDGER_DATE_FIELD: "2014-01"
    }))
    assert outcome.evidence_basis == BASIS_CURATED_DATE
    assert outcome.evidence_basis != BASIS_DEPOSITED_MONTH
    assert outcome.source_value == "2014-01"
    assert outcome.source_field == f"ledger:{LEDGER_DATE_FIELD}"


def test_a_year_override_names_its_ledger_field_on_both_columns() -> None:
    record = view(date="2010", decisions={LEDGER_YEAR_FIELD: "2005"})
    outcome = collection_date(PARAMETERS, record)
    assert (outcome.value, outcome.evidence_basis, outcome.source_field, outcome.source_value) == (
        "2005",
        BASIS_CURATED_YEAR,
        f"ledger:{LEDGER_YEAR_FIELD}",
        "2005",
    )
    assert outcome.manual_override is True

    precision = collection_date_precision(PARAMETERS, record)
    assert (
        precision.value,
        precision.evidence_basis,
        precision.source_field,
        precision.source_value,
    ) == ("year", BASIS_CURATED_YEAR, f"ledger:{LEDGER_YEAR_FIELD}", "2005")
    assert precision.manual_override is True


def test_an_uncurated_record_still_projects_the_shape_of_its_qualifier() -> None:
    """No decision, no change: the precision is derived from the deposited qualifier."""
    outcome = collection_date_precision(PARAMETERS, view(date="Jan-2015"))
    assert (outcome.value, outcome.evidence_basis, outcome.source_field) == (
        "month",
        BASIS_DEPOSITED_PRECISION,
        QUALIFIER_DATE_SOURCE,
    )
    assert outcome.manual_override is False


def test_the_year_recorded_beside_an_empty_bound_is_the_curated_one() -> None:
    """`collection_year_earliest`/`_latest` are blank off a range, and say what year was read.

    Either date decision is read before the qualifier, so `ON604878` records `2020` rather than
    the `2021` it deposits and `KP004228` records `2013` rather than the `1909` of the date its
    decision rejects. The second of those was the qualifier-first order the rule shipped with;
    correcting it was V6-7.
    """
    for date, decisions, expected in (
        ("06-Jul-1909", {LEDGER_YEAR_FIELD: "2013"}, "2013"),
        ("", {LEDGER_YEAR_FIELD: "2013"}, "2013"),
        ("2021", {LEDGER_DATE_FIELD: "2020-12-24"}, "2020"),
    ):
        outcomes = collection_year_bounds(
            BOUNDS_PARAMETERS, view(date=date, decisions=decisions)
        )
        for outcome in outcomes.values():
            assert outcome.value == ""
            assert outcome.source_value == expected
