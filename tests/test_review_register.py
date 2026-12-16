"""Tests for the version-agnostic review register, live decision indexes, and input_dependencies."""

from __future__ import annotations

import csv
import gzip
from pathlib import Path

import pytest

from enterovirus_genbank_curated.contracts import (
    CANONICAL_COLUMNS,
    DECISION_COLUMNS,
    ContractError,
)
from enterovirus_genbank_curated.derive.geo import parse_geo_loc_name
from enterovirus_genbank_curated.export.dictionaries import (
    CANONICAL_FIELDS_PATH,
    CANONICAL_PROSE_COLUMNS,
    canonical_dictionary_rows,
    measure_input_dependencies,
    read_declared,
)
from enterovirus_genbank_curated.export.review import (
    DECISION_INDEX_PATH,
    DECISION_SOURCES_PATH,
    REVIEW_OUTCOMES_COLUMNS,
    REVIEW_OUTCOMES_PATH,
    REVIEW_REGISTER_COLUMNS,
    REVIEW_REGISTER_PATH,
    Review,
    apply_reviews,
    assess,
    digest,
    index_decisions,
    load_review_register,
    publish_reviews,
    record_review_inputs,
    refresh_review_register,
)
from enterovirus_genbank_curated.export.source import write_tsv
from enterovirus_genbank_curated.oracle import parity
from enterovirus_genbank_curated.registry.decisions import load_excluded_accessions


def _sample_record() -> tuple[dict[str, str], dict[str, str], list[dict[str, str]]]:
    transport = {
        "accession": "AB000001",
        "version": "AB000001.1",
        "sequence_sha256": "a" * 64,
        "sequence_length_nt": "7440",
        "ncbi_taxid": "12081",
        "organism_name": "Poliovirus 1",
        "isolate_name": "",
        "strain_name": "Sabin 1",
        "host_name": "Homo sapiens",
        "country": "USA",
        "admin1": "",
        "biosample_accession": "",
    }
    canonical = dict.fromkeys(CANONICAL_COLUMNS, "")
    canonical.update(transport)
    canonical["virus_group"] = "poliovirus"
    canonical["curation_status"] = "vouched"
    provenance = [
        {
            "accession": "AB000001",
            "version": "AB000001.1",
            "canonical_field": "virus_group",
            "final_value": "poliovirus",
            "source_field": "record:organism_name",
            "source_value": "Poliovirus 1",
            "winning_rule_id": "R-PARTITION-1",
            "evidence_basis": "organism_name",
            "manual_override": "FALSE",
            "unresolved_reason": "",
        },
        {
            "accession": "AB000001",
            "version": "AB000001.1",
            "canonical_field": "curation_status",
            "final_value": "vouched",
            "source_field": "review_register",
            "source_value": "vouched",
            "winning_rule_id": "R-REVIEW-1",
            "evidence_basis": "review_register",
            "manual_override": "FALSE",
            "unresolved_reason": "",
        },
    ]
    return transport, canonical, provenance


def test_load_review_register_fails_closed_when_missing(tmp_path: Path) -> None:
    with pytest.raises(ContractError, match="missing required review register"):
        load_review_register(tmp_path)


def test_committed_review_register_loads_all_24305_records(repository_root: Path) -> None:
    register = load_review_register(repository_root)
    assert len(register) == 24305
    vouched = sum(1 for r in register.values() if r.status == "vouched")
    provisional = sum(1 for r in register.values() if r.status == "provisional")
    assert vouched == 10089
    assert provisional == 14216


def test_assess_carries_forward_only_on_exact_version_and_inputs_match() -> None:
    inputs = {"values": {"virus_group": "poliovirus"}}
    entry = Review(version="AB000001.1", inputs_sha256=digest(inputs), status="vouched")
    assert assess(entry, "AB000001.1", inputs) == ("vouched", "unchanged")
    assert assess(None, "AB000001.1", inputs) == ("provisional", "new")
    assert assess(entry, "AB000001.2", inputs) == ("provisional", "version_changed")
    assert assess(entry, "AB000001.1", {"values": {"virus_group": "non_polio_enterovirus"}}) == (
        "provisional",
        "inputs_changed",
    )


