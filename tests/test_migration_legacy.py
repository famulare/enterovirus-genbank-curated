"""Unit tests for the legacy-registry migration's guards.

The migration itself needs `--source-dir` pointing at a private repository, so CI can never run it
end to end. Its fail-closed behaviour is therefore tested here against synthetic inputs: the
disagreement raise, the truncation repair, the quote normalization, the D2 adjudication, the
release-baseline pin and the id assignment are all exercised without touching the private data.
"""

from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

from enterovirus_genbank_curated.contracts import ContractError


def load_script(repository_root: Path, name: str) -> ModuleType:
    """Import a script by path; `scripts/` is not an installed package."""
    path = repository_root / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def load_migration(repository_root: Path) -> ModuleType:
    return load_script(repository_root, "migrate_legacy_registries")


@pytest.fixture(scope="module")
def mig(repository_root: Path) -> ModuleType:
    return load_migration(repository_root)


@pytest.fixture(scope="module")
def vdpv(repository_root: Path) -> ModuleType:
    return load_script(repository_root, "migrate_vdpv_reconciliation")


def decision(**overrides: str) -> dict[str, str]:
    row = {
        "decision_type": "manual_override",
        "subject_key": "AB000001",
        "accession": "AB000001",
        "field_name": "classification",
        "new_value": "wild",
        "reason": "because",
        "evidence_reference": "PMID:1",
        "confirmed_by": "Mike",
        "source_artifact": "manual_review_overrides.csv",
        "status": "active",
        "effective_from": "",
        "effective_through": "",
        "notes": "",
    }
    row.update(overrides)
    return row


# --- repair_spilled_reason ---------------------------------------------------------------------


def test_repair_rejoins_on_the_original_comma(mig: ModuleType) -> None:
    assert mig.repair_spilled_reason("[' fragment-filtered)']") == " fragment-filtered)"


def test_repair_preserves_empty_elements_so_no_comma_is_swallowed(mig: ModuleType) -> None:
    """Dropping a blank element would silently delete one of the curator's commas."""
    assert mig.repair_spilled_reason("['a', '', 'b']") == "a,,b"


def test_repair_refuses_a_payload_it_does_not_understand(mig: ModuleType) -> None:
    for payload in ("('a', 'b')", "{'a': 1}", "just text", "[oops"):
        with pytest.raises(ContractError):
            mig.repair_spilled_reason(payload)


def test_repair_refuses_a_list_of_non_strings(mig: ModuleType) -> None:
    with pytest.raises(ContractError, match="unexpected spilled reason payload"):
        mig.repair_spilled_reason("[1, 2]")


def test_repair_of_blank_is_blank(mig: ModuleType) -> None:
    assert mig.repair_spilled_reason("   ") == ""


# --- normalize_for_plain_tsv -------------------------------------------------------------------


def test_normalization_pairs_quotes(mig: ModuleType) -> None:
    got = mig.normalize_for_plain_tsv('says "circulating" here', where="x")
    assert got == "says “circulating” here"


def test_normalization_refuses_an_odd_quote_count(mig: ModuleType) -> None:
    with pytest.raises(ContractError, match="odd number"):
        mig.normalize_for_plain_tsv('one " quote', where="x")


def test_normalization_refuses_tabs_and_newlines(mig: ModuleType) -> None:
    for bad in ("a\tb", "a\nb", "a\rb"):
        with pytest.raises(ContractError, match="tab or newline"):
            mig.normalize_for_plain_tsv(bad, where="x")


def test_normalization_refuses_preexisting_typographic_quotes(mig: ModuleType) -> None:
    """Mixing would let pairing produce two opens and one close."""
    with pytest.raises(ContractError, match="already contains a typographic quote"):
        mig.normalize_for_plain_tsv('“a" b"', where="x")


def test_normalization_leaves_unquoted_text_untouched(mig: ModuleType) -> None:
    text = "tier3 engineered/lab — patent fragment (<50nt, fragment-filtered)"
    assert mig.normalize_for_plain_tsv(text, where="x") == text


# --- labelled / joined ------------------------------------------------------------------------


def test_labelled_names_each_attribute(mig: ModuleType) -> None:
    row = {"reference_label": "Sabin1", "serotype": "1", "blank": ""}
    got = mig.labelled(row, ("reference_label", "serotype", "blank"))
    assert got == "reference_label=Sabin1; serotype=1"


