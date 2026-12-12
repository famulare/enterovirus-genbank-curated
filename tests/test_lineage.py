"""VDPV lineage group catalog, reconciliation, projection post-pass, and release invariants."""

from __future__ import annotations

import csv
import gzip
from collections import Counter, defaultdict
from pathlib import Path

import pytest

from enterovirus_genbank_curated.contracts import (
    LINEAGE_GROUPS_COLUMNS,
    LINEAGE_GROUPS_PATH,
    LINEAGE_GROUPS_SCHEMA_PATH,
    LINEAGE_GROUPS_SCHEMA_TITLE,
    LINEAGE_RECONCILIATION_COLUMNS,
    LINEAGE_RECONCILIATION_PATH,
    LINEAGE_RECONCILIATION_SCHEMA_PATH,
    LINEAGE_RECONCILIATION_SCHEMA_TITLE,
    ContractError,
    load_table_contract,
    validate_lineage_groups,
    validate_lineage_reconciliation,
)
from enterovirus_genbank_curated.derive.lineage import (
    BASIS_CURATED_VDPV_LINEAGE,
    BASIS_ISOLATE_LINKED_VDPV_LINEAGE,
    BASIS_LINEAGE_CARDINALITY_PROJECTION,
    BASIS_NOT_IN_VDPV_SCOPE,
    BASIS_NOT_IN_VDPV_SCOPE_STATUS,
    BASIS_UNRESOLVED_VDPV_LINEAGE,
    LINEAGE_GROUP_FIELD,
    LINEAGE_RULE_ID,
    LINEAGE_STATUS_FIELD,
    LINEAGE_STATUS_RULE_ID,
    STATUS_GROUPED,
    STATUS_NOT_APPLICABLE,
    STATUS_SINGLETON,
    STATUS_UNRESOLVED,
    UNRESOLVED_LINEAGE_NOT_ATTRIBUTED,
    apply_vdpv_lineage_projection,
)
from enterovirus_genbank_curated.derive.outcome import RecordView
from enterovirus_genbank_curated.export.canonical import read_canonical_table
from enterovirus_genbank_curated.oracle.parity import EXPECTED_LINEAGE_STATUS_COUNTS
from enterovirus_genbank_curated.registry.rules import BoundRule, RuleSpec


def _bound_lineage_rules() -> dict[str, BoundRule]:
    return {
        LINEAGE_RULE_ID: BoundRule(
            spec=RuleSpec(
                rule_id=LINEAGE_RULE_ID,
                rule_version="1.0.0",
                field_name=LINEAGE_GROUP_FIELD,
                description="test",
                implementation="derive.lineage.vdpv_lineage_group",
                parameters={
                    "vdpv_classifications": ["cVDPV", "cVDPV-n", "iVDPV", "VDPV", "VDPV-n"],
                    "min_donor_vp1_nt": "250",
                },
                status="active",
            ),
            implementation=None,
            pending_reason="",
        ),
        LINEAGE_STATUS_RULE_ID: BoundRule(
            spec=RuleSpec(
                rule_id=LINEAGE_STATUS_RULE_ID,
                rule_version="1.0.0",
                field_name=LINEAGE_STATUS_FIELD,
                description="test",
                implementation="derive.lineage.vdpv_lineage_group_status",
                parameters={
                    "status_values": [
                        STATUS_GROUPED,
                        STATUS_SINGLETON,
                        STATUS_UNRESOLVED,
                        STATUS_NOT_APPLICABLE,
                    ]
                },
                status="active",
            ),
            implementation=None,
            pending_reason="",
        ),
    }


def _make_record(
    acc: str,
    *,
    virus_group: str = "poliovirus",
    virus_type: str = "PV2",
    engineered: str = "FALSE",
    cls: str = "cVDPV",
    date: str = "2020",
    country: str = "Nigeria",
    isolate: str = "",
    strain: str = "",
    lineage_decision: str = "",
    vp1_compared_nt: int | None = None,
) -> tuple[RecordView, list[dict[str, str]]]:
    version = f"{acc}.1"
    quals: dict[str, str] = {}
    if country:
        quals["geo_loc_name"] = country
    if isolate:
        quals["isolate"] = isolate
    if strain:
        quals["strain"] = strain
    evidence: dict[str, str] = {}
    if vp1_compared_nt is not None:
        evidence = {"basis": "VP1", "compared_nt": str(vp1_compared_nt)}
    decisions = {"vdpv_lineage_group": lineage_decision} if lineage_decision else {}
    view = RecordView(
        version=version,
        accession=acc,
        record={"version": version, "accession": acc},
        qualifiers=quals,
        decisions=decisions,
        evidence=evidence,
    )
    prov = [
        {"version": version, "accession": acc, "canonical_field": f, "final_value": v}
        for f, v in (
            ("virus_group", virus_group),
            ("virus_type", virus_type),
            ("engineered_or_construct", engineered),
            ("poliovirus_classification", cls),
            ("collection_date", date),
            (LINEAGE_GROUP_FIELD, ""),
            (LINEAGE_STATUS_FIELD, STATUS_NOT_APPLICABLE),
        )
    ]
    return view, prov


