"""Collection date, precision, and interval bounds (`R-DATE-2`, `R-DATE-PRECISION-2`).

Precedence: active ledger decisions (`collection_date_curated` or `collection_year_curated`,
mutually exclusive per accession), then deposited `/collection_date`, then poliovirus surveillance
identifiers (`derive/date_identifiers.py`) bounded by the catalog's plausibility window and
submission-year ceiling. Records with no date emit blank `collection_date` and
`collection_date_precision = "NA"`.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from enterovirus_genbank_curated.contracts import ContractError, validate_calendar_date
from enterovirus_genbank_curated.derive.date_identifiers import (
    EXPLICIT_CONVENTION,
    explicit_designation_year,
    identifier_year,
)
from enterovirus_genbank_curated.derive.outcome import (
    BASIS_UNRESOLVED,
    PREFIX_LEDGER,
    RecordView,
    RuleOutcome,
)
from enterovirus_genbank_curated.derive.partition import POLIOVIRUS, resolved_partition
from enterovirus_genbank_curated.registry.rules import rule_implementation

DATE_QUALIFIER = "collection_date"

PRECISION_DAY = "day"
PRECISION_MONTH = "month"
PRECISION_YEAR = "year"
PRECISION_RANGE = "range"
# The rewrite's own value, replacing the release's `unknown` for a record that deposited no date.
PRECISION_NOT_APPLICABLE = "NA"

BASIS_CURATED_DATE = "curated_date"
BASIS_CURATED_YEAR = "curated_year"
BASIS_DEPOSITED_DATE = "deposited_date"
BASIS_DEPOSITED_MONTH = "deposited_month"
BASIS_DEPOSITED_YEAR = "deposited_year"
BASIS_DEPOSITED_RANGE_MIDPOINT = "deposited_range_midpoint"
BASIS_DEPOSITED_DATE_RANGE = "deposited_date_range"
BASIS_DEPOSITED_PRECISION = "deposited_date_precision"
BASIS_NO_DATE = "no_date_deposited"
BASIS_IDENTIFIER_YEAR = "surveillance_identifier_year"

IDENTIFIER_PARAMETERS = (
    "minimum_inferred_year",
    "maximum_inferred_year",
    "two_digit_year_pivot",
    "enforce_submission_year_ceiling",
)
IDENTIFIER_SOURCE_PREFIX = "identifier:"
QUALIFIER_DATE_SOURCE = f"qualifier:{DATE_QUALIFIER}"

LEDGER_YEAR_FIELD = "collection_year_curated"
# Precision-carrying sibling of `collection_year_curated`. Its value is the whole corrected date
# and its *shape* is the published precision, so a curator who corroborated the month or the day
# can say so. Nothing is ever inherited from the deposited date: a rejected submitter month or
# day cannot reappear.
LEDGER_DATE_FIELD = "collection_date_curated"
LEDGER_DATE_FIELDS = (LEDGER_DATE_FIELD, LEDGER_YEAR_FIELD)
UNRESOLVED_UNPARSEABLE = "collection_date_not_parseable"

# The shapes `collection_date_curated` may assert, and the precision each one declares. A range is
# absent deliberately: an interval is something a depositor wrote in `/collection_date`, and the
# midpoint convention that serves it is not a thing a curator asserts directly.
_CURATED_PRECISIONS = (
    (re.compile(r"^\d{4}$"), PRECISION_YEAR),
    (re.compile(r"^\d{4}-\d{2}$"), PRECISION_MONTH),
    (re.compile(r"^\d{4}-\d{2}-\d{2}$"), PRECISION_DAY),
)

_MONTHS = {
    name: number
    for number, name in enumerate(
        ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1
    )
}
_YEAR = re.compile(r"^\d{4}$")
_YEAR_MONTH = re.compile(r"^(\d{4})-(\d{2})$")
_ISO_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DD_MON_YYYY = re.compile(r"^(\d{2})-([A-Za-z]{3})-(\d{4})$")
_MON_YYYY = re.compile(r"^([A-Za-z]{3})-(\d{4})$")
_FIRST_YEAR = re.compile(r"(\d{4})")


def normalize_collection_date(value: str) -> tuple[str, str]:
    """`(iso_value, precision)` for one `/collection_date`, or `("", "")` when it cannot be read.

    GenBank permits several spellings of one precision — `06-Jul-1909` and `1909-07-06` are both
    day-precision — so the shape is normalized before the precision is named, not after.
    """
    raw = value.strip()
    if not raw:
        return "", ""
    if "/" in raw:
        first, _, second = raw.partition("/")
        start, end = _year_of(first), _year_of(second)
        if not (start and end):
            return "", ""
        return str((int(start) + int(end)) // 2), PRECISION_RANGE
    if _YEAR.match(raw):
        return raw, PRECISION_YEAR
    if _YEAR_MONTH.match(raw) or _ISO_DAY.match(raw):
        return raw, PRECISION_MONTH if _YEAR_MONTH.match(raw) else PRECISION_DAY
    day = _DD_MON_YYYY.match(raw)
    if day and day.group(2).lower() in _MONTHS:
        return f"{day.group(3)}-{_MONTHS[day.group(2).lower()]:02d}-{day.group(1)}", PRECISION_DAY
    month = _MON_YYYY.match(raw)
    if month and month.group(1).lower() in _MONTHS:
        return f"{month.group(2)}-{_MONTHS[month.group(1).lower()]:02d}", PRECISION_MONTH
    return "", ""


def _year_of(value: str) -> str:
    found = _FIRST_YEAR.search(value.strip())
    return found.group(1) if found else ""


@dataclass(frozen=True)
class _Resolved:
    """What a record's date is, and what established it."""

    value: str
    precision: str
    from_decision: bool = False
    # Which ledger field asserted it, on a decision row and nowhere else, so the provenance can
    # name the assertion rather than only flag that one happened.
    decision_field: str = ""
    # Set only when the year was read out of a surveillance identifier: which naming convention
    # matched, and the token it matched. Empty on every other row.
    convention: str = ""
    token: str = ""


