"""Same-sequence consistency invariants for the `engineered_or_construct` column.

Two byte-identical sequences are the same genotype. `engineered` is a claim *about a genotype* —
whether someone deliberately produced it for a purpose — so two records carrying the identical
`sequence_sha256` cannot generally disagree about it.

What each check here does and does not protect, stated honestly, because an earlier version of this
file overclaimed and an adversarial review caught it:

- **Invariant A** (`test_same_sequence_patent_and_synthetic_deposits_agree`) constrains
  same-sequence `PAT`/`SYN` deposits. It **is a live guard now**, which it was not when this file
  was written. Then, every one of the canonical PAT/SYN records shipped TRUE, so the blanket-patent
  test and the SYN pins together *entailed* A's green and it had no independent detection power.
  R-CONSTRUCT-2 broke that uniformity: of 516 PAT/SYN records the build now ships 31 TRUE (24 PAT,
  7 SYN) and 485 PAT FALSE, so a same-sequence PAT group *can* disagree and nothing else here would
  see it. The caveat below is kept as the record of what changed the answer.

- **Invariant B** (`test_same_sequence_splits_match_the_known_defect_set`) is the live guard. It
  constrains every division, pinning the **exact set** of groups that carry a TRUE alongside a
  byte-identical FALSE. All 12 of today's violations are PAT-vs-VRL, which Invariant A's division
  restriction excludes by construction — so B, not A, is what covers the real defects.

- **The ledger check** (`test_the_ledger_does_not_split_a_byte_identical_group`) is the only check
  in this file that reads a layer this repository actually *writes*. `final/canonical/` moves only
  on a deliberate, infrequent release refresh (three commits as of 2.4.1: the 2.1.5 initial
  release, the 2.3.0 refresh, the 2.4.1 refresh) and nothing here rebuilds it on every push, so a
  canonical-only check lags behind a curation mistake made today by however long it is until the
  next refresh. The historical D2 defect was exactly that shape — a ledger assertion applied to one
  member of a byte-identical pair — and it is **still live**: the ledger sets `CS406482` FALSE and
  says nothing about `PU749297`. This check makes that visible and pins it.

Why the invariants exist at all: the D2 adjudication set `CS406482` to FALSE while leaving
`PU749297` — byte-identical, the same patent sequence re-deposited in a 2024 continuation — at TRUE.
Nothing in the suite noticed, because no check compared same-sequence records.

See `docs/engineered-full-population-readjudication.md` §7 for the measurement behind the scoping
choice, including why a sequence-length floor was rejected in favour of an explicit allowlist.

Regenerating the pins
---------------------

Every `EXPECTED_*` value and both pinned split sets are measured from the shipped release. When a
rebuild deliberately moves them, recompute rather than hand-editing:

    .venv/bin/python -m pytest tests/test_engineered_invariants.py -q

then read the actual values out of the failure messages — each assertion prints what it measured
alongside what it expected, so a diff of pin-versus-reality is legible without a separate script.
`EXPECTED_CONSTRAINED_MEMBERSHIP_SHA256` is the one exception, since a digest mismatch cannot show
its own contents; `test_invariant_a_scope_membership_is_pinned` prints the recomputed digest.

Mutation evidence
-----------------

Recorded because this repository's rule is that a check is not finished until a mutation proves it
fires (`docs/review-backlog.md`, root cause R3).

**Two rounds of this record have now been wrong, and the second failure is instructive.** Round one
named the wrong test for a mutation. Round two fixed that by transcribing `-rf` summaries verbatim —
and still misattributed mutation 6, because `-rf` names the failing *test* and never the failing
*assertion*. The swap used then (`A37539` PAT→VRL plus `AB053603`/`AB053959` VRL→PAT) was not
scope-neutral: it moved 513 → 514, so the record-count assert fired and the digest was never
reached. The method could not support the claim being made with it. Mutation 6 below is replaced
with one verified scope-neutral *and* count-neutral first, so the digest is genuinely isolated.

Nine mutations, 2026-07-30, against the design at this commit. Data mutations were applied to the
shipped artifacts themselves and reverted, with sha256 re-verified afterwards. Test IDs are in full;
all are in this module.

The three files the battery mutates, at their current 2.4.1 bytes — re-pinned 2026-07-30, since the
figures recorded here previously were measured against 2.3.0-era bytes and two of the three had
moved. Restoration after any future mutation means matching these:

    canonical        `bde4be0f…`   final/canonical/sequence_metadata.tsv.gz
    source records   `e9f0dac6…`   final/source/normalized_tsv/records.tsv.gz   (unchanged by 2.4.1)
    ledger           `a3fa5087…`   registry/decisions.tsv

The battery itself was not re-run to re-pin them: the mutations test the *mechanism*, not any
specific byte content, and every test in this module passes clean against the current 2.4.1
`final/`.

1. **`CS406436` TRUE→FALSE on disk** — the D2 defect reproduced in the shipped bytes, leaving its
   byte-identical twin `PU749305` at TRUE. **6 failed:**
   `test_the_engineered_population_matches_its_pins`,
   `test_the_blanket_patent_flag_is_recorded_as_a_known_defect`,
   `test_same_sequence_patent_and_synthetic_deposits_agree`,
   `test_invariant_a_detects_a_split_in_every_constrained_group`,
   `test_same_sequence_splits_match_the_known_defect_set`,
   `test_invariant_b_detects_a_new_split_in_every_agreeing_group`.
   The ledger check correctly does **not** fire: it measures the ledger's coherence, and this
   mutation moves canonical only. That separation is deliberate.

2. **`AB053603` FALSE→TRUE and `M14761` TRUE→FALSE on disk** — count-neutral: the TRUE total stays
   543, the ≥3000 nt count stays 58, PAT/SYN untouched, while `AB053603` now splits from its
   byte-identical twin `AB053959`. This is the mutation that left the *original* design fully green
   (`7 passed, 1 xfailed`), because a `strict=True` xfail cannot distinguish 12 violations from 13.
   **2 failed:** `test_same_sequence_splits_match_the_known_defect_set`,
   `test_invariant_b_detects_a_new_split_in_every_agreeing_group`. Verified separately that
   `test_the_engineered_population_matches_its_pins` still **passes** — detection comes from the set
   comparison, not from any count.

3. **Code sabotage: `SYN` deleted from `DELIBERATE_DEPOSIT_DIVISIONS`.** All 7 canonical SYN records
   are sha256 singletons, so a PAT-only restriction yields *identically* 178 groups / 374 records
   and both group pins stay green. **1 failed:** `test_invariant_a_scope_membership_is_pinned`
   (513 → 506). This is the only thing standing between the invariant and a silently halved scope.

4. **Code sabotage: a two-accession skip added to `disagreeing_groups`** for the real byte-identical
   PAT pair `{A37539, A37564}` — the weakening the original single-pair control passed under.
   **1 failed:** `test_invariant_a_detects_a_split_in_every_constrained_group`.

5. **Ledger mutations, both directions.** (a) An active `engineered_or_construct=TRUE` row added for
   `AB053603` while its twin `AB053959` has none → **1 failed:**
   `test_the_ledger_does_not_split_a_byte_identical_group`. (b) The existing `CS406482` D2 row
   flipped `active`→`retired`, so a *pinned* incoherence disappears → **same 1 failed.** Sensitive
   to a new curation mistake and to the quiet removal of a known one.

6. **Scope-neutral compensating swap on disk:** `A37539`/`A37564` PAT→VRL plus `M30211`/`M30212`
   VRL→PAT — both members of the leaving group, both of the joining group, all four TRUE. Verified
   before running that **every** count pin is preserved: 513 scoped, 178 groups, 374 records, 506
   PAT total, 506 PAT TRUE. **1 failed:** `test_invariant_a_scope_membership_is_pinned`, and via the
   digest this time (`a1e8c284…` → `a6ae8d40…`), which is the assertion the pin exists for.

7. **Ledger asserts TRUE for `ON596331` alone**, leaving eight byte-identical twins silent.
   **Green before this design; now 1 failed:**
   `test_the_ledger_does_not_split_a_byte_identical_group`.

8. **Ledger applies the planned flip to 7 of the 8 TRUE members of the `DD214216` group**, missing
   `LZ216101` — this repository's own landing sequence executed with one member overlooked, which is
   the D2 defect exactly. **Green before this design; now 1 failed:**
   `test_the_ledger_does_not_split_a_byte_identical_group`.

9. **`DD214217` added to `LEGITIMATE_SAME_SEQUENCE_SPLITS`, then flipped TRUE→FALSE on disk** — a
   silent resolution inside an exempt group, which the per-accession suppressor made invisible in
   both directions. **4 failed:** `test_the_engineered_population_matches_its_pins`,
   `test_the_blanket_patent_flag_is_recorded_as_a_known_defect`,
   `test_same_sequence_splits_match_the_known_defect_set`,
   `test_invariant_b_detects_a_new_split_in_every_agreeing_group`.

What no mutation reddened on its own, **as of that run**: Invariant A never failed without a
neighbouring check failing too, because three checks entailed its green — the blanket-patent test,
the SYN pins, and the membership digest. The first of those is gone and the population it described
is no longer uniform, so that entailment no longer holds and A's green now says something. The
battery has not been re-run since; two of its nine mutations name a test that no longer exists
(6 failed / 4 failed become 5 and 3), and re-running it against 5.0.0's bytes is the honest way to
re-establish what each check detects.
"""