def _catalog_entry(gid: str, serotype: str, status: str = "active") -> dict[str, str]:
    return {
        "lineage_group_id": gid,
        "serotype": serotype,
        "status": status,
        "superseded_by": "",
        "event_type": "cVDPV_emergence",
        "gpln_emergence_group": "",
        "primary_country": "Nigeria",
        "countries_spanned": "Nigeria",
        "event_first_year": "2020",
        "event_last_year": "2020",
        "display_label": gid,
        "key_evidence_references": "PMID:12345678",
        "phylogenetic_basis": "phylo_and_literature",
        "notes": "",
    }


def _run(
    records: list[tuple[RecordView, list[dict[str, str]]]],
    catalog: dict[str, dict[str, str]],
    *,
    validate_catalog_usage: bool = True,
) -> dict[tuple[str, str], dict[str, str]]:
    views = [v for v, _ in records]
    prov = [row for _, rows in records for row in rows]
    out = apply_vdpv_lineage_projection(
        views,
        prov,
        catalog,
        _bound_lineage_rules(),
        validate_catalog_usage=validate_catalog_usage,
    )
    return {(r["version"], r["canonical_field"]): r for r in out}


def test_fail_closed_on_out_of_scope_active_lineage_decision() -> None:
    cat = {"PV2-NIE-ZAS-1": _catalog_entry("PV2-NIE-ZAS-1", "PV2")}
    rec = _make_record("AB000001", cls="Sabin-like", lineage_decision="PV2-NIE-ZAS-1")
    with pytest.raises(ContractError, match="out-of-scope"):
        _run([rec], cat)


def test_fail_closed_on_engineered_active_lineage_decision() -> None:
    cat = {"PV2-NIE-ZAS-1": _catalog_entry("PV2-NIE-ZAS-1", "PV2")}
    rec = _make_record("AB000001", engineered="TRUE", lineage_decision="PV2-NIE-ZAS-1")
    with pytest.raises(ContractError, match="out-of-scope"):
        _run([rec], cat)


def test_fail_closed_on_missing_or_retired_catalog_group() -> None:
    rec = _make_record("AB000001", lineage_decision="PV2-NIE-ZAS-1")
    with pytest.raises(ContractError, match="absent from"):
        _run([rec], {})
    retired_cat = {"PV2-NIE-ZAS-1": _catalog_entry("PV2-NIE-ZAS-1", "PV2", status="retired")}
    with pytest.raises(ContractError, match="non-active"):
        _run([rec], retired_cat)


def test_fail_closed_on_serotype_mismatch() -> None:
    cat = {"PV1-MAD-SUE-1": _catalog_entry("PV1-MAD-SUE-1", "PV1")}
    rec = _make_record("AB000001", virus_type="PV2", lineage_decision="PV1-MAD-SUE-1")
    with pytest.raises(ContractError, match="expects serotype 'PV1'"):
        _run([rec], cat)


def test_unused_active_catalog_group_fails_in_build_and_passes_on_counterfactual() -> None:
    cat = {
        "PV2-NIE-ZAS-1": _catalog_entry("PV2-NIE-ZAS-1", "PV2"),
        "PV2-NIE-UNUSED-1": _catalog_entry("PV2-NIE-UNUSED-1", "PV2"),
    }
    rec = _make_record("AB000001", lineage_decision="PV2-NIE-ZAS-1")
    with pytest.raises(ContractError, match="zero carved records"):
        _run([rec], cat, validate_catalog_usage=True)
    res = _run([rec], cat, validate_catalog_usage=False)
    assert res[("AB000001.1", LINEAGE_GROUP_FIELD)]["final_value"] == "PV2-NIE-ZAS-1"


