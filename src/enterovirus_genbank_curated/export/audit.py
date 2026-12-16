"""Write the `audit/` release views and reference region coordinates.

Publishes the rule catalog view (`audit/rules.tsv.gz`), field-level projection provenance
(`audit/projection_provenance.tsv.gz`), ledger decision applications
(`audit/decision_applications.tsv.gz`), membership rescue evidence (`audit/membership_rescue.tsv`),
record disposition (`audit/record_disposition.tsv.gz`), classification divergence
(`audit/classification_divergence.tsv.gz`), Sabin reference region coordinates
(`alignments/reference_region_coordinates.tsv`), and VDPV lineage audit tables
(`audit/vdpv_lineage_groups.tsv.gz`, `audit/vdpv_lineage_reconciliation.tsv.gz`).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

from enterovirus_genbank_curated.contracts import (
    LINEAGE_GROUPS_COLUMNS,
    LINEAGE_RECONCILIATION_COLUMNS,
    ContractError,
)
from enterovirus_genbank_curated.curate.apply import APPLICATION_COLUMNS, DecisionApplication
from enterovirus_genbank_curated.derive.evidence import (
    EVIDENCE_COLUMNS,
    MEMBERSHIP_COLUMNS,
    MembershipRescue,
)
from enterovirus_genbank_curated.derive.metadata import CURATION_STATUS_EXCLUDED
from enterovirus_genbank_curated.derive.regions import (
    SABIN_REFERENCES,
    derive_regions,
    render,
)
from enterovirus_genbank_curated.export.source import deterministic_text_writer, write_tsv
from enterovirus_genbank_curated.registry.rules import RuleSpec

RULES_VIEW_RELATIVE = "audit/rules.tsv.gz"
RULES_VIEW_COLUMNS = ("rule_id", "rule_version", "field_name", "description", "status")

PROVENANCE_RELATIVE = "audit/projection_provenance.tsv.gz"
PROVENANCE_COLUMNS = (
    "accession",
    "version",
    "canonical_field",
    "final_value",
    "source_field",
    "source_value",
    "winning_rule_id",
    "evidence_basis",
    "manual_override",
)

# The rewrite's own tenth column, alongside the nine the release ships. A rule that declines has to
# say so somewhere, and the alternative — inferring "declined" from a blank `final_value` — cannot
# distinguish it from a value the rule deliberately blanked, which `locality` does 23,251 times.
UNRESOLVED_REASON_COLUMN = "unresolved_reason"
PROVENANCE_OUTPUT_COLUMNS = (*PROVENANCE_COLUMNS, UNRESOLVED_REASON_COLUMN)


def write_rules_view(output_dir: Path, specs: Iterable[RuleSpec]) -> int:
    """Publish the rule catalog this build ran, in catalog order."""
    rows = [{column: getattr(spec, column) for column in RULES_VIEW_COLUMNS} for spec in specs]
    return write_tsv(output_dir / RULES_VIEW_RELATIVE, RULES_VIEW_COLUMNS, rows)


def write_projection_provenance(output_dir: Path, rows: list[dict[str, str]]) -> int:
    """Write the projection rows exactly as the rules produced them, in emission order."""
    return write_tsv(output_dir / PROVENANCE_RELATIVE, PROVENANCE_OUTPUT_COLUMNS, rows)


APPLICATIONS_RELATIVE = "audit/decision_applications.tsv.gz"


def write_decision_applications(output_dir: Path, applications: list[DecisionApplication]) -> int:
    """One row per decision per canonical field it can reach, in ledger order."""
    return write_tsv(
        output_dir / APPLICATIONS_RELATIVE,
        APPLICATION_COLUMNS,
        [application.as_row() for application in applications],
    )


MEMBERSHIP_RESCUE_RELATIVE = "audit/membership_rescue.tsv"


def write_membership_rescue(
    output_dir: Path,
    rescued: Mapping[str, MembershipRescue],
    records: Iterable[Mapping[str, str]],
) -> int:
    """One row per record admitted to the carve despite its GenBank lineage.

    Written uncompressed and small on purpose: this is the artifact a reviewer opens to ask "why is
    a `synthetic construct` record in a poliovirus table", and every row carries the distance and
    codon count, or the twin's version, that answers it.
    """
    organism = {record["version"]: record["organism_name"] for record in records}
    rows = [
        {
            "accession": rescue.version.rsplit(".", 1)[0],
            "version": rescue.version,
            "organism_name": organism.get(rescue.version, ""),
            "membership_basis": rescue.basis,
            "reference_serotype": rescue.reference_serotype,
            "reference_version": rescue.reference_version,
            "capsid_aa_distance_pct": rescue.distance_pct,
            "capsid_codons_compared": rescue.compared_codons,
            "byte_identical_twin": rescue.twin_version,
        }
        for rescue in sorted(rescued.values(), key=lambda rescue: rescue.version)
    ]
    return write_tsv(output_dir / MEMBERSHIP_RESCUE_RELATIVE, MEMBERSHIP_COLUMNS, rows)


REFERENCE_REGIONS_RELATIVE = "alignments/reference_region_coordinates.tsv"


def write_reference_regions(
    output_dir: Path,
    tables: Mapping[str, Sequence[Mapping[str, str]]],
    canonical: Sequence[Mapping[str, str]],
) -> int:
    """The Sabin reference region frame, from the tables this build already parsed.

    Carried from 2.4.1 until 2026-08-14, and the reason was circular: the derivation existed and was
    byte-reproducible, but it read `final/source/normalized_tsv/` — so a build could not call it,
    because a build may not read `final/`. Splitting the arithmetic out of `align/regions.py` into
    `derive/regions.py` is what let the producer move to the build side of that boundary.

    Written with `write_tsv` through `render`'s own text so the bytes stay identical to the shipped
    file: plain `.tsv`, so no gzip container, and row order and the `length` column come from the
    same code the alignment layer's wrapper uses.
    """
    lengths = {
        row["accession"]: int(row["sequence_length_nt"])
        for row in canonical
    }
    regions = derive_regions(
        tables["features"],
        tables["feature_location_parts"],
        tables["feature_qualifiers"],
        lengths,
        SABIN_REFERENCES,
    )
    path = output_dir / REFERENCE_REGIONS_RELATIVE
    path.parent.mkdir(parents=True, exist_ok=True)
    with deterministic_text_writer(path) as handle:
        handle.write(render(regions))
    return len(regions)


RECORD_DISPOSITION_RELATIVE = "audit/record_disposition.tsv.gz"
RECORD_DISPOSITION_COLUMNS = (
    "accession", "version", "candidate_query_member", "virus_group", "curation_status",
    "canonical_included", "exclusion_reason", "sequence_sha256",
)
# Every record in `raw/` was returned by the GenBank query that produced the archive, so this is
# `TRUE` on all 25,727 rows. Kept as a column rather than dropped because it is the denominator: the
# table's claim is "what became of every candidate", and a reader needs to see the candidate set
# stated rather than inferred from the row count.
CANDIDATE_QUERY_MEMBER = "TRUE"


def write_record_disposition(
    output_dir: Path,
    canonical: Sequence[Mapping[str, str]],
    excluded: Sequence[Mapping[str, str]],
    partitions: Mapping[str, str],
) -> int:
    """One row per candidate record, in corpus order, saying what became of it and why.

    Carried from 2.4.1 until 2026-08-14 because no build wrote it, and the carried copy left
    **1,253 of its 1,426 exclusions with a blank `exclusion_reason`** (backlog B34). A disposition
    table whose explaining column is empty on 88% of the rows it exists to explain cannot be acted
    on: a reader cannot tell a curator's deliberate carve-out from a record GenBank never called an
    enterovirus. Both reasons are recorded now, on every excluded row, because `transport_metadata`
    records them where the decision is made.

    `partitions` supplies `virus_group` for a curator-excluded record, whose exclusion says why it
    is out and nothing about what it is. A lineage-excluded record already carries `non_ev_other`,
    which the exclusion itself establishes.
    """
    rows = [
        {
            "accession": row["accession"],
            "version": row["version"],
            "candidate_query_member": CANDIDATE_QUERY_MEMBER,
            "virus_group": row["virus_group"],
            "curation_status": row["curation_status"],
            "canonical_included": "TRUE",
            "exclusion_reason": "",
            "sequence_sha256": row["sequence_sha256"],
        }
        for row in canonical
    ]
    rows += [
        {
            "accession": row["accession"],
            "version": row["version"],
            "candidate_query_member": CANDIDATE_QUERY_MEMBER,
            "virus_group": row["virus_group"] or partitions.get(row["version"], ""),
            "curation_status": CURATION_STATUS_EXCLUDED,
            "canonical_included": "FALSE",
            "exclusion_reason": row["exclusion_reason"],
            "sequence_sha256": row["sequence_sha256"],
        }
        for row in excluded
    ]
    missing = [row["version"] for row in rows if not row["virus_group"]]
    if missing:
        raise ContractError(
            f"{len(missing)} disposition rows have no virus_group ({missing[:5]}); every candidate "
            f"is an enterovirus by lineage, a curator exclusion whose organism name the partition "
            f"rule reads, or a carved record that already has one"
        )
    rows.sort(key=lambda row: row["version"])
    write_tsv(output_dir / RECORD_DISPOSITION_RELATIVE, RECORD_DISPOSITION_COLUMNS, rows)
    return len(rows)


CLASSIFICATION_DIVERGENCE_RELATIVE = "audit/classification_divergence.tsv.gz"


def write_classification_divergence(
    output_dir: Path, measured: Mapping[str, Mapping[str, str]]
) -> int:
    """The divergence measurement R-CLASS-2 decided from, in the carve's own row order.

    Written because the rule's *input* was being thrown away. `poliovirus_classification` is decided
    by comparing this divergence to the thresholds the catalog publishes, and the canonical table
    carries only the verdict — so a reader who wanted to check a `VDPV` call against the 1% boundary
    had the call and the threshold with no number in between. `unresolved_reason` already says when
    no measurement was possible; this says what it was when one was.

    Emission order rather than a re-sort: `measure_sequence_evidence` walks the carved rows, so the
    keys already arrive in the canonical table's own order, and sorting them again would only invent
    a second ordering to keep in step with the first.
    """
    rows = [
        {"accession": version.rsplit(".", 1)[0], "version": version, **fields}
        for version, fields in measured.items()
    ]
    return write_tsv(output_dir / CLASSIFICATION_DIVERGENCE_RELATIVE, EVIDENCE_COLUMNS, rows)


VDPV_LINEAGE_GROUPS_RELATIVE = "audit/vdpv_lineage_groups.tsv.gz"
VDPV_LINEAGE_GROUPS_AUDIT_COLUMNS = (
    *LINEAGE_GROUPS_COLUMNS,
    "carved_record_count",
    "classifications_observed",
    "countries_observed",
    "represented_first_year",
    "represented_last_year",
)
VDPV_LINEAGE_RECONCILIATION_RELATIVE = "audit/vdpv_lineage_reconciliation.tsv.gz"


def _member_year_bound(member: Mapping[str, str], bound_field: str) -> str:
    bound = member.get(bound_field, "")
    if len(bound) == 4 and bound.isdigit():
        return bound
    cdate = member.get("collection_date", "")
    if len(cdate) >= 4 and cdate[:4].isdigit():
        return cdate[:4]
    return ""


def write_vdpv_lineage_groups(
    output_dir: Path,
    catalog: Mapping[str, Mapping[str, str]],
    canonical: Sequence[Mapping[str, str]],
) -> int:
    """Export the VDPV lineage group catalog enriched with carved-release counts and date spans."""
    members_by_group: dict[str, list[Mapping[str, str]]] = {}
    for row in canonical:
        gid = row.get("vdpv_lineage_group", "")
        if gid:
            members_by_group.setdefault(gid, []).append(row)

    rows: list[dict[str, str]] = []
    for gid in sorted(catalog):
        entry = catalog[gid]
        members = members_by_group.get(gid, [])
        classes = sorted(
            {m["poliovirus_classification"] for m in members if m.get("poliovirus_classification")}
        )
        countries = sorted({m["country"] for m in members if m.get("country")})
        first_years = sorted(
            {
                yr
                for m in members
                if (yr := _member_year_bound(m, "collection_year_earliest"))
            }
        )
        last_years = sorted(
            {
                yr
                for m in members
                if (yr := _member_year_bound(m, "collection_year_latest"))
            }
        )
        rows.append(
            {
                **{col: entry[col] for col in LINEAGE_GROUPS_COLUMNS},
                "carved_record_count": str(len(members)),
                "classifications_observed": ";".join(classes),
                "countries_observed": ";".join(countries),
                "represented_first_year": first_years[0] if first_years else "",
                "represented_last_year": last_years[-1] if last_years else "",
            }
        )
    return write_tsv(
        output_dir / VDPV_LINEAGE_GROUPS_RELATIVE,
        VDPV_LINEAGE_GROUPS_AUDIT_COLUMNS,
        rows,
    )


def write_vdpv_lineage_reconciliation(
    output_dir: Path, reconciliation_rows: Sequence[Mapping[str, str]]
) -> int:
    """Export the per-accession VDPV lineage phylogenetic reconciliation table."""
    rows = [
        {col: row[col] for col in LINEAGE_RECONCILIATION_COLUMNS}
        for row in reconciliation_rows
    ]
    return write_tsv(
        output_dir / VDPV_LINEAGE_RECONCILIATION_RELATIVE,
        LINEAGE_RECONCILIATION_COLUMNS,
        rows,
    )