from __future__ import annotations

import collections
import csv
import hashlib
from pathlib import Path

import pytest

from enterovirus_genbank_curated.contracts import ACTIVE_STATUS
from enterovirus_genbank_curated.oracle.release import read_tsv_gz

CANONICAL_METADATA = "final/canonical/sequence_metadata.tsv.gz"
SOURCE_RECORDS = "final/source/normalized_tsv/records.tsv.gz"
LEDGER = "registry/decisions.tsv"

ENGINEERED_COLUMN = "engineered_or_construct"

# Divisions whose members are deliberate deposits rather than sampled virus (Invariant A's scope).
DELIBERATE_DEPOSIT_DIVISIONS = frozenset({"PAT", "SYN"})

LONG_SEQUENCE_NT = 3000

# Invariant B escape hatch: a same-sequence split that is *legitimate*, keyed by the group's TRUE
# members (the same shape as `KNOWN_SAME_SEQUENCE_SPLITS`) with the reason it is allowed.
#
# Keyed by group rather than by accession on purpose. A per-accession suppressor let a group whose
# every TRUE member was exempt vanish from the comparison altogether, which is the F1 defect again;
# see `unexplained_true_members`. Pinning the group means an exemption records a state instead of
# hiding one.
#
# Empty today, and **empty is not the end state.** The curator's CDC-convention rule (Q6) means a
# primary named vaccine-seed deposit is TRUE while a field isolate byte-identical to it stays FALSE
# — a real distinction between a manufactured product and a virus sampled out of the world. §7 of
# the re-adjudication measures that once the Q5/Q6 vaccine-source set flips, **about 10 entries are
# required**, and **7** of those are the same groups listed in `KNOWN_SAME_SEQUENCE_SPLITS` below,
# re-disagreeing in the opposite direction: `AY082683`→(`A09260`), `AY184219`→(`DD214220`),
# `AY184220`→(`DD214222`), `AY184221`→(`DD214224`), `V01150`→(`DD214219`…), `X00595`→(`DD214221`),
# `X00596`→(`DD214223`). So entries migrate from that pin into this one; they do not simply
# disappear. (Said 6 previously — that figure was §7's full-length/short split, a different
# partition.)
LEGITIMATE_SAME_SEQUENCE_SPLITS: dict[tuple[str, ...], str] = {}