def test_isolate_linked_propagation_requires_vp1_donor_unanimity_and_batch_guard() -> None:
    cat = {
        "PV2-NGA-2005-8": _catalog_entry("PV2-NGA-2005-8", "PV2"),
        "PV2-NGA-2006-BOS1": _catalog_entry("PV2-NGA-2006-BOS1", "PV2"),
    }
    records = [
        # Qualifying >=250 nt VP1 donor & exact same-isolate non-VP1 sibling
        _make_record(
            "MK000001",
            isolate="RDC-10-001",
            lineage_decision="PV2-NGA-2005-8",
            vp1_compared_nt=903,
        ),
        _make_record("MK000002", isolate="RDC-10-001", vp1_compared_nt=0),
        # Non-qualifying short (<250 nt) donor must NOT propagate
        _make_record(
            "MK000003",
            isolate="SHORT-ISO",
            lineage_decision="PV2-NGA-2006-BOS1",
            vp1_compared_nt=99,
        ),
        _make_record("MK000004", isolate="SHORT-ISO", vp1_compared_nt=0),
        # Short <=3 alnum key propagates only within 200 accessions, NOT across distant batches
        _make_record(
            "AJ783800",
            isolate="P20",
            lineage_decision="PV2-NGA-2005-8",
            vp1_compared_nt=350,
        ),
        _make_record("AJ783810", isolate="P20", vp1_compared_nt=0),
        _make_record("AJ699401", isolate="P20", vp1_compared_nt=0),
        # Generic tokens ("Sabin", "cVDPV", normalized "Individual 2_") must NEVER propagate
        _make_record(
            "AB000010", strain="Sabin", lineage_decision="PV2-NGA-2005-8", vp1_compared_nt=903
        ),
        _make_record("AB000011", strain="Sabin", vp1_compared_nt=0),
        _make_record(
            "AB000012", strain="cVDPV", lineage_decision="PV2-NGA-2005-8", vp1_compared_nt=903
        ),
        _make_record("AB000013", strain="cVDPV", vp1_compared_nt=0),
        _make_record(
            "AB000014",
            isolate="Individual 2_",
            lineage_decision="PV2-NGA-2005-8",
            vp1_compared_nt=903,
        ),
        _make_record("AB000015", isolate="Individual 2_", vp1_compared_nt=0),
        # Disagreement across donors declines
        _make_record(
            "CD000001",
            isolate="CONFLICT-ISO",
            lineage_decision="PV2-NGA-2005-8",
            vp1_compared_nt=903,
        ),
        _make_record(
            "CD000002",
            isolate="CONFLICT-ISO",
            lineage_decision="PV2-NGA-2006-BOS1",
            vp1_compared_nt=903,
        ),
        _make_record("CD000003", isolate="CONFLICT-ISO", vp1_compared_nt=0),
        # Out-of-scope record gets not_applicable
        _make_record("EF000001", cls="Sabin-like"),
    ]
    res = _run(records, cat)
    # Propagated cleanly
    assert res[("MK000002.1", LINEAGE_GROUP_FIELD)]["final_value"] == "PV2-NGA-2005-8"
    assert (
        res[("MK000002.1", LINEAGE_GROUP_FIELD)]["evidence_basis"]
        == BASIS_ISOLATE_LINKED_VDPV_LINEAGE
    )
    assert res[("MK000002.1", LINEAGE_GROUP_FIELD)]["manual_override"] == "FALSE"
    assert res[("MK000002.1", LINEAGE_STATUS_FIELD)]["final_value"] == STATUS_GROUPED
    assert (
        res[("MK000002.1", LINEAGE_STATUS_FIELD)]["evidence_basis"]
        == BASIS_LINEAGE_CARDINALITY_PROJECTION
    )
    # Short-donor sibling stays unresolved with actionable source_value
    assert res[("MK000004.1", LINEAGE_GROUP_FIELD)]["final_value"] == ""
    assert (
        res[("MK000004.1", LINEAGE_GROUP_FIELD)]["unresolved_reason"]
        == UNRESOLVED_LINEAGE_NOT_ATTRIBUTED
    )
    assert res[("MK000004.1", LINEAGE_GROUP_FIELD)]["source_value"] == "PV2|cVDPV|Nigeria|2020"
    assert res[("MK000004.1", LINEAGE_STATUS_FIELD)]["final_value"] == STATUS_UNRESOLVED
    assert (
        res[("MK000004.1", LINEAGE_STATUS_FIELD)]["evidence_basis"]
        == BASIS_UNRESOLVED_VDPV_LINEAGE
    )
    # Short key P20: same-batch AJ783810 propagates; distant AJ699401 declines
    assert res[("AJ783810.1", LINEAGE_GROUP_FIELD)]["final_value"] == "PV2-NGA-2005-8"
    assert res[("AJ699401.1", LINEAGE_GROUP_FIELD)]["final_value"] == ""
    # Generic tokens ("Sabin", "cVDPV", normalized "Individual 2_") never propagate
    assert res[("AB000011.1", LINEAGE_GROUP_FIELD)]["final_value"] == ""
    assert res[("AB000013.1", LINEAGE_GROUP_FIELD)]["final_value"] == ""
    assert res[("AB000015.1", LINEAGE_GROUP_FIELD)]["final_value"] == ""
    # Donor disagreement declines
    assert res[("CD000003.1", LINEAGE_GROUP_FIELD)]["final_value"] == ""
    # Out-of-scope
    assert res[("EF000001.1", LINEAGE_GROUP_FIELD)]["final_value"] == ""
    assert res[("EF000001.1", LINEAGE_GROUP_FIELD)]["evidence_basis"] == BASIS_NOT_IN_VDPV_SCOPE
    assert res[("EF000001.1", LINEAGE_STATUS_FIELD)]["final_value"] == STATUS_NOT_APPLICABLE
    assert (
        res[("EF000001.1", LINEAGE_STATUS_FIELD)]["evidence_basis"]
        == BASIS_NOT_IN_VDPV_SCOPE_STATUS
    )