def test_publish_reviews_fails_closed_on_vouched_downgrade_unless_allowed(tmp_path: Path) -> None:
    transport, canonical, provenance = _sample_record()
    stale_prior = {
        "AB000001": Review(version="AB000001.1", inputs_sha256="0" * 64, status="vouched")
    }
    with pytest.raises(ContractError, match="would downgrade to provisional"):
        publish_reviews(
            tmp_path,
            tmp_path / "out1",
            [dict(canonical)],
            [transport],
            [dict(row) for row in provenance],
            [],
            [],
            prior=stale_prior,
        )

    # With allow_downgrade=True it downgrades cleanly and updates provenance
    canon_copy = [dict(canonical)]
    prov_copy = [dict(row) for row in provenance]
    totals = publish_reviews(
        tmp_path,
        tmp_path / "out2",
        canon_copy,
        [transport],
        prov_copy,
        [],
        [],
        prior=stale_prior,
        allow_downgrade=True,
    )
    assert totals["review_outcomes"] == 1
    assert canon_copy[0]["curation_status"] == "provisional"
    status_row = next(r for r in prov_copy if r["canonical_field"] == "curation_status")
    assert status_row["final_value"] == "provisional"
    assert status_row["evidence_basis"] == "unreviewed_default"

    # Matching prior preserves vouched with unchanged basis
    inputs = record_review_inputs(
        canonical, transport, [("virus_group", "record:organism_name", "Poliovirus 1")], []
    )
    exact_prior = {
        "AB000001": Review(version="AB000001.1", inputs_sha256=digest(inputs), status="vouched")
    }
    out3 = tmp_path / "out3"
    publish_reviews(
        tmp_path,
        out3,
        [dict(canonical)],
        [transport],
        [dict(row) for row in provenance],
        [],
        [],
        prior=exact_prior,
    )
    assert (out3 / DECISION_INDEX_PATH).is_file()
    assert (out3 / DECISION_SOURCES_PATH).is_file()
    with gzip.open(out3 / REVIEW_OUTCOMES_PATH, "rt", encoding="utf-8", newline="") as handle:
        outcomes = list(csv.DictReader(handle, delimiter="\t"))
    assert outcomes[0]["review_basis"] == "unchanged"
    assert outcomes[0]["curation_status"] == "vouched"


def test_publish_reviews_tracks_linked_decision_evidence_mutations(tmp_path: Path) -> None:
    """`publish_reviews` must fold linked ledger decisions into the review fingerprint."""
    transport, canonical, provenance = _sample_record()
    decision = {
        "decision_id": "D-000000000001",
        "status": "active",
        "confirmed_by": "curator",
        "reason": "test",
        "evidence_reference": "PMID:12345678",
        "notes": "",
        "source_artifact": "manual.tsv",
    }
    applications = [{"accession": "AB000001", "decision_id": "D-000000000001"}]
    inputs = record_review_inputs(
        canonical,
        transport,
        [("virus_group", "record:organism_name", "Poliovirus 1")],
        [decision],
    )
    prior = {
        "AB000001": Review(version="AB000001.1", inputs_sha256=digest(inputs), status="vouched")
    }

    # Matching linked decision preserves vouched
    publish_reviews(
        tmp_path,
        tmp_path / "ok",
        [dict(canonical)],
        [transport],
        [dict(row) for row in provenance],
        [decision],
        applications,
        prior=prior,
    )

    # Mutating the linked decision's evidence_reference triggers the downgrade guard
    mutated = {**decision, "evidence_reference": "PMID:99999999"}
    with pytest.raises(ContractError, match="would downgrade to provisional"):
        publish_reviews(
            tmp_path,
            tmp_path / "changed",
            [dict(canonical)],
            [transport],
            [dict(row) for row in provenance],
            [mutated],
            applications,
            prior=prior,
        )