def test_labelled_refuses_values_that_would_make_it_ambiguous(mig: ModuleType) -> None:
    with pytest.raises(ContractError, match="ambiguous"):
        mig.labelled({"a": "x; y"}, ("a",))


def test_joined_refuses_multiple_prose_columns(mig: ModuleType) -> None:
    """Curator prose contains ';', so joining two prose columns is unsplittable."""
    with pytest.raises(ContractError, match="unsplittable"):
        mig.joined({"a": "x", "b": "y"}, ("a", "b"))


# --- resolve_duplicate_assertions -------------------------------------------------------------


def test_agreeing_duplicates_are_retired_by_declared_precedence(mig: ModuleType) -> None:
    rows = [
        decision(source_artifact="legacy_accession_classification_overrides.csv",
                 decision_type="legacy_classification_override"),
        decision(source_artifact="manual_review_overrides.csv"),
    ]
    mig.resolve_duplicate_assertions(rows)
    by_source = {r["source_artifact"]: r for r in rows}
    assert by_source["manual_review_overrides.csv"]["status"] == "active"
    legacy = by_source["legacy_accession_classification_overrides.csv"]
    assert legacy["status"] == "retired"
    assert "governed by manual_review_overrides.csv" in legacy["notes"]


def test_disagreeing_duplicates_raise_rather_than_apply_precedence(mig: ModuleType) -> None:
    """A scientific disagreement must reach a human, not be settled by a filename ranking."""
    rows = [
        decision(source_artifact="legacy_accession_classification_overrides.csv",
                 decision_type="legacy_classification_override", new_value="engineered"),
        decision(source_artifact="manual_review_overrides.csv", new_value="wild"),
    ]
    with pytest.raises(ContractError, match="registries disagree"):
        mig.resolve_duplicate_assertions(rows)


def test_duplicate_from_an_unranked_source_raises(mig: ModuleType) -> None:
    rows = [
        decision(source_artifact="date_review_overrides.csv", decision_type="date_override"),
        decision(source_artifact="manual_review_overrides.csv"),
    ]
    with pytest.raises(ContractError, match="no declared precedence"):
        mig.resolve_duplicate_assertions(rows)


def test_a_retired_row_does_not_block_a_later_duplicate_check(mig: ModuleType) -> None:
    """Only `active` rows compete, so retiring one must not mask a second clash."""
    rows = [decision(), decision(status="retired", new_value="engineered")]
    mig.resolve_duplicate_assertions(rows)
    assert [r["status"] for r in rows] == ["active", "retired"]


# --- apply_d2 ---------------------------------------------------------------------------------


def d2_baseline(mig: ModuleType) -> list[dict[str, str]]:
    rows = []
    for accession in mig.D2_ACCESSIONS:
        rows.append(decision(
            subject_key=accession, accession=accession,
            decision_type="legacy_classification_override", new_value="engineered",
            source_artifact="legacy_accession_classification_overrides.csv",
        ))
        rows.append(decision(subject_key=accession, accession=accession, new_value="wild"))
    return rows


def test_d2_supersedes_the_legacy_rows_and_adds_three(mig: ModuleType) -> None:
    rows = mig.apply_d2(d2_baseline(mig))
    superseded = [r for r in rows if r["status"] == "superseded"]
    added = [r for r in rows if r["source_artifact"] == mig.D2_SOURCE]
    assert len(superseded) == 3
    assert len(added) == 3
    assert all(r["notes"].startswith("superseded") for r in superseded)
    assert not any(r["notes"].startswith("superseded") for r in added)


def test_d2_added_rows_inherit_nothing_from_a_neighbour(mig: ModuleType) -> None:
    """An earlier version spread `{**anchor}`, attributing a 2026 call to a registry file."""
    rows = mig.apply_d2(d2_baseline(mig))
    for row in (r for r in rows if r["source_artifact"] == mig.D2_SOURCE):
        assert row["field_name"] == "engineered_or_construct"
        assert row["new_value"] == "FALSE"
        assert row["reason"] != "because", "inherited the neighbour's reason"
        assert row["evidence_reference"] == mig.D2_EVIDENCE
        assert row["status"] == "active"


def test_d2_is_independent_of_registry_row_order(mig: ModuleType) -> None:
    forward = mig.apply_d2(d2_baseline(mig))
    reversed_rows = mig.apply_d2(list(reversed(d2_baseline(mig))))
    key = lambda rows: sorted(  # noqa: E731 - local comparison helper
        tuple(sorted(r.items())) for r in rows if r["source_artifact"] == mig.D2_SOURCE
    )
    assert key(forward) == key(reversed_rows)