def test_non_vp1_curated_sibling_vetoes_vp1_donor_propagation() -> None:
    """A dissenting curated assignment on a non-VP1 sibling vetoes propagation of a VP1 donor."""
    cat = {
        "PV2-NGA-2005-8": _catalog_entry("PV2-NGA-2005-8", "PV2"),
        "PV2-NGA-2006-BOS1": _catalog_entry("PV2-NGA-2006-BOS1", "PV2"),
    }
    records = [
        _make_record(
            "MK000001",
            isolate="MIXED-ISO",
            lineage_decision="PV2-NGA-2005-8",
            vp1_compared_nt=903,
        ),
        _make_record(
            "MK000002",
            isolate="MIXED-ISO",
            lineage_decision="PV2-NGA-2006-BOS1",
            vp1_compared_nt=0,
        ),
        _make_record("MK000003", isolate="MIXED-ISO", vp1_compared_nt=0),
    ]
    res = _run(records, cat)
    assert res[("MK000003.1", LINEAGE_GROUP_FIELD)]["final_value"] == ""
    assert (
        res[("MK000003.1", LINEAGE_GROUP_FIELD)]["unresolved_reason"]
        == UNRESOLVED_LINEAGE_NOT_ATTRIBUTED
    )


def test_undecided_engineered_flag_on_vdpv_fails_closed() -> None:
    """VDPV poliovirus with blank engineered_or_construct never falls into not_applicable."""
    cat = {"PV2-NIE-ZAS-1": _catalog_entry("PV2-NIE-ZAS-1", "PV2")}
    rec = _make_record("AB000001", engineered="", cls="cVDPV")
    with pytest.raises(ContractError, match="undecided engineered_or_construct"):
        _run([rec], cat, validate_catalog_usage=False)