def test_index_decisions_extracts_citations_and_gaps() -> None:
    decisions = {
        "D-000000000001": {
            "decision_id": "D-000000000001",
            "status": "active",
            "confirmed_by": "Mike Famulare",
            "reason": "Confirmed in PMID: 12345678",
            "evidence_reference": "10.1000/xyz123",
            "notes": "",
            "source_artifact": "manual.tsv",
        },
        "D-000000000002": {
            "decision_id": "D-000000000002",
            "status": "retired",
            "confirmed_by": "",
            "reason": "",
            "evidence_reference": "",
            "notes": "",
            "source_artifact": "manual.tsv",
        },
    }
    sources, index, total_citations = index_decisions(decisions)
    assert len(index) == 2
    assert total_citations == 2
    by_id = {row["decision_id"]: row for row in index}
    assert by_id["D-000000000001"]["attribution"] == "recorded"
    assert by_id["D-000000000001"]["citation_count"] == "2"
    assert by_id["D-000000000002"]["attribution"] == "missing"
    assert any(s["kind"] == "missing_reference" for s in sources)


def test_canonical_dictionary_replaces_ml_columns_with_input_dependencies(
    repository_root: Path,
) -> None:
    declared = read_declared(repository_root / CANONICAL_FIELDS_PATH, CANONICAL_PROSE_COLUMNS)
    _, canonical, provenance = _sample_record()
    rows = canonical_dictionary_rows(declared, [canonical], provenance)
    assert len(rows) == len(CANONICAL_COLUMNS)
    assert "input_dependencies" in rows[0]
    assert "ml_utility" not in rows[0]
    assert "ml_leakage_risk" not in rows[0]

    deps = measure_input_dependencies(provenance)
    assert deps["accession"] == "record"
    assert deps["sequence_sha256"] == "sequence"
    assert deps["virus_group"] == "record"
    assert deps["curation_status"] == "review_register"


def test_apply_reviews_downgrades_on_each_input_mutation() -> None:
    """Changing version, transported metadata, canonical values, or linked decisions downgrades."""

    def evaluate(
        prior: dict[str, Review],
        *,
        version: str = "AB000001.1",
        country: str = "USA",
        value: str = "poliovirus",
        evidence: str = "PMID:12345678",
    ) -> dict[str, str]:
        transport, canonical, provenance = _sample_record()
        transport["version"] = version
        transport["country"] = country
        canonical["version"] = version
        canonical["country"] = country
        canonical["virus_group"] = value
        for row in provenance:
            row["version"] = version
            if row["canonical_field"] == "virus_group":
                row["final_value"] = value
        ledger = {
            "D-000000000001": {
                "decision_id": "D-000000000001",
                "status": "active",
                "evidence_reference": evidence,
            }
        }
        applications = [{"accession": "AB000001", "decision_id": "D-000000000001"}]
        (outcome,) = apply_reviews(
            prior,
            [canonical],
            [transport],
            provenance,
            ledger,
            applications,
        )
        status_cell = next(r for r in provenance if r["canonical_field"] == "curation_status")
        assert status_cell["final_value"] == canonical["curation_status"]
        assert outcome["curation_status"] == canonical["curation_status"]
        return outcome

    first = evaluate({})
    assert (first["curation_status"], first["review_basis"]) == ("provisional", "new")
    prior = {"AB000001": Review("AB000001.1", first["inputs_sha256"], "vouched")}
    assert evaluate(prior)["curation_status"] == "vouched"

    for changes in (
        {"version": "AB000001.2"},
        {"country": "Canada"},
        {"value": "non_polio_enterovirus"},
        {"evidence": "PMID:99999999"},
    ):
        result = evaluate(prior, **changes)
        assert result["curation_status"] == "provisional"
        assert result["prior_version"] == "AB000001.1"
        assert result["review_basis"] == (
            "version_changed" if "version" in changes else "inputs_changed"
        )
    assert evaluate(prior)["curation_status"] == "vouched"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("", ("", "", "")),
        ("Pakistan", ("Pakistan", "", "")),
        ("Pakistan:", ("Pakistan", "", "")),
        ("Pakistan: Sindh", ("Pakistan", "Sindh", "")),
        ("Pakistan: Sindh, Karachi", ("Pakistan", "Sindh", "Sindh, Karachi")),
        ("Pakistan: Sindh, Karachi, UC-4", ("Pakistan", "Sindh", "Sindh, Karachi, UC-4")),
        ("Congo: Kinshasa: Limete", ("Congo", "Kinshasa: Limete", "")),
    ],
)
def test_geo_loc_name_splits_into_country_admin1_and_sub_admin1_detail(
    value: str, expected: tuple[str, str, str]
) -> None:
    parsed = parse_geo_loc_name(value)
    assert (parsed.country, parsed.admin1, parsed.locality) == expected


