"""Cross-column invariants, checked against the build's own output before it is written.

These are the guarantees the release makes about *relationships between* canonical columns, which no
single rule can enforce because each rule sees one field. A rule can be individually correct and the
table still incoherent.

Every invariant here is checked against the build, not against the release — so it holds for a fresh
clone with no `final/` present, and so it cannot be satisfied by copying.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence

from enterovirus_genbank_curated.contracts import ACTIVE_STATUS, ContractError
from enterovirus_genbank_curated.derive.dates import PRECISION_NOT_APPLICABLE
from enterovirus_genbank_curated.derive.geo import (
    BASIS_NO_ADMIN1,
    BASIS_NO_GEOGRAPHY,
    BASIS_SUPPRESSED,
)
from enterovirus_genbank_curated.derive.lineage import (
    LINEAGE_GROUP_FIELD,
    LINEAGE_STATUS_FIELD,
    STATUS_GROUPED,
    STATUS_NOT_APPLICABLE,
    STATUS_SINGLETON,
    STATUS_UNRESOLVED,
)
from enterovirus_genbank_curated.derive.outcome import (
    ALLOWED_SOURCE_PREFIXES,
    BASIS_UNRESOLVED,
    PREFIX_LEDGER,
    SOURCE_REVIEW_REGISTER,
)
from enterovirus_genbank_curated.derive.partition import POLIOVIRUS
from enterovirus_genbank_curated.registry.rules import BoundRule

DATE_FIELD = "collection_date"
PRECISION_FIELD = "collection_date_precision"
LOCALITY_FIELD = "locality"
CLASSIFICATION_FIELD = "poliovirus_classification"
WILD = "wild"
VDPV_LINEAGE_CLASSES = frozenset({"cVDPV", "cVDPV-n", "iVDPV", "VDPV", "VDPV-n"})
# Every tier that asserts descent from an OPV strain. `Sabin` and the `nOPV` pair are here for the
# same reason `Sabin-like` is: all of them say the material came from a vaccine lineage.
SABIN_DERIVED_TIERS = frozenset(
    {"Sabin-like", "Sabin", "nOPV", "nOPV-L", "VDPV", "cVDPV", "iVDPV", "VDPV-n", "cVDPV-n"}
)


def assert_locality_basis_invariant(
    rows: Iterable[dict[str, str]], transport: Iterable[dict[str, str]]
) -> dict[str, int]:
    """Each blank-`locality` basis must be true of the record's own geography.

    2.4.1 labelled every blank `locality` `duplicate_of_admin1_suppressed`, and only 4,233 of
    23,268 were suppressions — nothing constrained the label, so it drifted into meaning "blank".
    These four checks are what make the basis column load-bearing rather than decorative:

    * blank `locality` iff the basis is one of the three blank reasons;
    * `duplicate_of_admin1_suppressed` requires a non-blank `admin1` for the locality to have
      repeated;
    * `no_admin1_deposited` requires a non-blank `country` and a blank `admin1`;
    * `no_geography_deposited` requires both blank.

    `country` and `admin1` are transport columns rather than projections, so they arrive
    separately — which is why this cannot live inside the rule: no rule sees two columns at once.
    """
    geography = {row["version"]: row for row in transport}
    blank_bases = {BASIS_SUPPRESSED, BASIS_NO_ADMIN1, BASIS_NO_GEOGRAPHY}
    breaches: list[str] = []
    counts: dict[str, int] = {}
    for row in rows:
        if row["canonical_field"] != LOCALITY_FIELD:
            continue
        basis, value = row["evidence_basis"], row["final_value"]
        counts[basis] = counts.get(basis, 0) + 1
        # Property 1 needs no geography at all, so it is checked before the transport lookup. The
        # earlier `continue` here skipped all four checks when a transport row was missing, which
        # meant a blank locality carrying `geo_parse` passed silently.
        if bool(value) == (basis in blank_bases):
            breaches.append(f"{row['version']}: value {value!r} with basis {basis}")
            continue
        record = geography.get(row["version"])
        if record is None:
            raise ContractError(
                f"{row['version']}: a projected locality row has no transport row, so the "
                f"geography its basis claims cannot be checked at all"
            )
        country, admin1 = record["country"], record["admin1"]
        if basis == BASIS_SUPPRESSED and not admin1:
            breaches.append(f"{row['version']}: {basis} but admin1 is blank")
        elif (basis == BASIS_NO_ADMIN1 and (admin1 or not country)) or (
            basis == BASIS_NO_GEOGRAPHY and (country or admin1)
        ):
            breaches.append(f"{row['version']}: {basis} with country={country!r} admin1={admin1!r}")
    if breaches:
        shown = "; ".join(breaches[:10])
        raise ContractError(
            f"{len(breaches)} records break the locality basis invariant — {shown}"
        )
    if not counts:
        raise ContractError(
            "the locality basis invariant examined no rows; an invariant that passes vacuously is "
            "indistinguishable from one that is not running"
        )
    return counts


def assert_byte_identical_classification_coherence(
    rows: Iterable[dict[str, str]], transport: Iterable[dict[str, str]]
) -> int:
    """Records with the same `sequence_sha256` must not split across the `wild` boundary.

    Ancestry is a property of the sequence, so one genotype cannot be both a wild poliovirus and a
    descendant of an OPV strain. Two deposits of the same bytes may legitimately disagree about
    *which* Sabin-derived tier they are — `cVDPV` says the isolate was linked to a transmission
    chain and `iVDPV` that its host was immunodeficient, neither of which the sequence knows, and
    `R-CLASS-2` deliberately lets such an attestation outrank a `Sabin-like` measurement. Three
    byte-identical groups exercise exactly that today and are not breaches. `wild` is the one
    boundary no attestation crosses, because crossing it would mean the same molecule both is and
    is not descended from a vaccine strain.

    A blank is not a claim, so it is compatible with anything and is skipped rather than counted as
    a disagreement. That is deliberate and it costs coverage: `JC013131` shipped blank beside a
    byte-identical twin shipping `wild`, which this check would not have caught. What it does catch
    is the case that had no curator behind it at all — `HC025129`, the tenth deposit of the Mahoney
    genome, where nine twins carried an active `wild` decision and the divergence band called the
    tenth `Sabin-like` at 0.993% because `R-CLASS-2`'s named-wild-reference guard reads `/strain`
    and `/isolate` and that deposit carries neither.

    Measured before it was written, over 7,888 byte-identical groups in the poliovirus carve: 338
    groups contain a `wild` record, they span 41 nt to 7,502 nt, and exactly one breached. There is
    therefore **no length floor here**, because none was needed to make it pass — an unmeasured
    constant that happens to be satisfied is worse than no constant. A future short conserved
    fragment shared between a wild and a vaccine-derived deposit would fail this and should be
    read as a real question about that fragment rather than as a reason to invent a floor.

    Returns the number of multi-record groups actually examined, so a vacuous pass is visible.
    """
    digests = {row["version"]: row["sequence_sha256"] for row in transport}
    by_digest: dict[str, dict[str, str]] = {}
    for row in rows:
        if row["canonical_field"] != CLASSIFICATION_FIELD or not row["final_value"]:
            continue
        digest = digests.get(row["version"])
        if digest is None:
            raise ContractError(
                f"{row['version']}: a projected {CLASSIFICATION_FIELD} row has no transport row, "
                f"so the sequence its coherence would be checked against cannot be found"
            )
        by_digest.setdefault(digest, {})[row["version"]] = row["final_value"]

    breaches: list[str] = []
    examined = 0
    for digest, assigned in sorted(by_digest.items()):
        if len(assigned) < 2:
            continue
        examined += 1
        values = set(assigned.values())
        if WILD in values and values & SABIN_DERIVED_TIERS:
            members = ", ".join(f"{version}={value}" for version, value in sorted(assigned.items()))
            breaches.append(f"{digest[:12]}: {members}")
    if breaches:
        shown = "; ".join(breaches[:5])
        raise ContractError(
            f"{len(breaches)} byte-identical sequence groups are classified both {WILD} and "
            f"vaccine-derived, which asserts two ancestries for one genotype — {shown}"
        )
    if not examined:
        raise ContractError(
            "the byte-identical classification invariant examined no groups; an invariant that "
            "passes vacuously is indistinguishable from one that is not running"
        )
    return examined


def assert_date_precision_invariant(rows: Iterable[dict[str, str]]) -> int:
    """`collection_date` is blank if and only if `collection_date_precision` is `NA`.

    This replaces a weaker release guarantee. 2.4.1 promised only that the precision came from a
    five-value vocabulary including `unknown`, and said nothing relating the two columns — which is
    how 1,764 records ended up with precision `year` and a date, alongside 2,805 with precision
    `unknown` and no date, with nothing recording which was which. (1,761 of those years turned out
    to be readable from a surveillance identifier after all, and R-DATE-2 now reads them; that
    changed which rows are `NA` and not this invariant, which held before and after.)

    The replacement is checkable in both directions, and both directions matter. A blank date with a
    real precision claims a determination about a date that is not there; a populated date with `NA`
    claims no determination about a date that is. Returns the number of `NA` rows so a caller can
    report the population rather than only the pass.
    """
    by_record: dict[str, dict[str, str]] = {}
    for row in rows:
        field = row["canonical_field"]
        if field in (DATE_FIELD, PRECISION_FIELD):
            by_record.setdefault(row["version"], {})[field] = row["final_value"]

    breaches: list[str] = []
    not_applicable = 0
    examined = 0
    for version, values in sorted(by_record.items()):
        if DATE_FIELD not in values or PRECISION_FIELD not in values:
            continue
        examined += 1
        date, precision = values[DATE_FIELD], values[PRECISION_FIELD]
        if precision == PRECISION_NOT_APPLICABLE:
            not_applicable += 1
            if date:
                breaches.append(f"{version}: precision {precision} with date {date!r}")
        elif not date:
            breaches.append(f"{version}: blank date with precision {precision!r}")
    if breaches:
        shown = "; ".join(breaches[:10])
        raise ContractError(
            f"{len(breaches)} records break the date/precision invariant "
            f"(blank date iff precision {PRECISION_NOT_APPLICABLE}) — {shown}"
        )
    if not examined:
        raise ContractError(
            "the date/precision invariant examined no rows; it needs both columns present, and one "
            "that passes vacuously is indistinguishable from one that is not running"
        )
    return not_applicable


def assert_every_basis_is_declared(
    rows: list[dict[str, str]], bound: Mapping[str, BoundRule]
) -> int:
    """Every non-unresolved `evidence_basis` in assembled provenance is declared by its rule."""
    declared: dict[str, frozenset[str]] = {
        rule_id: rule.implementation.declared_bases
        for rule_id, rule in bound.items()
        if rule.implementation is not None
    }
    offenders: dict[tuple[str, str], int] = {}
    examined = 0
    for row in rows:
        basis = row.get("evidence_basis", "")
        if row.get("unresolved_reason") and basis == BASIS_UNRESOLVED:
            continue
        examined += 1
        rule_id = row.get("winning_rule_id", "")
        if basis not in declared.get(rule_id, frozenset()):
            key = (rule_id, basis)
            offenders[key] = offenders.get(key, 0) + 1
    if offenders:
        shown = "; ".join(
            f"{rule_id} emits {basis!r} on {count} rows without declaring it"
            for (rule_id, basis), count in sorted(offenders.items(), key=lambda kv: -kv[1])[:10]
        )
        raise ContractError(
            f"{sum(offenders.values())} provenance rows carry an evidence_basis their rule does "
            f"not declare — {shown}"
        )
    if not examined:
        raise ContractError(
            "the evidence-basis invariant examined no rows; one that passes vacuously is "
            "indistinguishable from one that is not running"
        )
    return examined


def assert_provenance_contract_invariants(
    rows: Sequence[Mapping[str, str]], bound: Mapping[str, BoundRule]
) -> int:
    """Enforce all five mechanical provenance contract invariants across every row.

    1. `evidence_basis` is non-blank on 100% of rows.
    2. `(unresolved_reason != "") == (evidence_basis == "unresolved")`, and unresolved rows carry
       `final_value == ""`.
    3. `(manual_override == "TRUE") == source_field.startswith("ledger:")`.
    4. Every non-blank `source_field` equals `"review_register"` or starts with an allowed typed
       prefix (`qualifier:`, `record:`, `ledger:`, `evidence:`, `derived:`, `identifier:`), and
       never equals `canonical_field`.
    5. Every non-unresolved `evidence_basis` is declared by its winning rule.
    """
    if not rows:
        raise ContractError("the provenance contract invariant examined no rows")
    declared: dict[str, frozenset[str]] = {
        rule_id: rule.implementation.declared_bases
        for rule_id, rule in bound.items()
        if rule.implementation is not None
    }
    breaches: list[str] = []
    for row in rows:
        version = row.get("version", "")
        field = row.get("canonical_field", "")
        basis = row.get("evidence_basis", "")
        source_field = row.get("source_field", "")
        final_value = row.get("final_value", "")
        override = row.get("manual_override", "")
        unresolved = row.get("unresolved_reason", "")
        rule_id = row.get("winning_rule_id", "")

        if not basis:
            breaches.append(f"{version}/{field}: blank evidence_basis")
            continue
        is_unresolved = bool(unresolved)
        if is_unresolved != (basis == BASIS_UNRESOLVED):
            breaches.append(
                f"{version}/{field}: unresolved_reason={unresolved!r} disagrees with "
                f"evidence_basis={basis!r}"
            )
        if is_unresolved and final_value:
            breaches.append(
                f"{version}/{field}: unresolved row carries non-blank final_value={final_value!r}"
            )
        is_override = override == "TRUE"
        from_ledger = source_field.startswith(PREFIX_LEDGER)
        if is_override != from_ledger:
            breaches.append(
                f"{version}/{field}: manual_override={override!r} disagrees with "
                f"source_field={source_field!r}"
            )
        if source_field:
            if source_field == field:
                breaches.append(
                    f"{version}/{field}: self-referential source_field={source_field!r}"
                )
            elif source_field != SOURCE_REVIEW_REGISTER and not source_field.startswith(
                ALLOWED_SOURCE_PREFIXES
            ):
                breaches.append(
                    f"{version}/{field}: untyped source_field={source_field!r}"
                )
        if not is_unresolved and basis not in declared.get(rule_id, frozenset()):
            breaches.append(
                f"{version}/{field}: {rule_id} emits undeclared evidence_basis={basis!r}"
            )
    if breaches:
        shown = "; ".join(breaches[:10])
        raise ContractError(
            f"{len(breaches)} provenance contract breach(es) — {shown}"
        )
    return len(rows)


def assert_vdpv_lineage_invariant(
    canonical: Sequence[Mapping[str, str]],
    catalog: Mapping[str, Mapping[str, str]],
    reconciliation_rows: Sequence[Mapping[str, str]],
) -> dict[str, int]:
    """Enforce cross-column VDPV lineage coherence and reconciliation-table closure.

    Checks both:
    1. Across every carved canonical row:
       - Out-of-scope records carry blank `vdpv_lineage_group` and `not_applicable` status.
       - In-scope records (`virus_group == poliovirus`, `engineered_or_construct == FALSE`,
         `poliovirus_classification in VDPV_LINEAGE_CLASSES`) carry `unresolved` iff blank, or
         an active cataloged group matching `virus_type` with status matching carved cardinality
         (`grouped` for >= 2, `singleton` for == 1).
       - Every active catalog group is referenced by >= 1 carved record.
    2. Reconciliation closure (`design_spec_v2.md` §3.3):
       - Every row in `registry/vdpv_lineage_reconciliation.tsv` matches an in-scope carved
         record's exact `(accession, version, virus_type, poliovirus_classification,
         vdpv_lineage_group, vdpv_lineage_group_status)`.
       - Complete VDPV closure: every carved non-engineered poliovirus record with
         `poliovirus_classification in VDPV_LINEAGE_CLASSES` (`cVDPV`, `cVDPV-n`, `iVDPV`,
         `VDPV`, `VDPV-n`) appears in reconciliation.
    """
    if not canonical:
        raise ContractError("the VDPV lineage invariant examined no canonical rows")

    group_counts: Counter[str] = Counter(
        row[LINEAGE_GROUP_FIELD] for row in canonical if row.get(LINEAGE_GROUP_FIELD)
    )
    status_counts: Counter[str] = Counter()
    breaches: list[str] = []
    by_accession: dict[str, Mapping[str, str]] = {}
    in_scope_accessions: set[str] = set()

    for row in canonical:
        acc = row["accession"]
        by_accession[acc] = row
        eng = row["engineered_or_construct"]
        if (
            row["virus_group"] == POLIOVIRUS
            and row[CLASSIFICATION_FIELD] in VDPV_LINEAGE_CLASSES
            and eng not in {"TRUE", "FALSE"}
        ):
            breaches.append(
                f"{row['version']}: VDPV-classified poliovirus carries undecided "
                f"engineered_or_construct={eng!r}"
            )
            continue
        in_scope = (
            row["virus_group"] == POLIOVIRUS
            and eng == "FALSE"
            and row[CLASSIFICATION_FIELD] in VDPV_LINEAGE_CLASSES
        )
        gid = row[LINEAGE_GROUP_FIELD]
        status = row[LINEAGE_STATUS_FIELD]
        status_counts[status] += 1

        if not in_scope:
            if gid or status != STATUS_NOT_APPLICABLE:
                breaches.append(
                    f"{row['version']}: out-of-scope record carries "
                    f"group={gid!r}, status={status!r}"
                )
            continue

        in_scope_accessions.add(acc)

        if not gid:
            if status != STATUS_UNRESOLVED:
                breaches.append(
                    f"{row['version']}: blank group on in-scope VDPV carries status={status!r}"
                )
            continue

        entry = catalog.get(gid)
        if entry is None or entry.get("status") != ACTIVE_STATUS:
            breaches.append(
                f"{row['version']}: assigned {gid!r} is missing or non-active in catalog"
            )
            continue
        if entry["serotype"] != row["virus_type"]:
            breaches.append(
                f"{row['version']}: serotype {row['virus_type']!r} disagrees with {gid!r} "
                f"({entry['serotype']!r})"
            )
        expected_status = STATUS_GROUPED if group_counts[gid] >= 2 else STATUS_SINGLETON
        if status != expected_status:
            breaches.append(
                f"{row['version']}: {gid} has carved count {group_counts[gid]} "
                f"(expected {expected_status!r}, got {status!r})"
            )

    unused_active = sorted(
        gid
        for gid, entry in catalog.items()
        if entry.get("status") == ACTIVE_STATUS and group_counts[gid] == 0
    )
    if unused_active:
        breaches.append(f"unused active catalog groups: {unused_active[:5]}")

    rec_accessions: set[str] = set()
    for rec_row in reconciliation_rows:
        acc = rec_row["accession"]
        rec_accessions.add(acc)
        canon = by_accession.get(acc)
        if canon is None:
            breaches.append(f"reconciliation row {acc!r} is absent from carved canonical table")
            continue
        expected_tuple = (
            canon["version"],
            canon["virus_type"],
            canon[CLASSIFICATION_FIELD],
            canon[LINEAGE_GROUP_FIELD],
            canon[LINEAGE_STATUS_FIELD],
        )
        observed_tuple = (
            rec_row["version"],
            rec_row["serotype"],
            rec_row["poliovirus_classification"],
            rec_row["vdpv_lineage_group"],
            rec_row["vdpv_lineage_group_status"],
        )
        if observed_tuple != expected_tuple:
            breaches.append(
                f"reconciliation mismatch on {acc}: registry={observed_tuple} != "
                f"canonical={expected_tuple}"
            )

    missing_in_scope = sorted(in_scope_accessions - rec_accessions)
    if missing_in_scope:
        breaches.append(
            f"{len(missing_in_scope)} in-scope VDPV records absent from reconciliation "
            f"({missing_in_scope[:5]})"
        )

    if breaches:
        shown = "; ".join(breaches[:10])
        raise ContractError(
            f"{len(breaches)} VDPV lineage invariant/closure breach(es) — {shown}"
        )
    return dict(sorted(status_counts.items()))