def curated_precision(asserted: str) -> str:
    """The precision a `collection_date_curated` value declares by its shape."""
    for shape, precision in _CURATED_PRECISIONS:
        if shape.match(asserted):
            validate_calendar_date(asserted, context=LEDGER_DATE_FIELD)
            return precision
    raise ContractError(
        f"{LEDGER_DATE_FIELD}={asserted!r} is not YYYY, YYYY-MM or YYYY-MM-DD, so it declares no "
        f"precision; the ledger schema constrains this shape and something has bypassed it"
    )


def _deposited_date(view: RecordView) -> _Resolved:
    """The ledger and the `/collection_date` qualifier only; `NA` when neither carries a date.

    The ledger is consulted first and wins outright. Two of the active date decisions correct a
    submitter error: `/collection_date=06-Jul-1909` on a 2013 isolate. A rule preferring the source
    qualifier would reinstate a date the curator has already rejected.

    Two ledger fields can carry that correction and they differ only in what precision they can
    express. `collection_year_curated` asserts a year and publishes year precision.
    `collection_date_curated` asserts the whole date and publishes the precision its shape
    declares. **Neither reads the deposited date at all**, so month and day are published only
    where a curator wrote them down — the property that made the year-only override safe, kept
    while it stops costing supported precision. Both active on one record is a build failure
    rather than a precedence rule: two curators' assertions about one cell that nobody has
    reconciled is the disagreement, and picking a winner would bury it.
    """
    asserted_by = {
        field: value for field in LEDGER_DATE_FIELDS if (value := view.decisions.get(field))
    }
    if len(asserted_by) > 1:
        raise ContractError(
            f"{view.accession} carries both {LEDGER_DATE_FIELD}={asserted_by[LEDGER_DATE_FIELD]!r} "
            f"and {LEDGER_YEAR_FIELD}={asserted_by[LEDGER_YEAR_FIELD]!r}; one record's collection "
            f"date is asserted by one decision, so these two have to be reconciled in the ledger"
        )
    if asserted := asserted_by.get(LEDGER_DATE_FIELD):
        return _Resolved(
            asserted,
            curated_precision(asserted),
            from_decision=True,
            decision_field=LEDGER_DATE_FIELD,
        )
    if asserted := asserted_by.get(LEDGER_YEAR_FIELD):
        return _Resolved(
            asserted, PRECISION_YEAR, from_decision=True, decision_field=LEDGER_YEAR_FIELD
        )
    raw = view.qualifier(DATE_QUALIFIER)
    value, precision = normalize_collection_date(raw)
    if not precision:
        # A deposited date the parser cannot read is NOT an absent date. Calling it `NA` would
        # assert "this record has no date", the same false determination both deliberate breaks
        # corrected elsewhere. It declines instead, which also routes it to the curation queue.
        # No such value exists in the corpus today, and a test pins that zero, so a raw refresh
        # introducing `>2013` or `20130706` surfaces rather than being silently mislabelled.
        return _Resolved("", "") if raw.strip() else _Resolved("", PRECISION_NOT_APPLICABLE)
    return _Resolved(value, precision)