def test_only_active_ledger_rows_exclude_a_record(tmp_path: Path) -> None:
    """Retired and superseded exclusion rows must not remove records from the carve."""
    rows = [
        ("D-000000000001", "membership_exclusion", "active"),
        ("D-000000000002", "membership_exclusion", "retired"),
        ("D-000000000003", "carve_exclusion", "superseded"),
        ("D-000000000004", "carve_exclusion", "active"),
        ("D-000000000005", "manual_override", "active"),
    ]
    path = tmp_path / "decisions.tsv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(DECISION_COLUMNS), delimiter="\t")
        writer.writeheader()
        for decision_id, decision_type, status in rows:
            accession = f"AF{decision_id[-6:]}"
            writer.writerow(
                {
                    "decision_id": decision_id,
                    "decision_type": decision_type,
                    "subject_key": accession,
                    "accession": accession,
                    "field_name": "membership_excluded",
                    "new_value": "TRUE",
                    "reason": "test",
                    "evidence_reference": "",
                    "confirmed_by": "curator",
                    "source_artifact": "test",
                    "status": status,
                    "effective_from": "",
                    "effective_through": "",
                    "notes": "",
                }
            )
    assert load_excluded_accessions(path) == {"AF000001", "AF000004"}


def test_verify_metadata_declines_counts_and_rejects_mismatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`verify_metadata_declines` passes on exact declared counts and fails on drift/undeclared."""
    fake_rows = [
        {"canonical_field": field, "unresolved_reason": "declined"}
        for field, count in parity.DECLARED_DECLINES.items()
        for _ in range(count)
    ]

    class _FakeResult:
        def __init__(self, rows: list[dict[str, str]]) -> None:
            self.provenance = rows

    monkeypatch.setattr(parity, "build_metadata_layer", lambda _r, _o: _FakeResult(fake_rows))
    assert parity.verify_metadata_declines(tmp_path) == parity.DECLARED_DECLINES

    # Drift in a declared field fails
    drifted = fake_rows[:-1]
    monkeypatch.setattr(parity, "build_metadata_layer", lambda _r, _o: _FakeResult(drifted))
    with pytest.raises(ContractError, match="declined-cell counts moved"):
        parity.verify_metadata_declines(tmp_path)

    # An undeclared field declining fails
    extra = [*fake_rows, {"canonical_field": "locality", "unresolved_reason": "unexpected"}]
    monkeypatch.setattr(parity, "build_metadata_layer", lambda _r, _o: _FakeResult(extra))
    with pytest.raises(ContractError, match="no count is declared"):
        parity.verify_metadata_declines(tmp_path)


def test_cli_build_metadata_passes_allow_review_downgrade_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`evgc build-metadata --allow-review-downgrade` forwards the flag to the build."""
    from enterovirus_genbank_curated import cli

    observed: list[bool] = []

    class _FakeMeta:
        row_counts: dict[str, int] = {}
        application_tally: dict[str, int] = {}

    def fake_build(_root: Path, _out: Path, *, allow_review_downgrade: bool = False) -> _FakeMeta:
        observed.append(allow_review_downgrade)
        return _FakeMeta()

    monkeypatch.setattr(cli, "build_metadata_layer", fake_build)
    assert cli.main(["build-metadata", "--output", str(tmp_path / "a")]) == 0
    assert (
        cli.main(["build-metadata", "--output", str(tmp_path / "b"), "--allow-review-downgrade"])
        == 0
    )
    assert observed == [False, True]