def test_reconcile_script_enforces_exact_tree_tip_population(repository_root: Path) -> None:
    """Reconciliation verifier rejects missing eligible tips, missing outgroup, or extras."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "reconcile_vdpv_lineages", repository_root / "scripts/reconcile_vdpv_lineages.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    good = "(AY184220:0.01,(A1:0.01,A2:0.01)99/100:0.02);"
    _, leaf_map, leaf_list = mod.parse_newick(good)
    assert mod.validate_tree_population("PV2_vp1", leaf_list, {"A1", "A2"}, "AY184220") == []
    assert mod.tree_mrca_stats(leaf_map, "AY184220", {"A1", "A2"}) == (2, 0, "99/100")

    # Deleting an eligible tip fails both population validation and MRCA stats
    missing_tip = "(AY184220:0.01,A1:0.01);"
    _, m_map, m_list = mod.parse_newick(missing_tip)
    errs = mod.validate_tree_population("PV2_vp1", m_list, {"A1", "A2"}, "AY184220")
    assert any("missing 1 expected tip" in e for e in errs)
    with pytest.raises(ValueError, match="absent from tree"):
        mod.tree_mrca_stats(m_map, "AY184220", {"A1", "A2"})

    # Deleting the Sabin outgroup fails both checks
    no_outgroup = "(A1:0.01,A2:0.01)99/100:0.02;"
    _, o_map, o_list = mod.parse_newick(no_outgroup)
    o_errs = mod.validate_tree_population("PV2_vp1", o_list, {"A1", "A2"}, "AY184220")
    assert any("Sabin outgroup" in e for e in o_errs)
    with pytest.raises(ValueError, match="Sabin outgroup"):
        mod.tree_mrca_stats(o_map, "AY184220", {"A1", "A2"})

    # Duplicate tip and unexpected tip fail loudly
    dup_tree = "(AY184220:0.01,(A1:0.01,A1:0.01,A2:0.01,EXTRA:0.01)99:0.02);"
    _, _, d_list = mod.parse_newick(dup_tree)
    d_errs = mod.validate_tree_population("PV2_vp1", d_list, {"A1", "A2"}, "AY184220")
    assert any("duplicate leaf" in e for e in d_errs)
    assert any("unexpected extra" in e for e in d_errs)


def test_specimen_replicate_group_guards_prevent_false_merges(repository_root: Path) -> None:
    """ISO-* rejects generic tokens, conflicting isolate_name, and >2 nt VP1 divergence."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "reconcile_vdpv_lineages", repository_root / "scripts/reconcile_vdpv_lineages.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    seq_a = "A" * 100
    seq_1nt = "C" + "A" * 99
    seq_5nt = "CCCCC" + "A" * 95

    rec_rows = [
        # 1. Generic strain_name="cVDPV" collision (China MZ150564-66 regression)
        {"accession": "MZ150564", "vdpv_lineage_group": "PV2-CHN-2018-1"},
        {"accession": "MZ150565", "vdpv_lineage_group": "PV2-CHN-2018-1"},
        # 2. Angola AFP vs ENV conflicting isolate_name with shared stripped strain_name
        {"accession": "OK634090", "vdpv_lineage_group": "PV2-ANG-HUI-1"},
        {"accession": "OK634137", "vdpv_lineage_group": "PV2-ANG-HUI-1"},
        # 3. Divergent >2 nt VP1 pair sharing a non-generic strain_name (KX162706 regression)
        {"accession": "JX274998", "vdpv_lineage_group": "PV2-NGA-2005-8"},
        {"accession": "KX162706", "vdpv_lineage_group": "PV2-NGA-2005-8"},
        # 4. Legitimate Burns-vs-Montmayeur twin (blank isolate_name on one, <=2 nt VP1 diff)
        {"accession": "GU390705", "vdpv_lineage_group": "PV2-NGA-2005-8"},
        {"accession": "JX275133", "vdpv_lineage_group": "PV2-NGA-2005-8"},
        # 5. Explicit intrahost co-variants classified as CLONE-*, never ISO-*
        {"accession": "AF083931", "vdpv_lineage_group": "PV1-USA-1981-1"},
        {"accession": "AF083932", "vdpv_lineage_group": "PV1-USA-1981-1"},
    ]
    canon = {
        "MZ150564": {"isolate_name": "", "strain_name": "cVDPV"},
        "MZ150565": {"isolate_name": "", "strain_name": "cVDPV"},
        "OK634090": {"isolate_name": "ANG/HUI-1/BEN/19-2", "strain_name": "ANG/BEN/19-2"},
        "OK634137": {"isolate_name": "ANG/HUI-1/ENV/BEN/19-2", "strain_name": "ANG/BEN/19-2"},
        "JX274998": {"isolate_name": "KNS06-06", "strain_name": "NIE0611579"},
        "KX162706": {"isolate_name": "", "strain_name": "NIE0611579"},
        "GU390705": {"isolate_name": "", "strain_name": "NIE0811204"},
        "JX275133": {"isolate_name": "SOS08-07", "strain_name": "NIE0811204"},
        "AF083931": {"isolate_name": "day 11 isolate", "strain_name": ""},
        "AF083932": {"isolate_name": "day 11 isolate", "strain_name": ""},
    }
    vp1_seqs = {
        "MZ150564": seq_a,
        "MZ150565": seq_a,
        "OK634090": seq_a,
        "OK634137": seq_a,  # blocked by conflicting isolate_name even if VP1 were identical!
        "JX274998": seq_a,
        "KX162706": seq_5nt,  # blocked by >2 nt VP1 guard even without replicate_exclusions!
        "GU390705": seq_a,
        "JX275133": seq_1nt,  # allowed: non-conflicting isolate_name and 1 <= 2 nt diff
        "AF083931": seq_a,
        "AF083932": seq_5nt,
    }
    partitions = {
        "clone_groups": {"CLONE-PV1-USA-1981-1-Day11": ["AF083931", "AF083932"]},
    }
    reps = mod.compute_specimen_replicate_groups(rec_rows, canon, partitions, vp1_seqs=vp1_seqs)
    assert "MZ150564" not in reps and "MZ150565" not in reps
    assert "OK634090" not in reps and "OK634137" not in reps
    assert "JX274998" not in reps and "KX162706" not in reps
    assert reps["GU390705"] == reps["JX275133"]
    assert reps["GU390705"].startswith("ISO-PV2-NGA-2005-8-")
    assert reps["AF083931"] == "CLONE-PV1-USA-1981-1-Day11"
    assert reps["AF083932"] == "CLONE-PV1-USA-1981-1-Day11"

    # 6. Exact generic-token parity between derive/lineage.py and reconcile_vdpv_lineages.py
    from enterovirus_genbank_curated.derive.lineage import GENERIC_ISOLATE_TOKENS

    assert {tok.lower() for tok in mod.GENERIC_STRAINS} == GENERIC_ISOLATE_TOKENS

    # 7. Three-record complete-linkage chain: A-B (<=2 nt) and B-C (<=2 nt) compatible,
    #    but A-C (4 nt) incompatible -> A-B merge, C stays separate (never transitively bridged!).
    seq_b = "CC" + "A" * 98
    seq_c = "CCCC" + "A" * 96
    chain_rows = [
        {"accession": "AA000001", "vdpv_lineage_group": "PV2-TST-2020-1"},
        {"accession": "AA000002", "vdpv_lineage_group": "PV2-TST-2020-1"},
        {"accession": "AA000003", "vdpv_lineage_group": "PV2-TST-2020-1"},
    ]
    chain_canon = {
        "AA000001": {"isolate_name": "CHAIN-1", "strain_name": ""},
        "AA000002": {"isolate_name": "CHAIN-1", "strain_name": ""},
        "AA000003": {"isolate_name": "CHAIN-1", "strain_name": ""},
    }
    chain_vp1 = {"AA000001": seq_a, "AA000002": seq_b, "AA000003": seq_c}
    chain_reps = mod.compute_specimen_replicate_groups(
        chain_rows, chain_canon, {}, vp1_seqs=chain_vp1
    )
    assert chain_reps["AA000001"] == chain_reps["AA000002"]
    assert "AA000003" not in chain_reps

    # 8. clone_day_groups raises on collision with explicit clone_groups/technical_replicates
    #    and respects replicate_exclusions.
    cd_rows = [
        {"accession": "OQ466001", "vdpv_lineage_group": "PV3-CHN-2013-1"},
        {"accession": "OQ466002", "vdpv_lineage_group": "PV3-CHN-2013-1"},
    ]
    cd_canon = {
        "OQ466001": {"isolate_name": "Day1-c1", "strain_name": ""},
        "OQ466002": {"isolate_name": "Day1-c2", "strain_name": ""},
    }
    cd_parts_conflict = {
        "clone_groups": {"CLONE-EXPLICIT": ["OQ466001"]},
        "clone_day_groups": {
            "PV3-CHN-2013-1": {"accession_prefix": "OQ466", "day_regex": r"^(Day\d+)-"}
        },
    }
    with pytest.raises(ValueError, match="Duplicate clone_day_groups assignment"):
        mod.compute_specimen_replicate_groups(cd_rows, cd_canon, cd_parts_conflict, vp1_seqs={})

    cd_parts_excl = {
        "replicate_exclusions": ["OQ466002"],
        "clone_day_groups": {
            "PV3-CHN-2013-1": {"accession_prefix": "OQ466", "day_regex": r"^(Day\d+)-"}
        },
    }
    assert (
        mod.compute_specimen_replicate_groups(cd_rows, cd_canon, cd_parts_excl, vp1_seqs={}) == {}
    )

    # 9. Primer-end masking helper masks outer N unambiguous bases cleanly
    masked = mod.apply_primer_end_mask("--" + "A" * 10 + "--", 3)
    assert masked == "--NNNAAAANNN--"
    assert mod.count_unambiguous_nt(masked) == 4


