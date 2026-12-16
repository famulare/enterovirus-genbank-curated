"""Epidemiological context rules: `specimen_type`, `sample_origin`, and `surveillance_stream`.

Each rule checks active ledger decisions first, then structured GenBank qualifiers (`/host`,
`/isolation_source`, `/environmental_sample`) or record `division`, and declines (`unresolved`)
where the record does not establish the answer.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from enterovirus_genbank_curated.derive.outcome import (
    BASIS_UNRESOLVED,
    PREFIX_DERIVED,
    PREFIX_LEDGER,
    PREFIX_QUALIFIER,
    PREFIX_RECORD,
    RecordView,
    RuleOutcome,
)
from enterovirus_genbank_curated.derive.partition import POLIOVIRUS, resolved_partition
from enterovirus_genbank_curated.registry.rules import rule_implementation

ISOLATION_SOURCE_QUALIFIER = "isolation_source"
QUALIFIER_ISOLATION_SOURCE = f"{PREFIX_QUALIFIER}{ISOLATION_SOURCE_QUALIFIER}"

BASIS_CURATED_SPECIMEN = "curated_specimen"
BASIS_ISOLATION_SOURCE = "isolation_source_keyword"
UNRESOLVED_NO_KEYWORD = "no_specimen_keyword_in_isolation_source"
UNRESOLVED_AMBIGUOUS = "multiple_specimen_keywords"
# Distinct from "no keyword matched": a record that deposited nothing cannot be resolved by any
# pattern change, so it must not be advised as a rule-parameter fix. See `curate/queue.py`.
UNRESOLVED_NO_SOURCE = "no_isolation_source_deposited"
LEDGER_SPECIMEN_FIELD = "specimen_type"


def matching_specimen_types(patterns: Mapping[str, str], isolation_source: str) -> set[str]:
    """Every declared specimen category whose pattern matches, so ambiguity is visible.

    Returning the whole set rather than the first hit is what makes declining possible: a source
    naming two specimens is a fact about the record, and collapsing it to one by iteration order
    would hide that behind a plausible answer.
    """
    text = isolation_source.strip().lower()
    if not text:
        return set()
    return {value for value, pattern in patterns.items() if re.search(pattern, text)}


@rule_implementation(
    "derive.epi.specimen_type",
    parameters=("patterns",),
    evidence_bases=(BASIS_CURATED_SPECIMEN, BASIS_ISOLATION_SOURCE),
)
def specimen_type(parameters: Mapping[str, Any], view: RecordView) -> RuleOutcome:
    asserted = view.decisions.get(LEDGER_SPECIMEN_FIELD)
    if asserted:
        return RuleOutcome(
            value=asserted,
            evidence_basis=BASIS_CURATED_SPECIMEN,
            source_field=f"{PREFIX_LEDGER}{LEDGER_SPECIMEN_FIELD}",
            source_value=asserted,
            manual_override=True,
        )

    source = view.qualifier(ISOLATION_SOURCE_QUALIFIER)
    matched = matching_specimen_types(parameters["patterns"], source)

    if not source.strip():
        reason = UNRESOLVED_NO_SOURCE
    elif not matched:
        reason = UNRESOLVED_NO_KEYWORD
    elif len(matched) > 1:
        reason = UNRESOLVED_AMBIGUOUS
    else:
        return RuleOutcome(
            value=matched.pop(),
            evidence_basis=BASIS_ISOLATION_SOURCE,
            source_field=QUALIFIER_ISOLATION_SOURCE,
            source_value=source,
        )
    return RuleOutcome(
        value="",
        evidence_basis=BASIS_UNRESOLVED,
        source_field=QUALIFIER_ISOLATION_SOURCE if source.strip() else "",
        source_value=source,
        unresolved_reason=reason,
    )


HOST_QUALIFIER = "host"
QUALIFIER_HOST = f"{PREFIX_QUALIFIER}{HOST_QUALIFIER}"
DIVISION_FIELD = "division"
RECORD_DIVISION = f"{PREFIX_RECORD}{DIVISION_FIELD}"
DERIVED_VIRUS_GROUP = f"{PREFIX_DERIVED}virus_group"

BASIS_CURATED_ORIGIN = "curated_origin"
BASIS_HOST_SPECIES = "host_species"
BASIS_HUMAN_SPECIMEN = "human_specimen"
BASIS_GENBANK_DIVISION = "genbank_division"
UNRESOLVED_OUTSIDE_POLIOVIRUS = "not_determined_outside_poliovirus"
UNRESOLVED_NO_ORIGIN_EVIDENCE = "no_host_or_specimen_evidence"
UNRESOLVED_FOLLOWS_PARTITION = "follows_unresolved_virus_group"
LEDGER_ORIGIN_FIELD = "origin_class"


@rule_implementation(
    "derive.epi.sample_origin",
    parameters=(
        "human_host_pattern",
        "human_specimen_pattern",
        "origins",
        "origin_by_division",
    ),
    evidence_bases=(
        BASIS_CURATED_ORIGIN,
        BASIS_HOST_SPECIES,
        BASIS_HUMAN_SPECIMEN,
        BASIS_GENBANK_DIVISION,
    ),
)
def sample_origin(parameters: Mapping[str, Any], view: RecordView) -> RuleOutcome:
    """Who was sampled, from ledger, `/host`, GenBank division, or poliovirus specimen text."""
    asserted = view.decisions.get(LEDGER_ORIGIN_FIELD)
    if asserted:
        return RuleOutcome(
            value=asserted,
            evidence_basis=BASIS_CURATED_ORIGIN,
            source_field=f"{PREFIX_LEDGER}{LEDGER_ORIGIN_FIELD}",
            source_value=asserted,
            manual_override=True,
        )

    origins = parameters["origins"]
    host = view.qualifier(HOST_QUALIFIER).strip().lower()
    if host:
        human = re.search(parameters["human_host_pattern"], host) is not None
        return RuleOutcome(
            value=origins["human"] if human else origins["non_human"],
            evidence_basis=BASIS_HOST_SPECIES,
            source_field=QUALIFIER_HOST,
            source_value=host,
        )

    division = parameters["origin_by_division"].get(view.record.get(DIVISION_FIELD, ""))
    if division:
        return RuleOutcome(
            value=division,
            evidence_basis=BASIS_GENBANK_DIVISION,
            source_field=RECORD_DIVISION,
            source_value=view.record.get(DIVISION_FIELD, ""),
        )

    # With no host or division, the specimen-text fallback is calibrated on poliovirus only;
    # non-polio records decline rather than applying an uncalibrated heuristic.
    partition = resolved_partition(view)
    if not partition:
        return RuleOutcome(
            value="",
            evidence_basis=BASIS_UNRESOLVED,
            source_field=DERIVED_VIRUS_GROUP,
            source_value=view.record.get("organism_name", ""),
            unresolved_reason=UNRESOLVED_FOLLOWS_PARTITION,
        )
    if partition != POLIOVIRUS:
        return RuleOutcome(
            value="",
            evidence_basis=BASIS_UNRESOLVED,
            source_field=DERIVED_VIRUS_GROUP,
            source_value=partition,
            unresolved_reason=UNRESOLVED_OUTSIDE_POLIOVIRUS,
        )

    specimen = view.qualifier(ISOLATION_SOURCE_QUALIFIER).strip().lower()
    if specimen and re.search(parameters["human_specimen_pattern"], specimen):
        return RuleOutcome(
            value=origins["human"],
            evidence_basis=BASIS_HUMAN_SPECIMEN,
            source_field=QUALIFIER_ISOLATION_SOURCE,
            source_value=specimen,
        )
    return RuleOutcome(
        value="",
        evidence_basis=BASIS_UNRESOLVED,
        source_field=QUALIFIER_ISOLATION_SOURCE if specimen else "",
        source_value=specimen,
        unresolved_reason=UNRESOLVED_NO_ORIGIN_EVIDENCE,
    )


ENVIRONMENTAL_FLAG_QUALIFIER = "environmental_sample"
QUALIFIER_ENVIRONMENTAL_FLAG = f"{PREFIX_QUALIFIER}{ENVIRONMENTAL_FLAG_QUALIFIER}"
LEDGER_STREAM_FIELD = "sampling_frame"

BASIS_CURATED_STREAM = "curated_stream"
BASIS_SPECIMEN_CONTEXT = "specimen_context"
BASIS_ENVIRONMENTAL_FLAG = "environmental_sample_flag"
UNRESOLVED_NO_STREAM_EVIDENCE = "no_surveillance_context_in_record"


@rule_implementation(
    "derive.epi.surveillance_stream",
    parameters=("streams", "individual_specimen_pattern"),
    evidence_bases=(BASIS_CURATED_STREAM, BASIS_SPECIMEN_CONTEXT, BASIS_ENVIRONMENTAL_FLAG),
)
def surveillance_stream(parameters: Mapping[str, Any], view: RecordView) -> RuleOutcome:
    """Which surveillance system produced the sample; declines where the record does not say."""
    streams = parameters["streams"]
    asserted = view.decisions.get(LEDGER_STREAM_FIELD)
    if asserted:
        return RuleOutcome(
            value=asserted,
            evidence_basis=BASIS_CURATED_STREAM,
            source_field=f"{PREFIX_LEDGER}{LEDGER_STREAM_FIELD}",
            source_value=asserted,
            manual_override=True,
        )

    specimen = view.qualifier(ISOLATION_SOURCE_QUALIFIER).strip().lower()
    if re.search(streams["environmental_pattern"], specimen):
        stream = streams["environmental"]
    elif re.search(streams["healthy_pattern"], specimen):
        stream = streams["healthy_community"]
    elif re.search(streams["clinical_pattern"], specimen):
        stream = streams["afp_clinical"]
    else:
        stream = ""

    if stream:
        return RuleOutcome(
            value=stream,
            evidence_basis=BASIS_SPECIMEN_CONTEXT,
            source_field=QUALIFIER_ISOLATION_SOURCE,
            source_value=specimen,
        )

    # `/environmental_sample` is a valueless flag evaluated below `/isolation_source` so an
    # individual clinical specimen (e.g. stool) is not mislabelled as environmental sewage.
    if ENVIRONMENTAL_FLAG_QUALIFIER in view.qualifiers and not re.search(
        parameters["individual_specimen_pattern"], specimen
    ):
        return RuleOutcome(
            value=streams["environmental"],
            evidence_basis=BASIS_ENVIRONMENTAL_FLAG,
            source_field=QUALIFIER_ENVIRONMENTAL_FLAG,
            source_value=specimen,
        )

    partition = resolved_partition(view)
    if not partition:
        return RuleOutcome(
            value="",
            evidence_basis=BASIS_UNRESOLVED,
            source_field=DERIVED_VIRUS_GROUP,
            source_value=view.record.get("organism_name", ""),
            unresolved_reason=UNRESOLVED_FOLLOWS_PARTITION,
        )
    if partition != POLIOVIRUS:
        return RuleOutcome(
            value="",
            evidence_basis=BASIS_UNRESOLVED,
            source_field=DERIVED_VIRUS_GROUP,
            source_value=partition,
            unresolved_reason=UNRESOLVED_OUTSIDE_POLIOVIRUS,
        )

    return RuleOutcome(
        value="",
        evidence_basis=BASIS_UNRESOLVED,
        source_field=QUALIFIER_ISOLATION_SOURCE if specimen else "",
        source_value=specimen,
        unresolved_reason=UNRESOLVED_NO_STREAM_EVIDENCE,
    )