def test_d2_raises_if_the_legacy_rows_are_absent(mig: ModuleType) -> None:
    with pytest.raises(ContractError, match="expected to supersede"):
        mig.apply_d2([decision()])


# --- apply_dq205099_annotation ------------------------------------------------------------------


def dq_row(mig: ModuleType, **overrides: str) -> dict[str, str]:
    row = decision(
        subject_key=mig.DQ205099_ACCESSION, accession=mig.DQ205099_ACCESSION,
        decision_type="legacy_classification_override", new_value="engineered",
        source_artifact="legacy_accession_classification_overrides.csv",
    )
    row.update(overrides)
    return row


def test_the_annotation_adds_a_note_and_changes_nothing_else(mig: ModuleType) -> None:
    """The whole point of the DQ205099 disposition: marked, not overturned."""
    before = dq_row(mig)
    rows = mig.apply_dq205099_annotation([dict(before)])
    assert len(rows) == 1, "the annotation must not add a decision row"
    after = rows[0]
    assert after["notes"] == mig.DQ205099_NOTE
    for column, value in before.items():
        if column != "notes":
            assert after[column] == value, f"{column} changed"


def test_the_annotation_preserves_the_curators_raw_reason(mig: ModuleType) -> None:
    """D1 carries what the author typed. The note corrects the record; the reason field does not."""
    raw = "miscoded. This is codon-deoptimized Sabin2: https://example.invalid/patent"
    after = mig.apply_dq205099_annotation([dq_row(mig, reason=raw)])[0]
    assert after["reason"] == raw


def test_the_annotation_appends_rather_than_overwriting_an_existing_note(mig: ModuleType) -> None:
    after = mig.apply_dq205099_annotation([dq_row(mig, notes="attr=1")])[0]
    assert after["notes"] == f"attr=1; {mig.DQ205099_NOTE}"


def test_the_annotation_raises_when_its_subject_is_absent(mig: ModuleType) -> None:
    """A renamed or re-exported legacy file must fail loudly, not drop the note silently."""
    with pytest.raises(ContractError, match="expected exactly one legacy engineered row"):
        mig.apply_dq205099_annotation([decision()])


def test_the_annotation_raises_on_more_than_one_candidate(mig: ModuleType) -> None:
    with pytest.raises(ContractError, match="found 2"):
        mig.apply_dq205099_annotation([dq_row(mig), dq_row(mig)])


def test_the_annotation_refuses_to_run_twice(mig: ModuleType) -> None:
    """Appending the note again would read as a second, corroborating judgment."""
    once = mig.apply_dq205099_annotation([dq_row(mig)])
    with pytest.raises(ContractError, match="already annotated"):
        mig.apply_dq205099_annotation(once)


def test_the_annotation_refuses_a_row_that_was_overturned(mig: ModuleType) -> None:
    """The note asserts the label was upheld, so it must not land on a superseded row.

    Not reachable by mutating the real migration — making D2 cover DQ205099 trips D2's own anchor
    check first — so the guard is exercised directly here rather than left unproven.
    """
    with pytest.raises(ContractError, match="not active"):
        mig.apply_dq205099_annotation([dq_row(mig, status="superseded")])


# A `test_the_annotation_records_the_evidence_it_claims_to` checked seven phrases against
# `mig.DQ205099_NOTE`, this module's own constant. Removed 2026-07-30: asserting a string against
# itself pins a figure to its own spelling, which is the anti-pattern recorded at
# `tests/test_legacy_registry.py`'s divergence test. The same seven phrases are checked against the
# *shipped ledger* in `test_the_fourth_engineered_call_is_annotated_and_still_active`, and the
# `3 nt/7439` figure is recomputed from `final/canonical/sequences.fasta.gz` in
# `test_the_stated_divergences_are_recomputable_from_the_shipped_sequences`, which additionally
# requires a ledger row to state the measured value. Two checks with contact to data outrank a third
# with none.


# --- assign_ids -------------------------------------------------------------------------------


def test_ids_are_content_derived_and_suffixed_on_collision(mig: ModuleType) -> None:
    """Two rows differing only in reason share an identity tuple, so one takes a `-2` suffix."""
    import hashlib

    rows = mig.assign_ids([decision(reason="first"), decision(reason="second")])
    digest = hashlib.sha256(
        "|".join(rows[0][c] for c in mig.ID_COLUMNS).encode("utf-8")
    ).hexdigest()[:12]
    assert sorted(r["decision_id"] for r in rows) == [f"D-{digest}", f"D-{digest}-2"]


