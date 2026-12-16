"""VDPV emergence and longitudinal patient lineage group projection.

Two canonical columns, finalized together in one whole-corpus post-pass after
`apply_isolate_linked_inference`:

* `vdpv_lineage_group` (`R-LINEAGE-1`): immutable, classification-neutral emergence or longitudinal
  immunodeficient-patient lineage identifier from `registry/vdpv_lineage_groups.tsv`, blank when
  out of scope or not yet attributed.
* `vdpv_lineage_group_status` (`R-LINEAGE-STATUS-1`): controlled release-representation status
  (`grouped`, `singleton`, `unresolved`, `not_applicable`), counted jointly across all eligible
  classifications in the carved release.

Why a unified whole-corpus post-pass rather than independent per-record rules:
1. Lineage scope depends on *final* projected `virus_group`, `virus_type`,
   `engineered_or_construct`, and `poliovirus_classification` (including classifications resolved
   by `apply_isolate_linked_inference`).
2. Same-isolate non-VP1 sibling propagation needs to see which curated VP1 donors (`>= 250`
   compared VP1 nt) exist elsewhere in the corpus.
3. `vdpv_lineage_group_status` (`grouped` vs `singleton`) is a function of carved-corpus
   cardinality across the entire release.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

from enterovirus_genbank_curated.contracts import ACTIVE_STATUS, ContractError
from enterovirus_genbank_curated.derive.apply import NO_OVERRIDE, OVERRIDE
from enterovirus_genbank_curated.derive.evidence import (
    BASIS_VP1,
    BASIS_VP1_BY_MEMBERSHIP_BAND,
)
from enterovirus_genbank_curated.derive.geo import parse_geo_loc_name
from enterovirus_genbank_curated.derive.isolate_linkage import (
    SHORT_KEY_MAX_ALNUM,
    _same_batch,
)
from enterovirus_genbank_curated.derive.outcome import (
    BASIS_UNRESOLVED,
    PREFIX_DERIVED,
    PREFIX_LEDGER,
    PREFIX_QUALIFIER,
    RecordView,
    RuleOutcome,
)
from enterovirus_genbank_curated.derive.partition import POLIOVIRUS
from enterovirus_genbank_curated.registry.rules import BoundRule, rule_implementation

LINEAGE_GROUP_FIELD = "vdpv_lineage_group"
LINEAGE_STATUS_FIELD = "vdpv_lineage_group_status"
LINEAGE_RULE_ID = "R-LINEAGE-1"
LINEAGE_STATUS_RULE_ID = "R-LINEAGE-STATUS-1"
LEDGER_LINEAGE_FIELD = "vdpv_lineage_group"

STATUS_GROUPED = "grouped"
STATUS_SINGLETON = "singleton"
STATUS_UNRESOLVED = "unresolved"
STATUS_NOT_APPLICABLE = "not_applicable"

BASIS_CURATED_VDPV_LINEAGE = "curated_vdpv_lineage"
BASIS_ISOLATE_LINKED_VDPV_LINEAGE = "isolate_linked_vdpv_lineage"
BASIS_NOT_IN_VDPV_SCOPE = "not_in_vdpv_scope"

BASIS_LINEAGE_CARDINALITY_PROJECTION = "lineage_cardinality_projection"
BASIS_UNRESOLVED_VDPV_LINEAGE = "unresolved_vdpv_lineage"
BASIS_NOT_IN_VDPV_SCOPE_STATUS = "not_in_vdpv_scope_status"

UNRESOLVED_LINEAGE_NOT_ATTRIBUTED = "vdpv_lineage_not_attributed"

VP1_EVIDENCE_BASES = frozenset({BASIS_VP1, BASIS_VP1_BY_MEMBERSHIP_BAND})
GENERIC_ISOLATE_TOKENS = frozenset(
    {
        "sabin",
        "sabin 1",
        "sabin 2",
        "sabin 3",
        "sabin1",
        "sabin2",
        "sabin3",
        "cvdpv",
        "cvdpv1",
        "cvdpv2",
        "cvdpv3",
        "vdpv",
        "vdpv1",
        "vdpv2",
        "vdpv3",
        "ivdpv",
        "ivdpv1",
        "ivdpv2",
        "ivdpv3",
        "avdpv",
        "avdpv1",
        "avdpv2",
        "avdpv3",
        "vaccine",
        "environmental",
        "sewage",
        "stool",
        "poliovirus",
        "poliovirus 1",
        "poliovirus 2",
        "poliovirus 3",
        "pv1",
        "pv2",
        "pv3",
        "1",
        "2",
        "3",
        "unknown",
        "na",
        "n/a",
    }
)


def _is_generic_isolate_key(key: str) -> bool:
    norm = key.strip().rstrip("_").lower()
    if norm.startswith("individual "):
        norm = norm[len("individual ") :].strip()
    return (not norm) or (norm in GENERIC_ISOLATE_TOKENS)


def _isolate_key(view: RecordView) -> tuple[str, str]:
    isolate = view.qualifier("isolate").strip()
    if isolate:
        return isolate, "isolate"
    strain = view.qualifier("strain").strip()
    if strain:
        return strain, "strain"
    return "", ""


def _record_country(view: RecordView) -> str:
    geo = view.qualifier("geo_loc_name") or view.qualifier("country")
    return parse_geo_loc_name(geo).country if geo else ""


def _is_qualifying_vp1_donor(view: RecordView, min_donor_vp1_nt: int) -> bool:
    basis = view.evidence.get("basis", "")
    if basis not in VP1_EVIDENCE_BASES:
        return False
    compared = view.evidence.get("compared_nt", "")
    return compared.isdigit() and int(compared) >= min_donor_vp1_nt


@rule_implementation(
    "derive.lineage.vdpv_lineage_group",
    parameters=("vdpv_classifications", "min_donor_vp1_nt"),
    evidence_bases=(
        BASIS_CURATED_VDPV_LINEAGE,
        BASIS_ISOLATE_LINKED_VDPV_LINEAGE,
        BASIS_NOT_IN_VDPV_SCOPE,
    ),
)
def vdpv_lineage_group(parameters: Mapping[str, Any], view: RecordView) -> RuleOutcome:
    """Per-record initial projection; finalized across the whole corpus by
    `apply_vdpv_lineage_projection` once final classifications and isolate siblings exist.
    """
    _ = parameters["vdpv_classifications"]
    _ = int(parameters["min_donor_vp1_nt"])
    asserted = view.decisions.get(LEDGER_LINEAGE_FIELD, "")
    if asserted:
        return RuleOutcome(
            value=asserted,
            evidence_basis=BASIS_CURATED_VDPV_LINEAGE,
            source_field=f"{PREFIX_LEDGER}{LEDGER_LINEAGE_FIELD}",
            source_value=asserted,
            manual_override=True,
        )
    return RuleOutcome(
        value="",
        evidence_basis=BASIS_UNRESOLVED,
        source_field="",
        source_value="",
        unresolved_reason=UNRESOLVED_LINEAGE_NOT_ATTRIBUTED,
    )


@rule_implementation(
    "derive.lineage.vdpv_lineage_group_status",
    parameters=("status_values",),
    evidence_bases=(
        BASIS_LINEAGE_CARDINALITY_PROJECTION,
        BASIS_UNRESOLVED_VDPV_LINEAGE,
        BASIS_NOT_IN_VDPV_SCOPE_STATUS,
    ),
)
def vdpv_lineage_group_status(parameters: Mapping[str, Any], view: RecordView) -> RuleOutcome:
    """Per-record initial projection; finalized across the whole corpus by
    `apply_vdpv_lineage_projection` from carved-corpus group cardinality.
    """
    declared = set(parameters["status_values"])
    if STATUS_NOT_APPLICABLE not in declared:
        raise ValueError(f"status_values must declare {STATUS_NOT_APPLICABLE!r}")
    _ = view
    return RuleOutcome(
        value=STATUS_NOT_APPLICABLE,
        evidence_basis=BASIS_NOT_IN_VDPV_SCOPE_STATUS,
        source_field=f"{PREFIX_DERIVED}{LINEAGE_GROUP_FIELD}",
        source_value="",
    )


def apply_vdpv_lineage_projection(
    views: Sequence[RecordView],
    provenance: Sequence[Mapping[str, str]],
    catalog: Mapping[str, Mapping[str, str]],
    bound: Mapping[str, BoundRule],
    *,
    validate_catalog_usage: bool = True,
) -> list[dict[str, str]]:
    """Finalize `vdpv_lineage_group` and `vdpv_lineage_group_status` over the whole corpus.

    Runs immediately after `apply_isolate_linked_inference` in both the main build
    (`validate_catalog_usage=True`) and the no-decisions counterfactual
    (`validate_catalog_usage=False`). Preserves provenance length and emission order.
    """
    if LINEAGE_RULE_ID not in bound or LINEAGE_STATUS_RULE_ID not in bound:
        return [dict(row) for row in provenance]

    group_params = bound[LINEAGE_RULE_ID].spec.parameters
    status_params = bound[LINEAGE_STATUS_RULE_ID].spec.parameters
    vdpv_classes = frozenset(group_params["vdpv_classifications"])
    min_donor_vp1_nt = int(group_params["min_donor_vp1_nt"])
    status_values = frozenset(status_params["status_values"])

    final_fields: dict[str, dict[str, str]] = {}
    for row in provenance:
        field = row["canonical_field"]
        if field in {
            "virus_group",
            "virus_type",
            "engineered_or_construct",
            "poliovirus_classification",
            "collection_date",
        }:
            final_fields.setdefault(row["version"], {})[field] = row["final_value"]

    view_by_version = {view.version: view for view in views}
    in_scope: dict[str, bool] = {}
    for view in views:
        fields = final_fields.get(view.version, {})
        eng = fields.get("engineered_or_construct", "")
        if (
            fields.get("virus_group") == POLIOVIRUS
            and fields.get("poliovirus_classification", "") in vdpv_classes
            and eng not in {"TRUE", "FALSE"}
        ):
            raise ContractError(
                f"{view.version}: VDPV-classified poliovirus has undecided "
                f"engineered_or_construct={eng!r}; cannot assign VDPV lineage scope"
            )
        in_scope[view.version] = (
            fields.get("virus_group") == POLIOVIRUS
            and eng == "FALSE"
            and fields.get("poliovirus_classification", "") in vdpv_classes
        )

    # Step 1: Validate every active `vdpv_lineage_group` decision BEFORE any scope blanking.
    direct_assignments: dict[str, str] = {}
    all_curated_groups_by_key: dict[tuple[str, str], set[str]] = {}
    donors_by_key: dict[tuple[str, str], list[tuple[str, str]]] = {}
    for view in views:
        asserted = view.decisions.get(LEDGER_LINEAGE_FIELD, "")
        if not asserted:
            continue
        fields = final_fields.get(view.version, {})
        if not in_scope[view.version]:
            raise ContractError(
                f"{view.version}: active {LEDGER_LINEAGE_FIELD}={asserted!r} targets an "
                f"out-of-scope record (virus_group={fields.get('virus_group')!r}, "
                f"engineered_or_construct={fields.get('engineered_or_construct')!r}, "
                f"poliovirus_classification={fields.get('poliovirus_classification')!r})"
            )
        entry = catalog.get(asserted)
        if entry is None:
            raise ContractError(
                f"{view.version}: active {LEDGER_LINEAGE_FIELD}={asserted!r} is absent from "
                f"the VDPV lineage group catalog"
            )
        if entry.get("status") != ACTIVE_STATUS:
            raise ContractError(
                f"{view.version}: active {LEDGER_LINEAGE_FIELD}={asserted!r} references "
                f"non-active catalog group with status {entry.get('status')!r}"
            )
        serotype = fields.get("virus_type", "")
        if not serotype or serotype != entry["serotype"]:
            raise ContractError(
                f"{view.version}: active {LEDGER_LINEAGE_FIELD}={asserted!r} expects serotype "
                f"{entry['serotype']!r} but record has final virus_type {serotype!r}"
            )
        direct_assignments[view.version] = asserted
        key, _ = _isolate_key(view)
        if key and not _is_generic_isolate_key(key):
            # Track ALL curated groups on the key (even non-VP1 siblings) so any dissenting
            # curated assertion vetoes automatic propagation, while requiring >= 1 qualifying
            # VP1 donor (`>= min_donor_vp1_nt`) to permit propagation at all.
            all_curated_groups_by_key.setdefault((key, serotype), set()).add(asserted)
            if _is_qualifying_vp1_donor(view, min_donor_vp1_nt):
                donors_by_key.setdefault((key, serotype), []).append((view.version, asserted))

    # Step 2: Finalize `vdpv_lineage_group` per view (direct -> unanimous VP1 sibling -> decline).
    group_rows: dict[str, dict[str, str]] = {}
    cardinality: Counter[str] = Counter()
    for view in views:
        version = view.version
        fields = final_fields.get(version, {})
        if not in_scope[version]:
            has_cls = bool(fields.get("poliovirus_classification"))
            group_rows[version] = {
                "accession": view.accession,
                "version": version,
                "canonical_field": LINEAGE_GROUP_FIELD,
                "final_value": "",
                "source_field": (
                    f"{PREFIX_DERIVED}poliovirus_classification"
                    if has_cls
                    else f"{PREFIX_DERIVED}virus_group"
                ),
                "source_value": fields.get("poliovirus_classification")
                or fields.get("virus_group", ""),
                "winning_rule_id": LINEAGE_RULE_ID,
                "evidence_basis": BASIS_NOT_IN_VDPV_SCOPE,
                "manual_override": NO_OVERRIDE,
                "unresolved_reason": "",
            }
            continue

        direct = direct_assignments.get(version)
        if direct is not None:
            cardinality[direct] += 1
            group_rows[version] = {
                "accession": view.accession,
                "version": version,
                "canonical_field": LINEAGE_GROUP_FIELD,
                "final_value": direct,
                "source_field": f"{PREFIX_LEDGER}{LEDGER_LINEAGE_FIELD}",
                "source_value": direct,
                "winning_rule_id": LINEAGE_RULE_ID,
                "evidence_basis": BASIS_CURATED_VDPV_LINEAGE,
                "manual_override": OVERRIDE,
                "unresolved_reason": "",
            }
            continue

        serotype = fields.get("virus_type", "")
        key, source_field = _isolate_key(view)
        propagated_group = ""
        donor_versions: list[str] = []
        if key and not _is_generic_isolate_key(key) and serotype:
            candidates = donors_by_key.get((key, serotype), ())
            all_curated_groups = all_curated_groups_by_key.get((key, serotype), set())
            if candidates and len(all_curated_groups) == 1:
                alnum_key = re.sub(r"[^A-Za-z0-9]", "", key)
                donor_accs = [view_by_version[v].accession for v, _ in candidates]
                if len(alnum_key) > SHORT_KEY_MAX_ALNUM or _same_batch(view.accession, donor_accs):
                    propagated_group = next(iter(all_curated_groups))
                    donor_versions = sorted(v for v, _ in candidates)

        if propagated_group:
            cardinality[propagated_group] += 1
            group_rows[version] = {
                "accession": view.accession,
                "version": version,
                "canonical_field": LINEAGE_GROUP_FIELD,
                "final_value": propagated_group,
                "source_field": f"{PREFIX_QUALIFIER}{source_field}",
                "source_value": ";".join(donor_versions),
                "winning_rule_id": LINEAGE_RULE_ID,
                "evidence_basis": BASIS_ISOLATE_LINKED_VDPV_LINEAGE,
                "manual_override": NO_OVERRIDE,
                "unresolved_reason": "",
            }
            continue

        country = _record_country(view) or "unknown"
        date_val = fields.get("collection_date", "")
        year = date_val[:4] if len(date_val) >= 4 and date_val[:4].isdigit() else "unknown"
        cls = fields.get("poliovirus_classification") or "unknown"
        group_rows[version] = {
            "accession": view.accession,
            "version": version,
            "canonical_field": LINEAGE_GROUP_FIELD,
            "final_value": "",
            "source_field": "",
            "source_value": f"{serotype or 'unknown'}|{cls}|{country}|{year}",
            "winning_rule_id": LINEAGE_RULE_ID,
            "evidence_basis": BASIS_UNRESOLVED,
            "manual_override": NO_OVERRIDE,
            "unresolved_reason": UNRESOLVED_LINEAGE_NOT_ATTRIBUTED,
        }

    # Step 3: Validate active catalog usage when building the release (skipped on counterfactual).
    if validate_catalog_usage:
        unused = sorted(
            gid
            for gid, entry in catalog.items()
            if entry.get("status") == ACTIVE_STATUS and cardinality[gid] == 0
        )
        if unused:
            raise ContractError(
                f"{len(unused)} active VDPV lineage catalog groups have zero carved records: "
                f"{unused[:10]}"
            )

    # Step 4: Finalize `vdpv_lineage_group_status` from carved-corpus cardinality.
    status_rows: dict[str, dict[str, str]] = {}
    for view in views:
        version = view.version
        grow = group_rows[version]
        if not in_scope[version]:
            status = STATUS_NOT_APPLICABLE
            basis = BASIS_NOT_IN_VDPV_SCOPE_STATUS
            source_value = ""
            override = NO_OVERRIDE
        elif not grow["final_value"]:
            status = STATUS_UNRESOLVED
            basis = BASIS_UNRESOLVED_VDPV_LINEAGE
            source_value = ""
            override = NO_OVERRIDE
        else:
            gid = grow["final_value"]
            count = cardinality[gid]
            status = STATUS_GROUPED if count >= 2 else STATUS_SINGLETON
            basis = BASIS_LINEAGE_CARDINALITY_PROJECTION
            source_value = f"{gid}:{count}"
            override = NO_OVERRIDE
        if status not in status_values:
            raise ContractError(
                f"{LINEAGE_STATUS_RULE_ID}: status {status!r} not in declared "
                f"{sorted(status_values)}"
            )
        status_rows[version] = {
            "accession": view.accession,
            "version": version,
            "canonical_field": LINEAGE_STATUS_FIELD,
            "final_value": status,
            "source_field": f"{PREFIX_DERIVED}{LINEAGE_GROUP_FIELD}",
            "source_value": source_value,
            "winning_rule_id": LINEAGE_STATUS_RULE_ID,
            "evidence_basis": basis,
            "manual_override": override,
            "unresolved_reason": "",
        }

    out: list[dict[str, str]] = []
    for row in provenance:
        field = row["canonical_field"]
        version = row["version"]
        if field == LINEAGE_GROUP_FIELD:
            out.append(group_rows[version])
        elif field == LINEAGE_STATUS_FIELD:
            out.append(status_rows[version])
        else:
            out.append(dict(row))
    return out
