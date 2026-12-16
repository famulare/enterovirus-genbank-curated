"""Poliovirus membership, and the two canonical columns that follow from it.

`virus_group` gates `sequence_scope`, `curation_status`, `poliovirus_classification` and the whole
epi partition, so getting it wrong quietly would make four later columns look right for the wrong
reason. That is why this rule returns **unresolved** rather than a default.

## The predicate, and why "not named poliovirus" is not the same as "not poliovirus"

Poliovirus sits inside one enterovirus species: *Enterovirus C*, which ICTV has since renamed
*Enterovirus coxsackiepol*. So a GenBank organism name determines polio membership only when it
names something at or below the type level:

* a name containing `poliovirus` determines **poliovirus**;
* a specific non-polio type (`Coxsackievirus A24`, `Echovirus 6`, `Enterovirus D68`) determines
  **non-polio**, and so does a species that cannot contain poliovirus (`Enterovirus B`);
* a name that is the polio-containing species itself, the bare genus, or not a virus identification
  at all determines **nothing**. Those are `UNINFORMATIVE_ORGANISMS`.

An earlier draft of this rule defaulted the uninformative names to non-polio. Measured against the
release that scores 98.3%, which looks like success and is a guess on 414 records — and the guess
would then be inherited by four downstream columns. The uninformative population is **1,765
records**, not 414; 414 is merely where the guess would have landed wrong. Sizing the ambiguity by
its disagreements rather than by its inputs is the mistake this docstring exists to prevent.

Upstream resolved these by capsid amino-acid distance to a poliovirus reference (R-MEMBERSHIP-AA-1),
which the sequence stage now implements for carve membership. Within the carve the ledger resolves
some: 17 by an explicit `is_poliovirus` decision, and a further 259 because a curated
*classification* entails membership — see `_membership`. R-MEMBERSHIP-AA-1's own two-sided band
resolves more of the rest directly: a record named only `Enterovirus C`, `Enterovirus sp.`,
`unidentified` or `synthetic construct` (`UNINFORMATIVE_ORGANISMS`) whose capsid sits under 8%
amino- acid distance from the nearest poliovirus reference *is* poliovirus, and one at or above 15%
is not — `derive.evidence.measure_poliovirus_membership_band`, read here as
`RecordView.membership_evidence`. The 8-15% middle, and anything below the 50-codon floor, stays
declined; nothing here is a guess standing in for a name that would not commit.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from enterovirus_genbank_curated.derive.outcome import (
    BASIS_UNRESOLVED,
    MEMBERSHIP_BAND_CODONS_KEY,
    MEMBERSHIP_BAND_DISTANCE_KEY,
    MEMBERSHIP_BAND_KEY,
    MEMBERSHIP_BAND_REFERENCE_KEY,
    MEMBERSHIP_BAND_SEROTYPE_KEY,
    PREFIX_DERIVED,
    PREFIX_EVIDENCE,
    PREFIX_LEDGER,
    PREFIX_RECORD,
    SOURCE_REVIEW_REGISTER,
    RecordView,
    RuleOutcome,
)
from enterovirus_genbank_curated.registry.rules import rule_implementation

POLIOVIRUS = "poliovirus"
NON_POLIO_ENTEROVIRUS = "non_polio_enterovirus"

BASIS_CURATED_PARTITION = "curated_partition"
BASIS_ENTAILED_CLASSIFICATION = "entailed_by_classification_decision"
BASIS_ORGANISM_NAME = "organism_name"
BASIS_MEMBERSHIP_AA = "capsid_aa_membership_band"
BASIS_REVIEW_REGISTER = "review_register"
BASIS_UNREVIEWED_DEFAULT = "unreviewed_default"
UNRESOLVED_UNINFORMATIVE = "organism_name_does_not_determine_membership"
UNRESOLVED_FOLLOWS_PARTITION = "follows_unresolved_virus_group"

POLIO_NAME_FRAGMENTS = ("poliovirus", "polio virus")

# Organism names that cannot decide polio membership, with the reason each cannot. Found by looking
# at which names the release ever ships as poliovirus, but every entry stands on taxonomy rather
# than on that observation — which is the difference between using an oracle to form a hypothesis
# and using it as an input.
UNINFORMATIVE_ORGANISMS = {
    # The species that contains poliovirus, under both its old and current ICTV names. A record
    # labelled only at this level may be a poliovirus or a coxsackievirus A.
    "Enterovirus C": "the species containing poliovirus, at species level",
    "Enterovirus coxsackiepol": "the same species under its current ICTV name",
    # Genus level, and below it nothing is determined.
    "Enterovirus sp.": "genus level only",
    # `Human enterovirus C` was the pre-2016 ICTV name of the polio-containing species, so the
    # unqualified form sits above the type level exactly as the genus does. 95 records carry it, and
    # one of them ships as EV-C96 — inside that very species — which is why it cannot be read as
    # "some enterovirus that is not poliovirus".
    "Human enterovirus": "the pre-2016 species name, unqualified: above the type level",
    # A strain epithet is not a type: these four name an isolate, not a deciding taxon.
    "Human Enterovirus Mumbai4-03": "a strain name, not a type",
    "Human Enterovirus Pune6-03": "a strain name, not a type",
    "Human enterovirus Hangzhou13-02": "a strain name, not a type",
    "Human enterovirus Ningbo3-02": "a strain name, not a type",
    # Not a virus identification at all: the deposit names the host, a construct, or nothing.
    "unidentified": "no organism was identified",
    "synthetic construct": "names the construct, not the virus it encodes",
    "Homo sapiens": "names the host, not the virus",
}

LEDGER_MEMBERSHIP_FIELD = "is_poliovirus"
LEDGER_MEMBERSHIP_VALUES = frozenset({"TRUE", "FALSE"})

# Fields whose very presence entails poliovirus membership, because the column they project —
# `poliovirus_classification` — has a poliovirus-only vocabulary. See `_membership`.
LEDGER_CLASSIFICATION_FIELDS = ("verified_classification", "classification")


def _membership(view: RecordView) -> tuple[str, str, str, Mapping[str, str] | None]:
    """Return `(partition, source_kind, detail, membership_evidence)`.

    `source_kind` is one of `"ledger"`, `"classification"`, `"organism"`, `"evidence"`, or `""`.
    """
    asserted = view.decisions.get(LEDGER_MEMBERSHIP_FIELD)
    if asserted:
        if asserted not in LEDGER_MEMBERSHIP_VALUES:
            raise ValueError(
                f"{view.version}: {LEDGER_MEMBERSHIP_FIELD}={asserted!r} is not one of "
                f"{sorted(LEDGER_MEMBERSHIP_VALUES)}"
            )
        partition = POLIOVIRUS if asserted == "TRUE" else NON_POLIO_ENTEROVIRUS
        return partition, "ledger", asserted, None

    for cls_field in LEDGER_CLASSIFICATION_FIELDS:
        cls_value = view.decisions.get(cls_field)
        if cls_value:
            return POLIOVIRUS, "classification", cls_value, None

    organism = view.record.get("organism_name", "")
    if any(fragment in organism.lower() for fragment in POLIO_NAME_FRAGMENTS):
        return POLIOVIRUS, "organism", organism, None
    if organism in UNINFORMATIVE_ORGANISMS:
        band = view.membership_evidence.get(MEMBERSHIP_BAND_KEY, "")
        if band:
            return band, "evidence", "", view.membership_evidence
        return "", "", organism, None
    return NON_POLIO_ENTEROVIRUS, "organism", organism, None


def resolved_partition(view: RecordView) -> str:
    """The partition, or `""` when nothing determines it — for rules that are scoped by it."""
    partition, _, _, _ = _membership(view)
    return partition


@rule_implementation(
    "derive.partition.virus_group",
    parameters=("groups",),
    evidence_bases=(
        BASIS_CURATED_PARTITION,
        BASIS_ENTAILED_CLASSIFICATION,
        BASIS_ORGANISM_NAME,
        BASIS_MEMBERSHIP_AA,
    ),
)
def virus_group(parameters: Mapping[str, Any], view: RecordView) -> RuleOutcome:
    partition, source_kind, detail, membership_evidence = _membership(view)
    if not partition:
        return RuleOutcome(
            value="",
            evidence_basis=BASIS_UNRESOLVED,
            source_field=f"{PREFIX_RECORD}organism_name",
            source_value=detail,
            unresolved_reason=UNRESOLVED_UNINFORMATIVE,
        )
    declared = parameters["groups"]
    if partition not in declared:
        raise ValueError(f"{partition!r} is not one of the declared groups {declared}")
    if source_kind == "ledger":
        return RuleOutcome(
            value=partition,
            evidence_basis=BASIS_CURATED_PARTITION,
            source_field=f"{PREFIX_LEDGER}{LEDGER_MEMBERSHIP_FIELD}",
            source_value=detail,
            manual_override=True,
        )
    if source_kind == "classification":
        return RuleOutcome(
            value=partition,
            evidence_basis=BASIS_ENTAILED_CLASSIFICATION,
            source_field=f"{PREFIX_DERIVED}poliovirus_classification",
            source_value=detail,
        )
    if membership_evidence:
        distance = membership_evidence[MEMBERSHIP_BAND_DISTANCE_KEY]
        codons = membership_evidence[MEMBERSHIP_BAND_CODONS_KEY]
        serotype = membership_evidence[MEMBERSHIP_BAND_SEROTYPE_KEY]
        reference = membership_evidence[MEMBERSHIP_BAND_REFERENCE_KEY]
        return RuleOutcome(
            value=partition,
            evidence_basis=BASIS_MEMBERSHIP_AA,
            source_field=f"{PREFIX_EVIDENCE}{MEMBERSHIP_BAND_DISTANCE_KEY}",
            source_value=f"{distance}% over {codons} capsid codons vs {serotype} ({reference})",
        )
    return RuleOutcome(
        value=partition,
        evidence_basis=BASIS_ORGANISM_NAME,
        source_field=f"{PREFIX_RECORD}organism_name",
        source_value=detail,
    )


@rule_implementation(
    "derive.partition.curation_status",
    parameters=("statuses", "default_status"),
    evidence_bases=(BASIS_REVIEW_REGISTER, BASIS_UNREVIEWED_DEFAULT),
)
def curation_status(parameters: Mapping[str, Any], view: RecordView) -> RuleOutcome:
    """Curatorial review status backed by `registry/review_register.tsv.gz`."""
    declared = set(parameters["statuses"])
    default_status = parameters["default_status"]
    if default_status not in declared:
        raise ValueError(
            f"default_status {default_status!r} is not one of the declared statuses "
            f"{sorted(declared)}"
        )
    if view.review_status:
        if view.review_status not in declared:
            raise ValueError(
                f"{view.version}: review_status {view.review_status!r} is not one of "
                f"{sorted(declared)}"
            )
        return RuleOutcome(
            value=view.review_status,
            evidence_basis=BASIS_REVIEW_REGISTER,
            source_field=SOURCE_REVIEW_REGISTER,
            source_value=view.review_status,
        )
    return RuleOutcome(
        value=default_status,
        evidence_basis=BASIS_UNREVIEWED_DEFAULT,
        source_field=SOURCE_REVIEW_REGISTER,
        source_value="",
    )