def test_refresh_review_register_preserves_unchanged_and_respects_vouch_controls(
    tmp_path: Path,
) -> None:
    """`refresh_review_register` keeps untouched rows, guards promotions, and fails closed."""
    from enterovirus_genbank_curated import cli

    reg_path = tmp_path / REVIEW_REGISTER_PATH
    write_tsv(
        reg_path,
        REVIEW_REGISTER_COLUMNS,
        [
            {
                "version": "AB000001.1",
                "curation_status": "vouched",
                "inputs_sha256": "1" * 64,
                "reviewed_release": "5.5.0",
            },
            {
                "version": "AB000002.1",
                "curation_status": "vouched",
                "inputs_sha256": "2" * 64,
                "reviewed_release": "5.5.0",
            },
            {
                "version": "AB000003.1",
                "curation_status": "provisional",
                "inputs_sha256": "3" * 64,
                "reviewed_release": "5.5.0",
            },
        ],
    )
    outcomes = tmp_path / "outcomes.tsv.gz"
    write_tsv(
        outcomes,
        REVIEW_OUTCOMES_COLUMNS,
        [
            {
                "version": "AB000001.1",
                "prior_version": "AB000001.1",
                "inputs_sha256": "1" * 64,
                "curation_status": "vouched",
                "review_basis": "unchanged",
            },
            {
                "version": "AB000002.2",
                "prior_version": "AB000002.1",
                "inputs_sha256": "b" * 64,
                "curation_status": "provisional",
                "review_basis": "version_changed",
            },
            {
                "version": "AB000003.1",
                "prior_version": "AB000003.1",
                "inputs_sha256": "c" * 64,
                "curation_status": "provisional",
                "review_basis": "inputs_changed",
            },
            {
                "version": "AB000004.1",
                "prior_version": "",
                "inputs_sha256": "d" * 64,
                "curation_status": "provisional",
                "review_basis": "new",
            },
        ],
    )

    # Dry-run reports counts without touching disk
    before_bytes = reg_path.read_bytes()
    dry = refresh_review_register(
        tmp_path, outcomes, release="6.1.0", vouch_changed=True, dry_run=True
    )
    assert reg_path.read_bytes() == before_bytes
    assert dry == {
        "total": 4,
        "unchanged": 1,
        "refreshed_vouched": 1,
        "refreshed_provisional": 1,
        "new_provisional": 1,
        "removed": 0,
    }

    # Unknown --vouch accession fails closed
    with pytest.raises(ContractError, match="not present"):
        refresh_review_register(tmp_path, outcomes, release="6.1.0", vouch=["ZZ999999"])

    # Versioned --vouch with wrong version fails closed (AB000004.999 != AB000004.1)
    with pytest.raises(ContractError, match="requested 'AB000004.999'"):
        refresh_review_register(tmp_path, outcomes, release="6.1.0", vouch=["AB000004.999"])

    # Dropping register records without --allow-removals fails closed
    partial = tmp_path / "partial.tsv.gz"
    write_tsv(
        partial,
        REVIEW_OUTCOMES_COLUMNS,
        [
            {
                "version": "AB000001.1",
                "prior_version": "AB000001.1",
                "inputs_sha256": "1" * 64,
                "curation_status": "vouched",
                "review_basis": "unchanged",
            }
        ],
    )
    with pytest.raises(ContractError, match="would remove 2 register record"):
        refresh_review_register(tmp_path, partial, release="6.1.0")
    removed_counts = refresh_review_register(
        tmp_path, partial, release="6.1.0", allow_removals=True, dry_run=True
    )
    assert removed_counts["removed"] == 2

    # Inconsistent status/basis (new + vouched) fails closed
    bad_status = tmp_path / "bad_status.tsv.gz"
    write_tsv(
        bad_status,
        REVIEW_OUTCOMES_COLUMNS,
        [
            {
                "version": "AB000004.1",
                "prior_version": "",
                "inputs_sha256": "d" * 64,
                "curation_status": "vouched",
                "review_basis": "new",
            }
        ],
    )
    with pytest.raises(ContractError, match="inconsistent outcome"):
        refresh_review_register(tmp_path, bad_status, release="6.1.0", allow_removals=True)

    # Already-vouched unchanged row named in --vouch is NOT restamped
    keep_res = refresh_review_register(
        tmp_path, outcomes, release="6.1.0", vouch=["AB000001.1"], dry_run=True
    )
    assert keep_res["unchanged"] == 1
    assert keep_res["refreshed_vouched"] == 0

    # CLI with --vouch-changed + --vouch-file promotes AB000002 (was vouched) and AB000004 (listed),
    # keeps AB000001 at 5.5.0, and keeps AB000003 provisional (was provisional, not vouched)
    vouch_file = tmp_path / "vouch.txt"
    vouch_file.write_text("# reviewed new record\nAB000004.1\n", encoding="utf-8")
    rc = cli.main(
        [
            "refresh-review-register",
            "--repository-root",
            str(tmp_path),
            "--outcomes",
            str(outcomes),
            "--vouch-changed",
            "--vouch-file",
            str(vouch_file),
            "--release",
            "6.1.0",
        ]
    )
    assert rc == 0
    updated = load_review_register(tmp_path)
    assert updated["AB000001"] == Review("AB000001.1", "1" * 64, "vouched", "5.5.0")
    assert updated["AB000002"] == Review("AB000002.2", "b" * 64, "vouched", "6.1.0")
    assert updated["AB000003"] == Review("AB000003.1", "c" * 64, "provisional", "6.1.0")
    assert updated["AB000004"] == Review("AB000004.1", "d" * 64, "vouched", "6.1.0")

    # Reusing the same stale outcomes file against the updated register fails closed
    with pytest.raises(ContractError, match="stale outcomes"):
        refresh_review_register(tmp_path, outcomes, release="6.1.0")