def test_cardinality_counts_across_mixed_classifications_jointly() -> None:
    cat = {
        "PV1-USA-2005-1": _catalog_entry("PV1-USA-2005-1", "PV1"),
        "PV2-USA-2000-1": _catalog_entry("PV2-USA-2000-1", "PV2"),
    }
    records = [
        _make_record("EF682343", virus_type="PV1", cls="cVDPV", lineage_decision="PV1-USA-2005-1"),
        _make_record("EF682346", virus_type="PV1", cls="iVDPV", lineage_decision="PV1-USA-2005-1"),
        _make_record("AF261763", virus_type="PV2", cls="iVDPV", lineage_decision="PV2-USA-2000-1"),
    ]
    res = _run(records, cat)
    assert res[("EF682343.1", LINEAGE_STATUS_FIELD)]["final_value"] == STATUS_GROUPED
    assert res[("EF682346.1", LINEAGE_STATUS_FIELD)]["final_value"] == STATUS_GROUPED
    assert res[("AF261763.1", LINEAGE_STATUS_FIELD)]["final_value"] == STATUS_SINGLETON
    assert res[("AF261763.1", LINEAGE_GROUP_FIELD)]["evidence_basis"] == BASIS_CURATED_VDPV_LINEAGE


def test_lineage_catalog_and_reconciliation_fail_closed(
    repository_root: Path, tmp_path: Path
) -> None:
    g_contract = load_table_contract(
        repository_root / LINEAGE_GROUPS_SCHEMA_PATH,
        required_title=LINEAGE_GROUPS_SCHEMA_TITLE,
        expected_columns=LINEAGE_GROUPS_COLUMNS,
    )
    r_contract = load_table_contract(
        repository_root / LINEAGE_RECONCILIATION_SCHEMA_PATH,
        required_title=LINEAGE_RECONCILIATION_SCHEMA_TITLE,
        expected_columns=LINEAGE_RECONCILIATION_COLUMNS,
    )
    catalog = validate_lineage_groups(repository_root / LINEAGE_GROUPS_PATH, g_contract)
    validate_lineage_reconciliation(
        repository_root / LINEAGE_RECONCILIATION_PATH, r_contract, catalog
    )

    # ASCII double quote refused
    bad_q = tmp_path / "groups_quote.tsv"
    bad_q.write_text(
        (repository_root / LINEAGE_GROUPS_PATH).read_text(encoding="utf-8").replace(
            "Madagascar", '"Madagascar"', 1
        ),
        encoding="utf-8",
    )
    with pytest.raises(ContractError, match="double quote"):
        validate_lineage_groups(bad_q, g_contract)

    # Active group with superseded_by refused
    bad_sup = tmp_path / "groups_sup.tsv"
    lines = (repository_root / LINEAGE_GROUPS_PATH).read_text(encoding="utf-8").splitlines()
    cols = lines[1].split("\t")
    cols[3] = "PV2-NIE-ZAS-1"
    lines[1] = "\t".join(cols)
    bad_sup.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(ContractError, match="must not set superseded_by"):
        validate_lineage_groups(bad_sup, g_contract)

    # Undated group with BOTH event years blank is accepted; half-blank is refused
    both_blank = tmp_path / "groups_blank_years.tsv"
    blines = (repository_root / LINEAGE_GROUPS_PATH).read_text(encoding="utf-8").splitlines()
    bcols = blines[1].split("\t")
    bcols[8] = ""
    bcols[9] = ""
    blines[1] = "\t".join(bcols)
    both_blank.write_text("\n".join(blines) + "\n", encoding="utf-8")
    assert validate_lineage_groups(both_blank, g_contract)

    half_blank = tmp_path / "groups_half_blank_year.tsv"
    hlines = (repository_root / LINEAGE_GROUPS_PATH).read_text(encoding="utf-8").splitlines()
    hcols = hlines[1].split("\t")
    hcols[8] = "2005"
    hcols[9] = ""
    hlines[1] = "\t".join(hcols)
    half_blank.write_text("\n".join(hlines) + "\n", encoding="utf-8")
    with pytest.raises(ContractError, match="either both be populated or both be blank"):
        validate_lineage_groups(half_blank, g_contract)

    # Unresolved reconciliation row carrying a group refused
    bad_rec = tmp_path / "rec_unresolved.tsv"
    rec_text = (repository_root / LINEAGE_RECONCILIATION_PATH).read_text(encoding="utf-8")
    rlines = rec_text.splitlines()
    for idx, line in enumerate(rlines[1:], start=1):
        parts = line.split("\t")
        if parts[5] == "unresolved":
            parts[4] = "PV2-NGA-2005-8"
            rlines[idx] = "\t".join(parts)
            break
    bad_rec.write_text("\n".join(rlines) + "\n", encoding="utf-8")
    with pytest.raises(ContractError, match="must leave vdpv_lineage_group blank"):
        validate_lineage_reconciliation(bad_rec, r_contract, catalog)

    # Version inconsistent with accession refused during contract shape check
    bad_ver = tmp_path / "rec_bad_version.tsv"
    vlines = rec_text.splitlines()
    vparts = vlines[1].split("\t")
    vparts[1] = "ZZ999999.1"
    vlines[1] = "\t".join(vparts)
    bad_ver.write_text("\n".join(vlines) + "\n", encoding="utf-8")
    with pytest.raises(ContractError, match="inconsistent with accession"):
        validate_lineage_reconciliation(bad_ver, r_contract, catalog)