def test_ids_differ_when_the_asserted_value_differs(mig: ModuleType) -> None:
    rows = mig.assign_ids([decision(new_value="wild"), decision(new_value="engineered")])
    assert len({r["decision_id"] for r in rows}) == 2


def test_ids_do_not_depend_on_input_order(mig: ModuleType) -> None:
    rows = [decision(reason="a"), decision(field_name="serotype", new_value="2")]
    forward = {r["decision_id"] for r in mig.assign_ids(list(rows))}
    backward = {r["decision_id"] for r in mig.assign_ids(list(reversed(rows)))}
    assert forward == backward


# --- assert_release_baseline ---------------------------------------------------------------------
#
# The private repository is a live working tree, so "re-run the migration" is not a repeatable
# operation over time. New rows there are well-formed and migrate cleanly, which is why the drift is
# silent and has to be checked by count rather than by validity.


def test_the_baseline_pin_passes_on_the_release_era_count(mig: ModuleType) -> None:
    rows = [decision(subject_key=f"AB{n:06d}") for n in range(mig.EXPECTED_BASELINE_DECISIONS)]
    assert mig.assert_release_baseline(rows) is rows


def test_the_baseline_pin_refuses_a_source_that_gained_decisions(mig: ModuleType) -> None:
    """The observed 2026-07-29 case: two `date_override` rows appeared mid-session."""
    rows = [decision(subject_key=f"AB{n:06d}") for n in range(mig.EXPECTED_BASELINE_DECISIONS + 2)]
    with pytest.raises(ContractError) as caught:
        mig.assert_release_baseline(rows)
    message = str(caught.value)
    assert str(mig.EXPECTED_BASELINE_DECISIONS + 2) in message
    assert str(mig.EXPECTED_BASELINE_DECISIONS) in message
    assert "--allow-baseline-drift" in message, "the message must say how to proceed deliberately"


# Two thinner variants were removed on 2026-07-30 — `-1` rows, and `allow_drift=True` accepting a
# drifted count. The two above already bracket the guard from both sides, the second against the
# real observed drift rather than a synthetic one; the `-1` case exercised the same inequality as
# `+2`, and the override case asserted only that a flag documented as "deliberately awkward" does
# what its name says.