# Population pins for the column itself. Nothing anywhere pinned these before, which is precisely
# how the values drifted far enough to need a full re-adjudication: 543 records shipped TRUE and no
# check knew what the number was supposed to be.
#
# `EXPECTED_PAT_TRUE == EXPECTED_PAT_IN_CANONICAL` is not a curation outcome. It is the signature of
# the defect: `\bPAT\b` matched as free text inside a 20-field blob, so *every* patent-division
# record is flagged engineered regardless of what its sequence is. When the rule is rewritten this
# equality is the first thing that should break.
# 38 -> 44 on 2026-08-14: the six the 2026-08-12 adjudication ratified TRUE (`M14761`, `S61236`,
# `S65446`/`447`/`449`/`450`). All six are division VRL, so `EXPECTED_PAT_TRUE` and
# `EXPECTED_SYN_TRUE` do not move — which is the check that the six are the residue of
# R-CONSTRUCT-2's structural narrowness and not a widening of it.
# +1 on 2026-08-16: `DQ205099`, the seventh of the same class and also division VRL, so the two
# division pins below still do not move.
# +1 on 2026-12-12 (Release 5.5.0 Stage 2 hygiene): `E00768` (PAT division, 1,146 nt, Patent
# JP 1986074585-A cyclic double-strand DNA plasmid coding for Sabin 2 VP1 AA92-105).
EXPECTED_TRUE_TOTAL = 38 + 6 + 1 + 1
# +1 on 2026-08-16: `DQ205099`, a 7.4 kb complete genome of CDC clone S2R9. It joins the
# hand-adjudicated long population, and the re-adjudication doc's disposition table names it.
EXPECTED_TRUE_AT_LEAST_3000NT = 12
EXPECTED_PAT_IN_CANONICAL = 512 - 3
EXPECTED_PAT_TRUE = 24 + 1
EXPECTED_SYN_IN_CANONICAL = 7
EXPECTED_SYN_TRUE = 7

# Invariant A's scope, pinned as a record count rather than only as constrained-group counts.
# Without this, deleting `SYN` from `DELIBERATE_DEPOSIT_DIVISIONS` is undetectable: all 7 canonical
# SYN records are sha256 singletons, so they contribute nothing to the group/record pins below and
# a PAT-only restriction yields *identically* 178/374.
# 519 -> 516 on 2026-08-14: `FV537075`/`76`/`77` are PAT-division records and were carve-excluded,
# so they leave the scope with the carve.
EXPECTED_SCOPED_RECORDS = 519 - 3

# Pinned so a future change that *stops* constraining records — by moving them out of PAT/SYN, or
# by dropping them from canonical — fails loudly instead of turning the invariant into a check over
# an empty set.
EXPECTED_CONSTRAINED_GROUPS = 179 - 1
EXPECTED_CONSTRAINED_RECORDS = 381 - 2

# Counts alone constrain cardinality, not membership: a compensating swap (one group leaving the
# scope, another joining) preserves 178/374 exactly. This digest pins *which* groups and which
# accessions, so such a swap is visible.
# Re-pinned 2026-08-14 with the three FV5370xx carve exclusions. Two of the three sat in a
# constrained sha256 group, which is why the record count drops by 2 and the group count by 1.
EXPECTED_CONSTRAINED_MEMBERSHIP_SHA256 = (
    "95f8a059bb78a80d5271e6cc3098fe82863c47c8bbed2a01a2563ff1a9bad2da"
)

# The population the general falsification controls run over.
#
# Moved at the 2.1.5 → 2.3.0 release refresh: 1644 → 1625 and 1632 → 1613. That release drops 245
# canonical records (unaligned non-polio), which collapses 19 identical-sequence groups below two
# members. Both counts fall by exactly 19 because all 19 were agreeing groups. Purely a
# population-size effect — re-measured, not derived.
EXPECTED_MULTI_MEMBER_GROUPS = 1626 - 1
EXPECTED_AGREEING_MULTI_MEMBER_GROUPS = 1626 - 1

# Invariant B's outstanding violations, pinned as the exact set of TRUE members per group.
#
# A count would pass with the wrong rows, and a `strict=True` xfail — what this file used before —
# has only two states and so cannot distinguish 12 violations from 13. A *new* same-sequence split,
# which is the defect class this file exists to prevent, was therefore invisible. Set equality
# catches a new violation and a silent resolution alike.
#
# **Empty since 2026-08-01, and that is the predicted outcome rather than a check going quiet.**
# The pin said every entry resolves when the re-adjudication's flips reach `final/canonical/`, and
# noted that nothing in this repository writes that file. Both halves came true at once: `final/`
# is now `evgc build-metadata`'s own destination, so R-CONSTRUCT-2 writes the column, and all
# twelve groups resolved together — no group moved into `LEGITIMATE_SAME_SEQUENCE_SPLITS`, because
# the rule flips the *whole* byte-identical group rather than one member of it. The twelve were
# `A09260`, the eight `DD2142xx` groups, `DD214216`+7 siblings, `DD214219`+3, `HW349523`+3 and
# `PE314016`+1; git history at `1ecb937` has the full pin.
#
# `EXPECTED_KNOWN_SPLIT_COUNT` is asserted separately so that moving a group from this pin into the
# legitimate one cannot happen silently: the union assertion alone is satisfied by any partition of
# the same groups, including emptying this set wholesale. It is now a named zero, so the first new
# split fails here rather than appearing as an unpinned key.
KNOWN_SAME_SEQUENCE_SPLITS: frozenset[tuple[str, ...]] = frozenset()

EXPECTED_KNOWN_SPLIT_COUNT = 0