def _resolved_date(parameters: Mapping[str, Any], view: RecordView) -> _Resolved:
    """The deposited date, or failing that a year read out of a surveillance identifier.

    Last, deliberately. A deposited date and a curator's decision are both statements about this
    record; a year read out of a strain name is an inference from a naming convention, and it may
    only speak where neither of the other two does. It also may not speak over a *decline*: a
    deposited date the parser cannot read means something is wrong with that record, and answering
    it from its name would bury the problem rather than queue it.

    The conventions are poliovirus-surveillance-specific — GPEI EPID numbering — so the inference is
    gated on the curated partition, the upstream stage's own decision of 2026-05-29. A record whose
    partition is itself undecided is not inferred from either; it keeps the `NA` it has today rather
    than acquiring a new decline class, because no year was ever claimed for it.
    """
    deposited = _deposited_date(view)
    if deposited.precision != PRECISION_NOT_APPLICABLE:
        return deposited
    if resolved_partition(view) != POLIOVIRUS:
        return deposited
    enforce_ceiling = parameters["enforce_submission_year_ceiling"]
    if enforce_ceiling not in {"true", "false"}:
        raise ValueError(
            f"enforce_submission_year_ceiling must be 'true' or 'false', got {enforce_ceiling!r}"
        )
    ceiling = view.submission_year if enforce_ceiling == "true" else None
    window = {
        "minimum": int(parameters["minimum_inferred_year"]),
        "maximum": int(parameters["maximum_inferred_year"]),
        "submission_year": ceiling,
    }
    year, _convention_or_suppressor, token = identifier_year(
        view, pivot=int(parameters["two_digit_year_pivot"]), **window
    )
    if year:
        return _Resolved(year, PRECISION_YEAR, convention=_convention_or_suppressor, token=token)
    # A suppressing convention stops the *cascade*, not this second pass: it fires because the text
    # is full of numeric tokens that carry no year, which says nothing about whether a strain
    # designation also spells one out. Fourteen `FR7155xx` records prove it — their `/isolate`
    # `30-ROU-2008` states 2008, and their `taxon:909391` is a six-digit token the suppressor
    # matches first. Returning early here left all fourteen undated.
    explicit = explicit_designation_year(view, **window)
    if explicit:
        return _Resolved(
            explicit,
            PRECISION_YEAR,
            convention=EXPLICIT_CONVENTION,
            token=explicit,
        )
    return deposited


def _identifier_source_field(convention: str) -> str:
    return f"{IDENTIFIER_SOURCE_PREFIX}{convention}"