def test_refresh_review_register_rejects_inputs_only_replay_and_basis_mismatches(
    tmp_path: Path,
) -> None:
    reg_path = tmp_path / REVIEW_REGISTER_PATH
    write_tsv(
        reg_path,
        REVIEW_REGISTER_COLUMNS,
        [
            {
                "version": "AB000001.1",
                "curation_status": "vouched",
                "inputs_sha256": "1" * 64,
                "reviewed_release": "6.0.0",
            }
        ],
    )
    outcomes = tmp_path / "inputs_only_outcomes.tsv.gz"
    write_tsv(
        outcomes,
        REVIEW_OUTCOMES_COLUMNS,
        [
            {
                "version": "AB000001.1",
                "prior_version": "AB000001.1",
                "inputs_sha256": "2" * 64,
                "curation_status": "provisional",
                "review_basis": "inputs_changed",
            }
        ],
    )

    # First refresh + re-vouch succeeds
    refresh_review_register(
        tmp_path, outcomes, vouch_changed=True, release="6.1.0"
    )
    updated = load_review_register(tmp_path)
    assert updated["AB000001"] == Review("AB000001.1", "2" * 64, "vouched", "6.1.0")

    # Replaying the same inputs_changed outcomes file fails closed (plain and --vouch-changed)
    with pytest.raises(ContractError, match="stale outcomes"):
        refresh_review_register(tmp_path, outcomes, release="6.2.0")
    with pytest.raises(ContractError, match="stale outcomes"):
        refresh_review_register(
            tmp_path, outcomes, vouch_changed=True, release="6.2.0"
        )

    # version_changed with identical version fails closed
    bad_ver = tmp_path / "bad_ver.tsv.gz"
    write_tsv(
        bad_ver,
        REVIEW_OUTCOMES_COLUMNS,
        [
            {
                "version": "AB000001.1",
                "prior_version": "AB000001.1",
                "inputs_sha256": "3" * 64,
                "curation_status": "provisional",
                "review_basis": "version_changed",
            }
        ],
    )
    with pytest.raises(ContractError, match="stale outcomes"):
        refresh_review_register(tmp_path, bad_ver, release="6.2.0")

    # inputs_changed with differing version fails closed
    bad_inp = tmp_path / "bad_inp.tsv.gz"
    write_tsv(
        bad_inp,
        REVIEW_OUTCOMES_COLUMNS,
        [
            {
                "version": "AB000001.2",
                "prior_version": "AB000001.1",
                "inputs_sha256": "3" * 64,
                "curation_status": "provisional",
                "review_basis": "inputs_changed",
            }
        ],
    )
    with pytest.raises(ContractError, match="stale outcomes"):
        refresh_review_register(tmp_path, bad_inp, release="6.2.0")

    # unchanged row disagreeing with register fails closed
    bad_unch = tmp_path / "bad_unch.tsv.gz"
    write_tsv(
        bad_unch,
        REVIEW_OUTCOMES_COLUMNS,
        [
            {
                "version": "AB000001.1",
                "prior_version": "AB000001.1",
                "inputs_sha256": "9" * 64,
                "curation_status": "vouched",
                "review_basis": "unchanged",
            }
        ],
    )
    with pytest.raises(ContractError, match="stale outcomes"):
        refresh_review_register(tmp_path, bad_unch, release="6.2.0")