# Byte-identical groups where the ledger's own assertions are partial: it speaks for some members
# and either contradicts, or stays silent about, byte-identical siblings that ship a different
# value. Keyed by the asserted accessions.
#
# The first three are the live D2 defect. `CS406483` additionally carries the *wrong* value — the
# re-adjudication found that pair genuinely engineered (a unique AgeI site), so its active FALSE row
# needs correcting rather than extending to its twin.
#
# `DD214221` was a fourth instance nobody had recorded, and it was invisible to the differential
# formulation this check replaced: an active TRUE assertion whose byte-identical twin `X00595`
# (Sabin 2, shipping FALSE) had no row at all. Same defect shape as D2 with the polarity reversed.
#
# **Two of the four closed on 2026-07-31**, when the re-adjudication's remediation landed with
# R-CONSTRUCT-2, and they closed in the two different ways available:
#
# * `DD214221` — the assertion was **withdrawn**. Appendix B Q4 decides a defective-interfering
#   particle is not engineered, so its TRUE row is retired and the group has no assertion to be
#   partial about. `X00595` needed no row.
# * `CS406483` — the assertion was **completed**. Q2 keeps it engineered, so the FALSE row is
#   superseded by a TRUE one and its byte-identical twin `PU749298` gained the matching row it never
#   had. The group is now spoken for in full.
#
# **`CS406436` and `CS406482` closed on 2026-08-01, and the closure is worth reading twice.** They
# were the live D2 defect in its original form: both carried an active FALSE ledger row while the
# release shipped them TRUE, and the note here said "nothing here can close that — the shipped
# column is the thing that disagrees, and this repository does not write it."
#
# It writes it now. `final/canonical/` is `evgc build-metadata`'s destination, R-CONSTRUCT-2 reads
# the ledger, and both records ship FALSE alongside their byte-identical twins. The defect that
# named this whole file — curation recorded in one place and applied in another — is closed by
# making the two places the same place.
#
# Kept as a named empty set rather than deleted: the next partial adjudication should fail here.
KNOWN_LEDGER_INCOHERENT_GROUPS: frozenset[tuple[str, ...]] = frozenset()


@pytest.fixture(scope="module")
def canonical(repository_root: Path) -> dict[str, dict[str, str]]:
    """One read of the shipped canonical table, keyed by accession."""
    header, rows = read_tsv_gz(repository_root / CANONICAL_METADATA)
    index = {name: position for position, name in enumerate(header)}
    wanted = ("accession", ENGINEERED_COLUMN, "sequence_sha256", "sequence_length_nt")
    return {row[index["accession"]]: {name: row[index[name]] for name in wanted} for row in rows}


@pytest.fixture(scope="module")
def engineered_by_accession(canonical: dict[str, dict[str, str]]) -> dict[str, str]:
    return {accession: row[ENGINEERED_COLUMN] for accession, row in canonical.items()}


@pytest.fixture(scope="module")
def sha256_by_accession(canonical: dict[str, dict[str, str]]) -> dict[str, str]:
    return {accession: row["sequence_sha256"] for accession, row in canonical.items()}


@pytest.fixture(scope="module")
def length_by_accession(canonical: dict[str, dict[str, str]]) -> dict[str, int]:
    return {accession: int(row["sequence_length_nt"]) for accession, row in canonical.items()}


@pytest.fixture(scope="module")
def division_by_accession(repository_root: Path) -> dict[str, str]:
    header, rows = read_tsv_gz(repository_root / SOURCE_RECORDS)
    index = {name: position for position, name in enumerate(header)}
    return {row[index["accession"]]: row[index["division"]] for row in rows}


@pytest.fixture(scope="module")
def active_engineered_ledger_values(repository_root: Path) -> dict[str, str]:
    """Active ledger assertions about `engineered_or_construct`, keyed by accession."""
    with (repository_root / LEDGER).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_MINIMAL))
    return {
        row["accession"]: row["new_value"].strip().upper()
        for row in rows
        if row["field_name"] == ENGINEERED_COLUMN and row["status"] == ACTIVE_STATUS
    }


def group_by_sequence(
    engineered: dict[str, str],
    sha256: dict[str, str],
    division: dict[str, str],
    *,
    restrict_to_divisions: frozenset[str] | None = None,
) -> dict[str, list[tuple[str, str]]]:
    """Bucket accessions by `sequence_sha256`, carrying each one's engineered value.

    `restrict_to_divisions` narrows the population to records whose *source* division is in the
    given set, which is what scopes Invariant A.
    """
    groups: dict[str, list[tuple[str, str]]] = collections.defaultdict(list)
    for accession, value in engineered.items():
        keep = restrict_to_divisions is None or division.get(accession) in restrict_to_divisions
        if not keep:
            continue
        groups[sha256[accession]].append((accession, value))
    return dict(groups)


def disagreeing_groups(
    groups: dict[str, list[tuple[str, str]]],
) -> dict[str, list[tuple[str, str]]]:
    return {
        digest: sorted(members)
        for digest, members in groups.items()
        if len({value for _, value in members}) > 1
    }


def unexplained_true_members(
    groups: dict[str, list[tuple[str, str]]],
) -> frozenset[tuple[str, ...]]:
    """The TRUE members of every group that splits TRUE/FALSE.

    Keyed by accession tuple rather than digest: an accession belongs to exactly one sha256 group,
    so the tuples are disjoint, and a diff of two of these sets names records rather than hashes.

    **No exemption filtering happens here, deliberately.** An earlier version subtracted exempt
    members before building the tuple and dropped the group entirely when the result was empty. That
    reintroduced the F1 defect this file exists to close: with every TRUE member of a group exempt,
    the group became invisible in *both* directions, so a silent resolution inside it produced no
    red. Demonstrated by exempting `DD214217` and then flipping it FALSE — identical offender set,
    suite green. It was masked only by the blanket-patent test, which is scheduled for deletion in
    the same change that populates the allowlist.

    So exemptions do not suppress; they are pinned separately in `LEGITIMATE_SAME_SEQUENCE_SPLITS`
    and the caller asserts against the union. A split always registers; what changes is which pinned
    bucket it belongs to.
    """
    return frozenset(
        tuple(sorted(accession for accession, value in members if value == "TRUE"))
        for members in groups.values()
        if {value for _, value in members} == {"TRUE", "FALSE"}
    )