# Which `evidence_basis` and `source_field` a curated date is recorded under, by the ledger field
# that asserted it. Both rules use it, so the two columns of one decision cannot describe their
# provenance differently.
_DECISION_PROVENANCE = {
    LEDGER_YEAR_FIELD: (BASIS_CURATED_YEAR, f"{PREFIX_LEDGER}{LEDGER_YEAR_FIELD}"),
    LEDGER_DATE_FIELD: (BASIS_CURATED_DATE, f"{PREFIX_LEDGER}{LEDGER_DATE_FIELD}"),
}


@rule_implementation(
    "derive.dates.collection_date_precision",
    parameters=("precisions", "not_applicable", *IDENTIFIER_PARAMETERS),
    evidence_bases=(
        BASIS_DEPOSITED_PRECISION,
        BASIS_NO_DATE,
        BASIS_IDENTIFIER_YEAR,
        BASIS_CURATED_YEAR,
        BASIS_CURATED_DATE,
    ),
)
def collection_date_precision(parameters: Mapping[str, Any], view: RecordView) -> RuleOutcome:
    """Precision is the shape of whatever established the date, curated assertion included."""
    resolved = _resolved_date(parameters, view)
    precision = resolved.precision
    if not precision:
        return RuleOutcome(
            value="",
            evidence_basis=BASIS_UNRESOLVED,
            source_field=QUALIFIER_DATE_SOURCE,
            source_value=view.qualifier(DATE_QUALIFIER),
            unresolved_reason=UNRESOLVED_UNPARSEABLE,
        )
    if precision == PRECISION_NOT_APPLICABLE:
        return RuleOutcome(
            value=parameters["not_applicable"],
            evidence_basis=BASIS_NO_DATE,
            source_field="",
            source_value="",
        )
    declared = parameters["precisions"]
    if precision not in declared:
        raise ValueError(f"{precision!r} is not one of the declared precisions {declared}")
    if resolved.convention:
        return RuleOutcome(
            value=precision,
            evidence_basis=BASIS_IDENTIFIER_YEAR,
            source_field=_identifier_source_field(resolved.convention),
            source_value=resolved.token,
        )
    if resolved.decision_field:
        basis, source_field = _DECISION_PROVENANCE[resolved.decision_field]
        return RuleOutcome(
            value=precision,
            evidence_basis=basis,
            source_field=source_field,
            source_value=resolved.value,
            manual_override=True,
        )
    return RuleOutcome(
        value=precision,
        evidence_basis=BASIS_DEPOSITED_PRECISION,
        source_field=QUALIFIER_DATE_SOURCE,
        source_value=view.qualifier(DATE_QUALIFIER),
    )


@rule_implementation(
    "derive.dates.collection_date",
    parameters=("output_pattern", "precisions", *IDENTIFIER_PARAMETERS),
    evidence_bases=(
        BASIS_CURATED_DATE,
        BASIS_CURATED_YEAR,
        BASIS_DEPOSITED_DATE,
        BASIS_DEPOSITED_MONTH,
        BASIS_DEPOSITED_YEAR,
        BASIS_DEPOSITED_RANGE_MIDPOINT,
        BASIS_NO_DATE,
        BASIS_IDENTIFIER_YEAR,
    ),
)
def collection_date(parameters: Mapping[str, Any], view: RecordView) -> RuleOutcome:
    """Precision-driven collection date, normalized to ISO shape."""
    resolved = _resolved_date(parameters, view)
    value, precision = resolved.value, resolved.precision
    if not precision:
        return RuleOutcome(
            value="",
            evidence_basis=BASIS_UNRESOLVED,
            source_field=QUALIFIER_DATE_SOURCE,
            source_value=view.qualifier(DATE_QUALIFIER),
            unresolved_reason=UNRESOLVED_UNPARSEABLE,
        )
    if precision == PRECISION_NOT_APPLICABLE:
        return RuleOutcome(
            value="",
            evidence_basis=BASIS_NO_DATE,
            source_field="",
            source_value="",
        )
    if not re.match(parameters["output_pattern"], value):
        raise ValueError(f"{value!r} does not match the declared output pattern")
    if resolved.convention:
        return RuleOutcome(
            value=value,
            evidence_basis=BASIS_IDENTIFIER_YEAR,
            source_field=_identifier_source_field(resolved.convention),
            source_value=resolved.token,
        )
    if resolved.from_decision:
        basis, source_field = _DECISION_PROVENANCE[resolved.decision_field]
        return RuleOutcome(
            value=value,
            evidence_basis=basis,
            source_field=source_field,
            source_value=value,
            manual_override=True,
        )
    basis = {
        PRECISION_DAY: BASIS_DEPOSITED_DATE,
        PRECISION_MONTH: BASIS_DEPOSITED_MONTH,
        PRECISION_YEAR: BASIS_DEPOSITED_YEAR,
        PRECISION_RANGE: BASIS_DEPOSITED_RANGE_MIDPOINT,
    }[precision]
    return RuleOutcome(
        value=value,
        evidence_basis=basis,
        source_field=QUALIFIER_DATE_SOURCE,
        source_value=view.qualifier(DATE_QUALIFIER),
    )