def test_the_pinned_baseline_matches_the_committed_ledger(
    mig: ModuleType, vdpv: ModuleType, repository_root: Path
) -> None:
    """The pin and the shipped artifact must describe the same release.

    This used to assert `EXPECTED_BASELINE_DECISIONS + len(D2_ACCESSIONS) == 2756` — an arithmetic
    identity among two module constants and a literal in this file, which opens no artifact and so
    stays green through exactly the drift it claims to catch. It now counts the committed ledger.
    """
    with (repository_root / "registry/decisions.tsv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    carried = len(mig.SUPERSEDED_CARRY_FORWARD)
    reconciled = vdpv.EXPECTED_SOURCE_ROWS
    # Landed 2026-07-31 outside either migration: the two `engineered_or_construct` TRUE rows the
    # re-adjudication's remediation requires (`CS406483`, correcting its own superseded FALSE, and
    # `PU749298`, which had no row at all). Named as its own term rather than folded into one of the
    # migration constants, because neither generator produces them and bumping a generator's pin to
    # absorb a hand-landed row is exactly the drift this test exists to catch.
    readjudication = 2
    # Two more the same day, and counted apart for the same reason: `LY501105`/`LZ216100`
    # `engineered_or_construct=FALSE`, the CAVA cold-adaptation pair Appendix B left open in either
    # direction and the curator resolved on the WO2006042156 parental-deposit precedent.
    cava_parental = 2
    # Three more the same day, same reason again: `AJ416942`, `DQ205099` and `FJ517648`, the only
    # active assertions whose `classification` value was outside the controlled vocabulary, each
    # repaired by a new row that supersedes the malformed one. Neither generator produces them.
    vocabulary_repairs = 3
    # 115 more the same day: the 95-record cVDPV epidemiological override (Cameroon PMID 25542478,
    # European wastewater PMID 39850005) and 20 strain-identity/provenance decisions (Sabin seed
    # strains, the Cox/Lederle/CHAT vaccine family, three engineered/lab patent deposits). Neither
    # generator produces these either.
    #
    # 28 more the same day, closing the largest remaining discrepancy block: 24
    # reference_or_lab_text records (12 Sabin, 10 engineered/lab, 1 recombinant/lab, 1
    # reference/lab) and 4 more group_A_text_owned cVDPV records.
    cvdpv_and_strain_identity = 115 + 28
    # 1,379 more on 2026-08-01: every record whose `virus_group` the build still declined, filled
    # with the upstream release's own assignment as `is_poliovirus`. Neither generator produces
    # them.
    upstream_partition = 1385
    # 13 more on 2026-08-01, and the whole of release 4.1.0: accession-level
    # `poliovirus_classification` adjudications (1 VDPV, 4 iVDPV, 2 engineered/lab, 4 chimera, 2
    # confirmed wild). Neither generator produces them either.
    polio_classification = 13
    # 173 more on 2026-08-14: the `origin_unknown` review of 2026-05-28, projected as 74
    # `origin_class` and 99 `sampling_frame` rows over 110 of the 115 accessions it covered. Neither
    # generator produces them; `tests/test_decision_ledger.py` documents the three filters that take
    # 115 accessions to 173 rows.
    origin_unknown = 173
    # 14 more the same day: release 5.0.0's correctness pass — 3 carve exclusions, 5 serotype
    # relabels, 6 engineered_or_construct TRUE. Plus 1 on 2026-08-16, DQ205099, the seventh record
    # of that last class. Neither generator produces them.
    release_5 = 3 + 5 + 6 + 1
    # 19 more on 2026-08-16: the review of `wild` records with low synonymous capsid distance —
    # 15 Sabin-like, 2 VDPV, 2 wild, every one a `classification` row. Neither generator produces
    # them. The same review also retires 2 rows and supersedes 2, which move statuses rather than
    # the row count and are pinned in `tests/test_decision_ledger.py` instead.
    low_synonymous_review = 19
    # 20 more on 2026-11-17: the half of the 2026-07-30 defective-interfering ruling that never
    # landed. `engineered_or_construct = FALSE` shipped at the time; the positive tag saying what
    # the record *is* did not, and `defective-interfering particle` sat unused in the controlled
    # vocabulary. Ten of the fourteen records in the series take it as `classification` rows in
    # 5.1.0, `M29182`/`M29183` take it in 5.2.0 superseding the `Sabin` rows they held, and
    # `M30213`/`M30219` take eight rows between them: `is_poliovirus = TRUE` (superseding the
    # `membership_confirmation_not_polio` rows that held them outside the partition),
    # `classification`, `origin_class` and `sampling_frame`. Neither generator produces them.
    defective_interfering = 10 + 2 + 8
    # 2,960 more on 2026-12-12 (release 5.5.0, Issue #9 Stage 1 + Stage 2): 2,494 direct
    # `vdpv_lineage_assignment` rows (1,814 Stage 1 + 680 Stage 2; `KX162715` withheld as
    # unresolved deposit anomaly), 460 hygiene/promotion `manual_override` rows (41 Stage 1 + 140
    # Stage 2 hygiene + 279 Stage 2 promotions), and 6 `date_override` rows (4 Amish + Israel
    # `OR537386` + Brazil `KU198435`) under `vdpv_lineage_curation_2026-12-12` (21 conflicting
    # prior rows superseded in place).
    vdpv_lineage_curation = 2494 + 460 + 6
    # 2 more on 2026-12-15 (V6-4 and V6-5, issue #15): the collection-date review, which added the
    # `collection_date_curated` ledger field and used it twice — Brazil `KU198435` `2014-01` at
    # month precision, superseding the year-only row in place, and Senegal `ON604878`
    # `2020-12-24` at day precision, which had no prior row. Neither generator produces them, and
    # the nine year overrides the review left at year precision move no rows at all.
    #
    # 3 more on 2026-12-16 (V6-6 and V6-8): Israel `OR537386` `2022-08-02` at day precision,
    # superseding its year-only row in place, plus its two submission-block siblings `OR537385`
    # and `OR537392` carrying the identical `02-Aug-2002` / `2AUG22` century-digit typo (no prior
    # row). The same follow-up corrected the provenance recorded for the nine remaining year
    # overrides (V6-7), which adds no row.
    date_precision_review = 2 + 3
    expected = (
        mig.EXPECTED_BASELINE_DECISIONS
        + len(mig.D2_ACCESSIONS)
        + carried
        + reconciled
        + readjudication
        + cava_parental
        + vocabulary_repairs
        + cvdpv_and_strain_identity
        + upstream_partition
        + polio_classification
        + origin_unknown
        + release_5
        + low_synonymous_review
        + defective_interfering
        + vdpv_lineage_curation
        + date_precision_review
    )
    assert len(rows) == expected, (
        f"registry/decisions.tsv holds {len(rows)} decisions but the two migrations are pinned to "
        f"{mig.EXPECTED_BASELINE_DECISIONS} baseline + {len(mig.D2_ACCESSIONS)} D2 additions + "
        f"{carried} carried-forward supersessions + {reconciled} reconciliation-allowlist rows + "
        f"{readjudication} re-adjudication rows + {cava_parental} CAVA parental rows + "
        f"{vocabulary_repairs} vocabulary repairs + {cvdpv_and_strain_identity} cVDPV/strain-"
        f"identity decisions + {upstream_partition} upstream-partition projections + "
        f"{polio_classification} 4.1.0 classification adjudications + "
        f"{origin_unknown} origin_unknown projections + {release_5} release-5.0.0 rows + "
        f"{low_synonymous_review} low-synonymous-capsid review rows = {expected}. "
        f"Bumping one without the others is the drift the pin exists to catch."
    )


def test_the_shipped_ledger_carries_the_current_d2_evidence(
    mig: ModuleType, repository_root: Path
) -> None:
    """The committed artifact must match the generator that claims to produce it.

    Nothing checked this, which is how the `7435`->`7439` correction reached the module docstring
    and both READMEs while `D2_EVIDENCE` — the string actually written into the ledger — kept the
    old figure. Editing the constant without regenerating, or hand-editing the ledger, fails here.
    """
    with (repository_root / "registry/decisions.tsv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))

    # Narrowed on 2026-07-31. The re-adjudication landed two further rows under the same
    # `source_artifact` — the curator's answers really are their source — so "every row from that
    # adjudication" is no longer the same set as "every row this generator wrote". The generator's
    # rows are the FALSE assertions on the D2 accessions; the additions are TRUE and are checked in
    # `tests/test_decision_ledger.py` instead. Widening the filter would let a generator regression
    # hide behind a hand-landed row.
    added = [
        row for row in rows
        if row["source_artifact"] == mig.D2_SOURCE
        and row["field_name"] == "engineered_or_construct"
        and row["new_value"] == "FALSE"
        and row["subject_key"] in mig.D2_ACCESSIONS
    ]
    assert len(added) == len(mig.D2_ACCESSIONS), added
    for row in added:
        assert row["evidence_reference"] == mig.D2_EVIDENCE, (
            f"{row['subject_key']}: the shipped evidence_reference is not the current "
            f"D2_EVIDENCE. Regenerate the ledger, or revert the constant."
        )
        # `notes` is the one field a later pass may legitimately rewrite, and one did: CS406483's
        # FALSE was superseded on 2026-07-31, so its note now records that rather than the
        # generator's. `evidence_reference` above is checked unconditionally because the
        # *measurement* does not change when the conclusion is revisited — 6 nt from MEF1 is 6 nt.
        if row["status"] == "superseded":
            assert row["subject_key"] == "CS406483", row["subject_key"]
            assert row["notes"].startswith("superseded 2026-07-31 by"), row["subject_key"]
        else:
            assert row["notes"] == mig.D2_ADDED_NOTE, row["subject_key"]

    # Narrowed again on 2026-08-01, for the same reason as `added` above: the 4.1.0 adjudication
    # superseded CS406483's `manual_override` classification too, and D2 overturned the *legacy
    # bridge's* call. Selecting by `decision_type` names the rows this generator actually wrote.
    superseded = [
        row for row in rows
        if row["subject_key"] in mig.D2_ACCESSIONS
        and row["status"] == "superseded"
        and row["field_name"] == "classification"
        and row["decision_type"] == "legacy_classification_override"
    ]
    assert len(superseded) == len(mig.D2_ACCESSIONS), superseded
    for row in superseded:
        assert row["notes"] == mig.D2_SUPERSEDED_NOTE, row["subject_key"]

    assert "7435" not in mig.D2_EVIDENCE, (
        "the Sabin-frame denominator is the curator's, carried verbatim in `reason` under D1. "
        "Migration-authored evidence states the pairwise figure this repository can reproduce."
    )