def accessions_by_sha256(
    engineered: dict[str, str],
    sha256: dict[str, str],
) -> dict[str, list[str]]:
    """Bucket accessions by sequence digest. Split out so callers can build it once.

    The exhaustive ledger control evaluates one plant per member per group; rebuilding this index
    inside the check made that quadratic and took 89 s. Hoisted, the same coverage runs in ~4 s.
    """
    by_digest: dict[str, list[str]] = collections.defaultdict(list)
    for accession in engineered:
        by_digest[sha256[accession]].append(accession)
    return by_digest


def ledger_incoherent_groups(
    engineered: dict[str, str],
    ledger: dict[str, str],
    by_digest: dict[str, list[str]],
) -> dict[str, tuple[tuple[str, ...], tuple[str, ...]]]:
    """Byte-identical groups where the ledger's assertions are partial or self-contradictory.

    Returns digest -> (asserted accessions, silent accessions whose canonical value disagrees).

    This replaces a differential formulation that computed canonical disagreements before and after
    applying the ledger and kept only groups whose digest was *new*. That filter made the check
    blind inside the 12 groups canonical already splits — 280 records, and precisely the
    `DD2142xx`/`A09260`/`PE314016` population the re-adjudication is about. Two demonstrations, both
    of which left the module fully green: asserting TRUE for `ON596331` alone while eight
    byte-identical twins stayed silent, and applying the planned flip to 7 of the 8 TRUE members of
    the `DD214216` group. The second is this repository's own landing sequence executed with one
    member missed — the D2 defect, in the D2 shape, invisible to the check named after it.

    The rule here needs no baseline subtraction: within one byte-identical group, curation must
    either speak for the whole group or agree with what the rest already ships. Two ways to break
    that, both caught:

    - **contradictory** — the ledger asserts more than one distinct value inside the group;
    - **partial** — the ledger asserts one value and a member it is silent about ships a different
      one, so applying the ledger would leave the group inconsistent.
    """
    incoherent: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {}
    for digest, members in by_digest.items():
        asserted = {a: ledger[a] for a in members if a in ledger}
        if not asserted:
            continue
        values = set(asserted.values())
        silent = [a for a in members if a not in ledger]
        contradictory = len(values) > 1
        partial = len(values) == 1 and any(engineered[a] != next(iter(values)) for a in silent)
        if contradictory or partial:
            # `contradictory or ...` short-circuited to True here, so every silent member was
            # reported as disagreeing even when it agreed with one of the asserted values. The bare
            # membership test is already correct for both branches.
            disagreeing = tuple(sorted(a for a in silent if engineered[a] not in values))
            incoherent[digest] = (tuple(sorted(asserted)), disagreeing)
    return incoherent


def flip_one_member_per_group(
    engineered: dict[str, str],
    groups: dict[str, list[tuple[str, str]]],
) -> tuple[dict[str, str], dict[str, str]]:
    """Mutate one member of every supplied group at once, and report which.

    sha256 groups partition the records, so flipping one member of each cannot interfere across
    groups — which is what lets a single call to the real check cover every group at once instead
    of hand-picking one pair to represent them all.
    """
    mutated = dict(engineered)
    flipped: dict[str, str] = {}
    for digest, members in groups.items():
        accession, value = sorted(members)[0]
        mutated[accession] = "FALSE" if value == "TRUE" else "TRUE"
        flipped[digest] = accession
    return mutated, flipped


def test_the_engineered_column_is_a_clean_boolean(engineered_by_accession: dict[str, str]) -> None:
    """A disagreement check is meaningless if the column carries blanks or free text."""
    values = set(engineered_by_accession.values())
    assert values == {"TRUE", "FALSE"}, f"unexpected {ENGINEERED_COLUMN} values: {sorted(values)}"


def test_every_canonical_record_resolves_to_a_source_division(
    engineered_by_accession: dict[str, str],
    division_by_accession: dict[str, str],
) -> None:
    """Invariant A's scoping depends on this join being total.

    `group_by_sequence` uses `division.get(accession)`, which yields `None` for a missing accession
    and silently drops it from the PAT/SYN population. If canonical ever carried a record absent
    from the source records table, Invariant A would stop constraining it without any test
    noticing. Assert the join is total so that failure mode cannot arise quietly.
    """
    unresolved = sorted(a for a in engineered_by_accession if a not in division_by_accession)
    assert unresolved == [], (
        f"{len(unresolved)} canonical accessions have no source-layer division, so Invariant A "
        f"silently excludes them: {unresolved[:10]}"
    )


def test_the_engineered_population_matches_its_pins(
    engineered_by_accession: dict[str, str],
    division_by_accession: dict[str, str],
    length_by_accession: dict[str, int],
) -> None:
    """Drift detector for the counts that moved silently and forced the re-adjudication.

    A change here is not necessarily a defect — the planned rule rewrite is expected to move every
    one of these numbers. It has to be *deliberate*, which means updating the pin and the
    disposition tables in `docs/engineered-full-population-readjudication.md` together.
    """
    true_accessions = {a for a, v in engineered_by_accession.items() if v == "TRUE"}
    assert len(true_accessions) == EXPECTED_TRUE_TOTAL, (
        f"{len(true_accessions)} records ship {ENGINEERED_COLUMN}=TRUE, pinned at "
        f"{EXPECTED_TRUE_TOTAL}"
    )

    long_true = {a for a in true_accessions if length_by_accession[a] >= LONG_SEQUENCE_NT}
    assert len(long_true) == EXPECTED_TRUE_AT_LEAST_3000NT, (
        f"{len(long_true)} records ship TRUE at >={LONG_SEQUENCE_NT} nt, pinned at "
        f"{EXPECTED_TRUE_AT_LEAST_3000NT}. This is the hand-adjudicated population; if it changed, "
        f"the disposition table in the re-adjudication doc is now incomplete."
    )

    for division, expected_total, expected_true in (
        ("PAT", EXPECTED_PAT_IN_CANONICAL, EXPECTED_PAT_TRUE),
        ("SYN", EXPECTED_SYN_IN_CANONICAL, EXPECTED_SYN_TRUE),
    ):
        members = {a for a in engineered_by_accession if division_by_accession.get(a) == division}
        flagged = members & true_accessions
        assert len(members) == expected_total, (
            f"{len(members)} canonical records are division {division}, pinned at {expected_total}"
        )
        assert len(flagged) == expected_true, (
            f"{len(flagged)} of {len(members)} {division} records ship TRUE, pinned at "
            f"{expected_true}"
        )