EARLIEST_FIELD = "collection_year_earliest"
LATEST_FIELD = "collection_year_latest"
BASIS_NOT_A_RANGE = "not_a_range"


def interval_endpoint_years(value: str) -> tuple[str, str]:
    """The two endpoint years of a GenBank date interval, or `("", "")` if it is not one."""
    if "/" not in value:
        return "", ""
    first, _, second = value.partition("/")
    start, end = _year_of(first), _year_of(second)
    return (start, end) if start and end else ("", "")


@rule_implementation(
    "derive.dates.collection_year_bounds",
    parameters=("populated_when_precision_is",),
    evidence_bases=(BASIS_DEPOSITED_DATE_RANGE, BASIS_NOT_A_RANGE, BASIS_NO_DATE),
    fields=(EARLIEST_FIELD, LATEST_FIELD),
)
def collection_year_bounds(
    parameters: Mapping[str, Any], view: RecordView
) -> dict[str, RuleOutcome]:
    """Both interval endpoints, populated only for a `range` and blank on every other row."""
    raw = view.qualifier(DATE_QUALIFIER)
    resolved = _deposited_date(view)
    precision = resolved.precision
    ranged = parameters["populated_when_precision_is"]

    if precision == ranged:
        earliest, latest = interval_endpoint_years(raw)
        return {
            field: RuleOutcome(
                value=value,
                evidence_basis=BASIS_DEPOSITED_DATE_RANGE,
                source_field=QUALIFIER_DATE_SOURCE,
                source_value=raw,
            )
            for field, value in ((EARLIEST_FIELD, earliest), (LATEST_FIELD, latest))
        }

    if not precision:
        return {
            field: RuleOutcome(
                value="",
                evidence_basis=BASIS_UNRESOLVED,
                source_field=QUALIFIER_DATE_SOURCE,
                source_value=raw,
                unresolved_reason=UNRESOLVED_UNPARSEABLE,
            )
            for field in (EARLIEST_FIELD, LATEST_FIELD)
        }

    if precision == PRECISION_NOT_APPLICABLE:
        return {
            field: RuleOutcome(
                value="",
                evidence_basis=BASIS_NO_DATE,
                source_field="",
                source_value="",
            )
            for field in (EARLIEST_FIELD, LATEST_FIELD)
        }

    if resolved.decision_field:
        return {
            field: RuleOutcome(
                value="",
                evidence_basis=BASIS_NOT_A_RANGE,
                source_field=f"{PREFIX_LEDGER}{resolved.decision_field}",
                source_value=_year_of(resolved.value),
                manual_override=True,
            )
            for field in (EARLIEST_FIELD, LATEST_FIELD)
        }

    return {
        field: RuleOutcome(
            value="",
            evidence_basis=BASIS_NOT_A_RANGE,
            source_field=QUALIFIER_DATE_SOURCE,
            source_value=_year_of(raw),
        )
        for field in (EARLIEST_FIELD, LATEST_FIELD)
    }