def test_shipped_release_vdpv_lineage_census_and_hygiene(repository_root: Path) -> None:
    """Verify shipped 5.5.0 lineage counts, audit views, Amish dates, and zero isolate conflicts."""
    canonical = read_canonical_table(repository_root / "final")
    status_counts = Counter(row[LINEAGE_STATUS_FIELD] for row in canonical)
    assert dict(status_counts) == EXPECTED_LINEAGE_STATUS_COUNTS

    # Amish PV1 dates: 4 community contacts curated to 2005, 13 SCID infant longitudinal blank/NA.
    by_acc = {row["accession"]: row for row in canonical}
    for acc in ("EF682343", "EF682344", "EF682345", "EF682355"):
        assert by_acc[acc]["collection_date"] == "2005"
        assert by_acc[acc]["collection_date_precision"] == "year"
        assert by_acc[acc][LINEAGE_GROUP_FIELD] == "PV1-USA-2005-1"
    for suffix in (46, 47, 48, 49, 50, 51, 52, 53, 54, 56, 57, 58, 59):
        acc = f"EF6823{suffix}"
        assert by_acc[acc]["collection_date"] == ""
        assert by_acc[acc]["collection_date_precision"] == "NA"
        assert by_acc[acc][LINEAGE_GROUP_FIELD] == "PV1-USA-2005-1"

    # Zero Stage 1 cross-field (isolate_name / strain_name) classification conflicts
    # across non-engineered poliovirus records, excluding generic tokens and the single
    # verified depositor-reused isolate string `a73VDPV2-15ntd` (Shabana 2024 PMC11348703
    # pasted the same label onto unrelated viruses OR260447 [YEM-TAI-1 cVDPV] and OR345203
    # [PV2-EGY-2021-3 aVDPV2], which differ by 19/891 nt in VP1).
    generic = {"sabin", "sabin 1", "sabin 2", "sabin 3", "sabin1", "sabin2", "sabin3"}
    known_depositor_label_collisions = {("PV2", "a73vdpv2-15ntd")}
    stage1_classes = {"cVDPV", "cVDPV-n", "iVDPV"}
    by_token: dict[tuple[str, str], set[str]] = defaultdict(set)
    for row in canonical:
        if row["virus_group"] != "poliovirus" or row["engineered_or_construct"] == "TRUE":
            continue
        cls = row["poliovirus_classification"]
        st = row["virus_type"]
        if not cls or not st:
            continue
        for field in ("isolate_name", "strain_name"):
            tok = row[field].strip()
            if tok and tok.lower() not in generic:
                by_token[(st, tok.lower())].add(cls)
    conflicts = {
        k: sorted(v)
        for k, v in by_token.items()
        if len(v) > 1 and (v & stage1_classes) and k not in known_depositor_label_collisions
    }
    assert not conflicts, f"Remaining Stage 1 cross-field classification conflicts: {conflicts}"

    # Verify shipped audit views match canonical counts
    with gzip.open(
        repository_root / "final/audit/vdpv_lineage_groups.tsv.gz", "rt", encoding="utf-8"
    ) as handle:
        audit_groups = list(csv.DictReader(handle, delimiter="\t"))
    assert len(audit_groups) == 357
    assert sum(int(r["carved_record_count"]) for r in audit_groups) == 2744
    gbr = next(r for r in audit_groups if r["lineage_group_id"] == "PV2-GBR-1995-1")
    assert (gbr["event_first_year"], gbr["event_last_year"]) == ("1995", "2015")
    assert (gbr["represented_first_year"], gbr["represented_last_year"]) == ("1995", "2013")

    # Verify shipped reconciliation notes have zero mid-word prefix truncations
    group_notes = {r["lineage_group_id"]: r["notes"].strip() for r in audit_groups}
    with gzip.open(
        repository_root / "final/audit/vdpv_lineage_reconciliation.tsv.gz", "rt", encoding="utf-8"
    ) as handle:
        audit_rec = list(csv.DictReader(handle, delimiter="\t"))
    assert len(audit_rec) == 2752
    for row in audit_rec:
        gid = row["vdpv_lineage_group"]
        note = row["notes"].strip()
        assert not (
            gid
            and len(note) in (99, 100, 140)
            and group_notes[gid].startswith(note)
            and len(note) < len(group_notes[gid])
        ), f"Truncated reconciliation note on {row['accession']}: {note!r}"