# `test_the_blanket_patent_flag_is_recorded_as_a_known_defect` was deleted here on 2026-08-01, on
# the instruction it carried from the day it was written: "when the rule rewrite lands this test
# must be deleted along with the pins above, deliberately." It asserted that *every* PAT record
# ships TRUE — the signature of `\bPAT\b` matching as free text inside a 20-field blob — so that
# the column could not be quietly half-corrected. R-CONSTRUCT-2 now writes the column and 485 of
# the 509 patent records ship FALSE, which is the rewrite the test was waiting for rather than the
# partial migration it was guarding against.


def test_invariant_a_scope_membership_is_pinned(
    engineered_by_accession: dict[str, str],
    sha256_by_accession: dict[str, str],
    division_by_accession: dict[str, str],
) -> None:
    """Pin *which* records Invariant A constrains, not merely how many.

    The scoped record count is pinned separately from the constrained-group counts because the two
    fail to different mutations: dropping `SYN` from the division set moves 513 and leaves 178/374
    untouched, while a compensating scope swap moves the digest and leaves all three counts intact.
    """
    scoped = [
        a
        for a in engineered_by_accession
        if division_by_accession.get(a) in DELIBERATE_DEPOSIT_DIVISIONS
    ]
    assert len(scoped) == EXPECTED_SCOPED_RECORDS, (
        f"Invariant A's scope holds {len(scoped)} records, pinned at {EXPECTED_SCOPED_RECORDS}. "
        f"A drop here means a division left {sorted(DELIBERATE_DEPOSIT_DIVISIONS)} without the "
        f"group counts noticing."
    )

    groups = group_by_sequence(
        engineered_by_accession,
        sha256_by_accession,
        division_by_accession,
        restrict_to_divisions=DELIBERATE_DEPOSIT_DIVISIONS,
    )
    constrained = {
        digest: sorted(a for a, _ in members)
        for digest, members in groups.items()
        if len(members) > 1
    }
    payload = "\n".join(
        f"{digest}\t{','.join(members)}" for digest, members in sorted(constrained.items())
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    assert digest == EXPECTED_CONSTRAINED_MEMBERSHIP_SHA256, (
        f"Invariant A's constrained membership digest is {digest}, pinned at "
        f"{EXPECTED_CONSTRAINED_MEMBERSHIP_SHA256}. {len(constrained)} groups / "
        f"{sum(len(m) for m in constrained.values())} records. If the change is intended, replace "
        f"the pin with the value printed here."
    )


def test_same_sequence_patent_and_synthetic_deposits_agree(
    engineered_by_accession: dict[str, str],
    sha256_by_accession: dict[str, str],
    division_by_accession: dict[str, str],
) -> None:
    """Invariant A. Unconditional: no allowlist, no length floor.

    Green today for a reason that is not a curation outcome: all 513 scoped records ship TRUE, so
    uniformity — not consistent adjudication — is what makes this pass. See the module docstring.
    """
    groups = group_by_sequence(
        engineered_by_accession,
        sha256_by_accession,
        division_by_accession,
        restrict_to_divisions=DELIBERATE_DEPOSIT_DIVISIONS,
    )
    constrained = {digest: members for digest, members in groups.items() if len(members) > 1}

    assert len(constrained) == EXPECTED_CONSTRAINED_GROUPS, (
        f"Invariant A now constrains {len(constrained)} sha256 groups, not "
        f"{EXPECTED_CONSTRAINED_GROUPS}. If that is intended, update the pin; if it dropped, the "
        f"invariant may have stopped covering the records it exists to cover."
    )
    assert sum(len(m) for m in constrained.values()) == EXPECTED_CONSTRAINED_RECORDS

    failures = disagreeing_groups(constrained)
    assert failures == {}, (
        "byte-identical patent/synthetic deposits disagree on "
        f"{ENGINEERED_COLUMN}: {failures}. Two deposits of the same bytes are the same genotype; "
        "adjudicate the group, not one member of it."
    )


def test_invariant_a_detects_a_split_in_every_constrained_group(
    engineered_by_accession: dict[str, str],
    sha256_by_accession: dict[str, str],
    division_by_accession: dict[str, str],
) -> None:
    """Falsification control for Invariant A, exhaustive rather than by example.

    An earlier version planted the defect in one hand-picked pair. That let the guard be weakened
    for any *other* group — a two-accession skip inside `disagreeing_groups` — while the control
    still passed. Flipping one member of all 178 groups at once and requiring all 178 to be named
    closes that: a skip targeting any group fails here, and there is no hardcoded accession left to
    raise `KeyError` if a record leaves canonical.
    """
    groups = group_by_sequence(
        engineered_by_accession,
        sha256_by_accession,
        division_by_accession,
        restrict_to_divisions=DELIBERATE_DEPOSIT_DIVISIONS,
    )
    constrained = {digest: members for digest, members in groups.items() if len(members) > 1}
    mutated, flipped = flip_one_member_per_group(engineered_by_accession, constrained)

    detected = disagreeing_groups(
        group_by_sequence(
            mutated,
            sha256_by_accession,
            division_by_accession,
            restrict_to_divisions=DELIBERATE_DEPOSIT_DIVISIONS,
        )
    )
    missed = sorted(flipped[digest] for digest in constrained if digest not in detected)
    assert missed == [], (
        f"Invariant A failed to detect a planted split in {len(missed)} of {len(constrained)} "
        f"constrained groups: {missed[:10]}. The guard does not cover the scope it claims to."
    )


def test_same_sequence_splits_match_the_known_defect_set(
    engineered_by_accession: dict[str, str],
    sha256_by_accession: dict[str, str],
    division_by_accession: dict[str, str],
) -> None:
    """Invariant B. The outstanding split set must be exactly what is pinned.

    Both directions are failures worth a red. A group appearing means a *new* same-sequence split —
    the defect class this file exists to prevent. A group disappearing means the rebuild landed, or
    something silently changed a value, and the pin plus the disposition tables need updating
    together.
    """
    overlap = KNOWN_SAME_SEQUENCE_SPLITS & frozenset(LEGITIMATE_SAME_SEQUENCE_SPLITS)
    assert overlap == frozenset(), (
        f"a group is pinned as both a known defect and a legitimate split: {sorted(overlap)}. "
        f"It is one or the other."
    )
    assert len(KNOWN_SAME_SEQUENCE_SPLITS) == EXPECTED_KNOWN_SPLIT_COUNT, (
        f"{len(KNOWN_SAME_SEQUENCE_SPLITS)} groups are pinned as known defects, expected "
        f"{EXPECTED_KNOWN_SPLIT_COUNT}. Asserted separately from the union below because the union "
        f"is satisfied by *any* partition of the same groups — including moving every known defect "
        f"into the legitimate allowlist, which would silently retire the whole invariant."
    )

    groups = group_by_sequence(engineered_by_accession, sha256_by_accession, division_by_accession)
    offenders = unexplained_true_members(groups)
    expected = KNOWN_SAME_SEQUENCE_SPLITS | frozenset(LEGITIMATE_SAME_SEQUENCE_SPLITS)

    appeared = sorted(offenders - expected)
    resolved = sorted(expected - offenders)
    assert offenders == expected, (
        f"the same-sequence split set moved. NEW (a TRUE now sits beside a byte-identical FALSE "
        f"and is in neither pinned bucket): {appeared}. RESOLVED (pinned but no longer splitting): "
        f"{resolved}. A new group is a defect; a resolved group means the pin, "
        f"LEGITIMATE_SAME_SEQUENCE_SPLITS and the re-adjudication doc need updating together. "
        f"Moving a group from the known-defect pin to the legitimate one is how a reviewed "
        f"exemption lands — it must never simply disappear from both, and the count assertion "
        f"above is what makes the move visible."
    )


def test_invariant_b_detects_a_new_split_in_every_agreeing_group(
    engineered_by_accession: dict[str, str],
    sha256_by_accession: dict[str, str],
    division_by_accession: dict[str, str],
) -> None:
    """Falsification control for Invariant B, over every group it could possibly protect.

    This is the check the previous `strict=True` xfail could not perform. An xfail is binary: it
    fails while any violation exists, so a thirteenth one is indistinguishable from the twelve
    already there. Demonstrated at the time with a count-neutral mutation that left the suite fully
    green. Here every currently-agreeing multi-member group is split at once and each must surface.
    """
    groups = group_by_sequence(engineered_by_accession, sha256_by_accession, division_by_accession)
    multi = {digest: members for digest, members in groups.items() if len(members) > 1}
    assert len(multi) == EXPECTED_MULTI_MEMBER_GROUPS, (
        f"{len(multi)} multi-member sha256 groups, pinned at {EXPECTED_MULTI_MEMBER_GROUPS}"
    )

    agreeing = {
        digest: members
        for digest, members in multi.items()
        if len({value for _, value in members}) == 1
    }
    assert len(agreeing) == EXPECTED_AGREEING_MULTI_MEMBER_GROUPS, (
        f"{len(agreeing)} multi-member groups currently agree, pinned at "
        f"{EXPECTED_AGREEING_MULTI_MEMBER_GROUPS}"
    )

    mutated, flipped = flip_one_member_per_group(engineered_by_accession, agreeing)
    offenders = unexplained_true_members(
        group_by_sequence(mutated, sha256_by_accession, division_by_accession)
    )
    flagged = {accession for group in offenders for accession in group}

    missed = sorted(
        digest
        for digest, members in agreeing.items()
        if not any(accession in flagged for accession, _ in members)
    )
    assert missed == [], (
        f"Invariant B failed to detect a planted split in {len(missed)} of {len(agreeing)} "
        f"agreeing groups: {[flipped[d] for d in missed[:10]]}. A new same-sequence split would "
        f"ship unnoticed."
    )


def test_every_engineered_ledger_subject_is_in_canonical(
    engineered_by_accession: dict[str, str],
    active_engineered_ledger_values: dict[str, str],
) -> None:
    """The mirror of the source-division join check, on the ledger side.

    `ledger_incoherent_groups` indexes groups from canonical, so an active assertion about an
    accession *absent* from canonical is silently skipped — the same `.get()`-shaped hole that
    `test_every_canonical_record_resolves_to_a_source_division` exists to prevent in the other
    direction. It matters because the ledger already carries 176 active rows for accessions outside
    canonical (membership exclusions, carve exclusions, serotype confirmations), 10 of whose
    subjects are byte-identical to records that *are* in canonical.

    Today no `engineered_or_construct` row is in that state, and this pins it. Q5's planned
    carve-exclusion of `FV537075`–`FV537077` moves records out of canonical, so this is the
    assertion that will fire if an engineered assertion is ever left pointing at one of them.
    """
    orphaned = sorted(
        a for a in active_engineered_ledger_values if a not in engineered_by_accession
    )
    assert orphaned == [], (
        f"{len(orphaned)} active {ENGINEERED_COLUMN} ledger rows name accessions absent from "
        f"canonical, so the ledger-coherence check silently ignores them: {orphaned[:10]}. Either "
        f"the row is stale, or the record left canonical and its assertion needs retiring with it."
    )


def test_the_ledger_does_not_split_a_byte_identical_group(
    engineered_by_accession: dict[str, str],
    sha256_by_accession: dict[str, str],
    active_engineered_ledger_values: dict[str, str],
) -> None:
    """Curation must not assert a value for part of a byte-identical group.

    This is the only check here with real detection power over work done *today*. It reads
    `registry/decisions.tsv`, which this repository writes, rather than `final/canonical/`, which it
    does not — `git log -- final/canonical` has three commits, all deliberate release refreshes
    (`82f2966` 2.1.5, `edbacc6` 2.3.0, `3e3a0c3` 2.4.1). This said "exactly one commit, the initial
    release" until 2026-07-30, which was true when written and stale for two refreshes after; the
    module docstring above had the correct count throughout. The argument is unaffected — three
    deliberate refreshes still means a canonical-only check lags a curation mistake made today.

    Compares group *content*, not a before/after digest diff. See `ledger_incoherent_groups` for why
    the differential version was blind across 280 records, including the population this whole
    re-adjudication concerns.
    """
    incoherent = ledger_incoherent_groups(
        engineered_by_accession,
        active_engineered_ledger_values,
        accessions_by_sha256(engineered_by_accession, sha256_by_accession),
    )
    found = frozenset(asserted for asserted, _ in incoherent.values())

    appeared = sorted(found - KNOWN_LEDGER_INCOHERENT_GROUPS)
    resolved = sorted(KNOWN_LEDGER_INCOHERENT_GROUPS - found)
    detail = {
        ",".join(asserted): list(silent)
        for asserted, silent in incoherent.values()
        if asserted in set(appeared)
    }
    assert found == KNOWN_LEDGER_INCOHERENT_GROUPS, (
        f"the set of byte-identical groups the ledger speaks for only partially moved. NEW: "
        f"{appeared} (silent-but-disagreeing siblings: {detail}). RESOLVED: {resolved}. A new "
        f"entry means a decision was recorded for some members of a byte-identical group and not "
        f"the rest — the D2 defect, repeated. Adjudicate the group, not one member of it."
    )


@pytest.mark.slow
def test_the_ledger_split_check_detects_a_partial_assertion_in_every_group(
    engineered_by_accession: dict[str, str],
    sha256_by_accession: dict[str, str],
    active_engineered_ledger_values: dict[str, str],
) -> None:
    """Falsification control for the ledger check, over **every** multi-member group.

    Marked slow on 2026-07-30 — on cost, with the population left alone. It plants one assertion per
    member per group across 1,625 groups, which is 10.5 s and was over half the fast tier by itself.
    The alternative considered was sampling the groups, and that was rejected: this control's whole
    argument is that its population is *not* drawn from where the guard already works, so thinning
    it would trade away the property it exists to establish for seconds. CI runs both tiers on every
    push, so nothing is lost there; a local `pytest` no longer pays for it. The guard it falsifies,
    `test_the_ledger_does_not_split_a_byte_identical_group`, stays in the fast tier — the live check
    runs on every invocation, the exhaustive proof that it bites runs with the corpus.

    Deliberately not restricted to currently-agreeing groups. An earlier version was, and that is
    how the differential formulation's blind spot survived review: a control whose population is
    drawn from the region where the guard already works cannot falsify the guard's coverage. The
    groups canonical already splits are exactly where the old check saw nothing, so they are exactly
    what this must cover.

    **Every silent member is used as the disagreeing one, not just the first.** Widening the
    population was not enough: an earlier version always planted the opposite of
    `engineered[members[1]]`, and `members[1]` is always the alphabetically-first silent member, so
    a guard inspecting only one silent member was indistinguishable from one inspecting all.
    Verified by sabotage: restricting `partial` to `sorted(silent)[:1]` left the module green.

    **The contradictory branch gets its own plant.** The partial plant pops every sibling row, which
    forces `len(values) == 1` and so can never reach that branch; disabling `contradictory`
    entirely was invisible to the suite.
    """
    by_digest = accessions_by_sha256(engineered_by_accession, sha256_by_accession)
    multi = {d: sorted(m) for d, m in by_digest.items() if len(m) > 1}
    assert len(multi) == EXPECTED_MULTI_MEMBER_GROUPS

    missed_partial: list[str] = []
    missed_contradictory: list[str] = []
    for digest, members in multi.items():
        # PARTIAL: for each member in turn, assert the opposite of what *that* member ships and
        # leave the rest silent. Iterating over every member means a guard that only ever looks at
        # one silent sibling fails here.
        for disagreeing_with in members:
            planted = dict(active_engineered_ledger_values)
            for other in members:
                planted.pop(other, None)
            target = next(m for m in members if m != disagreeing_with)
            planted[target] = (
                "FALSE" if engineered_by_accession[disagreeing_with] == "TRUE" else "TRUE"
            )
            if digest not in ledger_incoherent_groups(engineered_by_accession, planted, by_digest):
                missed_partial.append(f"{target} vs silent {disagreeing_with} ({digest[:12]})")

        # CONTRADICTORY: two members asserted with opposite values. Unreachable by the plant above,
        # because that one leaves exactly one asserted value in the group.
        planted = dict(active_engineered_ledger_values)
        planted[members[0]] = "TRUE"
        planted[members[1]] = "FALSE"
        if digest not in ledger_incoherent_groups(engineered_by_accession, planted, by_digest):
            missed_contradictory.append(f"{members[0]}/{members[1]} ({digest[:12]})")

    assert missed_partial == [], (
        f"the ledger check missed a planted *partial* assertion in {len(missed_partial)} cases "
        f"across {len(multi)} byte-identical groups: {missed_partial[:10]}. Those groups are "
        f"unguarded against the D2 defect."
    )
    assert missed_contradictory == [], (
        f"the ledger check missed a planted *contradictory* pair in "
        f"{len(missed_contradictory)} of {len(multi)} byte-identical groups: "
        f"{missed_contradictory[:10]}. Two active rows asserting opposite values about the same "
        f"genotype would ship unnoticed."
    )
