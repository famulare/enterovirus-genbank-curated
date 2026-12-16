"""`engineered_or_construct` (`R-CONSTRUCT-2`): assembled or directed-selection constructs.

Precedence: active ledger adjudications, explicit open-adjudication declines, structural synthetic
signals (`division == "SYN"` or `organism_name == "synthetic construct"`), and byte-identical
sequence group promotion so identical genotypes receive consistent labels across deposits.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from enterovirus_genbank_curated.derive.outcome import (
    BASIS_UNRESOLVED,
    PREFIX_LEDGER,
    PREFIX_RECORD,
    RecordView,
    RuleOutcome,
)
from enterovirus_genbank_curated.registry.rules import rule_implementation

DIVISION_FIELD = "division"
ORGANISM_FIELD = "organism_name"
DIGEST_FIELD = "sequence_sha256"
LEDGER_ENGINEERED_FIELD = "engineered_or_construct"

TRUE = "TRUE"
FALSE = "FALSE"

BASIS_LEDGER = "curated_adjudication"
BASIS_STRUCTURAL = "synthetic_division_or_organism"
BASIS_STRUCTURAL_GROUP = "synthetic_byte_identical_group"
BASIS_NO_SIGNAL = "no_structural_synthetic_signal"

UNRESOLVED_CURATOR_OPEN = "adjudication_open_directed_selection"

# §5.1 and Appendix B leave exactly this pair undecided. Named rather than inferred, because a rule
# cannot derive "the curator has not ruled on this" from the record.
ADJUDICATION_OPEN = frozenset({"LY501105", "LZ216100"})


def _structural(record: Mapping[str, str]) -> bool:
    return (
        record.get(DIVISION_FIELD, "") == "SYN"
        or record.get(ORGANISM_FIELD, "").strip().lower() == "synthetic construct"
    )


@rule_implementation(
    "derive.engineered.engineered_or_construct",
    parameters=(),
    evidence_bases=(BASIS_LEDGER, BASIS_STRUCTURAL, BASIS_STRUCTURAL_GROUP, BASIS_NO_SIGNAL),
)
def engineered_or_construct(parameters: Mapping[str, Any], view: RecordView) -> RuleOutcome:
    """Curated adjudication first, then the structured signal promoted across identical bytes."""
    del parameters

    asserted = view.decisions.get(LEDGER_ENGINEERED_FIELD)
    if asserted:
        return RuleOutcome(
            value=asserted,
            evidence_basis=BASIS_LEDGER,
            source_field=f"{PREFIX_LEDGER}{LEDGER_ENGINEERED_FIELD}",
            source_value=asserted,
            manual_override=True,
        )

    if view.accession in ADJUDICATION_OPEN:
        return RuleOutcome(
            value="",
            evidence_basis=BASIS_UNRESOLVED,
            source_field=f"{PREFIX_RECORD}{DIVISION_FIELD}",
            source_value=view.record.get(DIVISION_FIELD, ""),
            unresolved_reason=UNRESOLVED_CURATOR_OPEN,
        )

    if _structural(view.record):
        signal = (
            f"{DIVISION_FIELD}={view.record.get(DIVISION_FIELD, '')}, "
            f"{ORGANISM_FIELD}={view.record.get(ORGANISM_FIELD, '')}"
        )
        return RuleOutcome(
            value=TRUE,
            evidence_basis=BASIS_STRUCTURAL,
            source_field=f"{PREFIX_RECORD}{DIVISION_FIELD}",
            source_value=signal,
        )

    twins = [record for record in view.byte_identical if _structural(record)]
    if twins:
        return RuleOutcome(
            value=TRUE,
            evidence_basis=BASIS_STRUCTURAL_GROUP,
            source_field=f"{PREFIX_RECORD}{DIGEST_FIELD}",
            source_value=twins[0]["version"],
        )

    return RuleOutcome(
        value=FALSE,
        evidence_basis=BASIS_NO_SIGNAL,
        source_field=f"{PREFIX_RECORD}{DIVISION_FIELD}",
        source_value=view.record.get(DIVISION_FIELD, ""),
    )
