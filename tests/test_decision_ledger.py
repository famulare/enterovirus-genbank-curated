"""The committed ledger must be internally coherent, and account for every difference it declares.

`registry/decisions.tsv` is the authority for human curation.

**Four tests retired on 2026-08-01**, when `final/` became this pipeline's own destination and the
2.4.1 audit views it overwrote were deleted: `test_no_shipped_decision_was_lost`,
`test_every_addition_is_an_approved_one`,
`test_decision_type_counts_match_except_the_approved_additions` and
`test_ledger_reproduces_every_shipped_column_not_just_the_key` all read
`final/audit/manual_decisions.tsv.gz`, the release's synthesized copy of the same assertions.

That was the migration gate — it established, once, that the resync dropped nothing and that every
ledger-only row was an approved addition. It cannot be re-established from this tree, and the
artifact is not carried: it is recoverable from git history (last present at `1ecb937`) if the
reconciliation ever needs re-running. The allowlists it validated — `LEDGER_ONLY_ADDITIONS`,
`SUPERSEDED_CARRY_FORWARD_ADDITIONS`, the counts below — are still checked against the ledger
itself by the tests that remain.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import re
from collections import Counter
from pathlib import Path

import pytest

from enterovirus_genbank_curated.contracts import DecisionContract, validate_decision_ledger

csv.field_size_limit(10**9)

LEDGER = "registry/decisions.tsv"

# Every difference from the 2,912 shipped decisions of release 2.4.1, enumerated. A test that
# merely counted rows would pass with the wrong rows.
#
# Re-pinned from the 2,800 of release 2.3.0 on 2026-07-30, when the ledger was resynced a second
# time (release 2.1.5's original resync shipped 2,753). The resync is exact in the direction that
# matters: zero shipped assertions are absent from the ledger. The ledger-only rows are these three
# enumerated sets and nothing else.
D2_ADDITIONS = {
    ("CS406436", "engineered_or_construct", "FALSE"),
    ("CS406482", "engineered_or_construct", "FALSE"),
    ("CS406483", "engineered_or_construct", "FALSE"),
}

# Assertions the resync would otherwise have deleted: the curator revised AB180070-73 from iVDPV to
# cVDPV in the same registry, and because `decision_id` hashes `new_value`, a regeneration mints new
# ids and leaves the old rows with no source to be re-emitted from. `SUPERSEDED_CARRY_FORWARD` in
# the migration re-adds them as `superseded` so the reversal stays legible instead of vanishing.
SUPERSEDED_CARRY_FORWARD_ADDITIONS = {
    (accession, "classification", "iVDPV")
    for accession in ("AB180070", "AB180071", "AB180072", "AB180073")
} | {
    # JC013129: the 2.4.1 same-sequence-coherence fix reclassified this record (wild, human),
    # overturning both fields' prior values. Same carry-forward mechanism, added at the 2.4.1
    # resync. NOT a third field for engineered_or_construct=TRUE: the current registry no longer
    # asserts that field at all (rather than asserting a contradicting value), so there is no
    # active successor to carry it forward against -- see scripts/migrate_legacy_registries.py's
    # SUPERSEDED_CARRY_FORWARD comment for why that is a legitimate, harmless gap rather than a
    # silent loss (the shipped value is unchanged).
    ("JC013129", "classification", "engineered/lab"),
    ("JC013129", "origin_class", "non-human"),
}
# The two rows landed on 2026-07-31 when `docs/engineered-full-population-readjudication.md`'s
# remediation was applied alongside R-CONSTRUCT-2. CS406483's TRUE replaces its own superseded FALSE
# (`decision_id` hashes `new_value`, so a corrected value is a new row); PU749298's is the byte-
# identical twin, which the report found had no row at all. Both trace to the curator's Q2 answer.
ENGINEERED_READJUDICATION_ADDITIONS = {
    ("CS406483", "engineered_or_construct", "TRUE"),
    ("PU749298", "engineered_or_construct", "TRUE"),
}

# The CAVA cold-adaptation pair, decided 2026-07-31. Appendix B of the same re-adjudication left
# these two open in either direction, and the curator resolved them FALSE on the precedent already
# set inside patent WO2006042156: a parental deposit is FALSE (CS406436, CS406482) and only the
# constructed product is TRUE (CS406483). LY501105/LZ216100 are the CAVA patent's parental controls
# on that reading and LY501107/LZ216102 its cold-adapted products.
#
# These are the rows R-CONSTRUCT-2 was declining, so `UNRESOLVED_ENGINEERED_ROWS` goes to zero with
# them.
CAVA_PARENTAL_ADDITIONS = {
    ("LY501105", "engineered_or_construct", "FALSE"),
    ("LZ216100", "engineered_or_construct", "FALSE"),
}

# Three rows landed 2026-07-31 to repair the only three active assertions whose value was outside
# `poliovirus_classification`'s controlled vocabulary, which `derive.classification` was therefore
# declining rather than shipping: `CHAT` (the Koprowski strain name, not a tier), a bare
# `engineered` (the vocabulary has only `engineered/lab`), and `iVPDV` (a transposition of `iVDPV`).
# The release masked all three by projecting a reconciled field instead of the ledger.
#
# Each is a *repair*, not a reversal: the verdict the curator recorded is carried forward and only
# the token changes. They are nonetheless `superseded` rather than `retired`, because a retired row
# whose value disagrees with its active successor is what
# `test_retired_rows_agree_with_the_decision_that_governs_them` calls a buried conflict — the same
# reasoning that put CS406483's reversal under `superseded`.
VOCABULARY_REPAIR_ADDITIONS = {
    ("AJ416942", "classification", "vaccine"),
    ("DQ205099", "classification", "engineered/lab"),
    ("FJ517648", "classification", "iVDPV"),
}

LEDGER_ONLY_ADDITIONS = (
    D2_ADDITIONS
    | SUPERSEDED_CARRY_FORWARD_ADDITIONS
    | ENGINEERED_READJUDICATION_ADDITIONS
    | CAVA_PARENTAL_ADDITIONS
    | VOCABULARY_REPAIR_ADDITIONS
)

# 115 rows landed 2026-07-31, the same day and under the same `source_artifact` as the vocabulary
# repairs and the CAVA parental pair above but a different act: not a repair of a malformed value
# and not an engineered_or_construct call, a curation decision closing a classification gap traced
# by reading the upstream working tree. Not enumerated as 115 literal tuples, for the same reason
# the VDPV_SOURCE allowlist below is not: identified by `source_artifact`, excluding the 3
# vocabulary-repair and 2 CAVA-parental subjects that share it, and pinned by count, value
# distribution, and agreement with the shipped column — a fabricated or altered row fails against
# `final/`, not against a list this file could also have been edited to accept.
#
# 95 are the cVDPV epidemiological override: two published studies whose circulation claim lives in
# the paper, not in any deposit's own text — Cameroon (PMID 25542478, 27 records) and European
# wastewater 2024 (PMID 39850005 on 20 of 68). 20 are strain-identity/provenance decisions
# divergence alone cannot make: 12 `Sabin` (seed-strain deposits, including this pipeline's own
# three canonical references AY184219/220/221), 5 `vaccine` (the documented Cox/Lederle/CHAT family
# map), 3 `engineered/lab` (patent JP 2009538603-A). See `docs/classification-migration-gap.md`.
#
# 28 more landed the same day, same `source_artifact`, closing the largest remaining discrepancy
# block (`declined_too_little_sequence`) the same way: 24 `reference_or_lab_text` records traced by
# the upstream working tree to strain-identity/patent evidence too short to ever reach a
# divergence measurement (12 `Sabin`, 10 `engineered/lab`, 1 `recombinant/lab`, 1 `reference/lab`),
# and 4 more `group_A_text_owned` `cVDPV` records. Folded into the same population rather than a
# second one: same act (a curation decision closing a text-derived classification gap), same source,
# same day.
CVDPV_AND_STRAIN_IDENTITY_SOURCE = "curator_adjudication_2026-07-31"
EXPECTED_CVDPV_AND_STRAIN_IDENTITY_ROWS = 115 + 28
# The other two populations sharing `CVDPV_AND_STRAIN_IDENTITY_SOURCE`, so every filter against it
# excludes both rather than trusting each call site to remember both exclusions separately.
NON_CVDPV_CURATOR_ADJUDICATION_2026_07_31_SUBJECTS = {
    subject for subject, _, _ in VOCABULARY_REPAIR_ADDITIONS
} | {subject for subject, _, _ in CAVA_PARENTAL_ADDITIONS}
EXPECTED_CVDPV_AND_STRAIN_IDENTITY_VALUES = {
    "cVDPV": 95 + 4,
    "Sabin": 12 + 12,
    "vaccine": 5,
    "engineered/lab": 3 + 10,
    "recombinant/lab": 1,
    "reference/lab": 1,
}
# Two of the 143 stopped being active on 2026-11-17, when the defective-interfering ruling
# preferred the particle type over the lineage tier. They stay in the count and the value
# distribution — the rows are still there and still say `Sabin` — but the agreement check below
# reads them the other way round: a superseded row that still matched the shipped column would mean
# the supersession never reached the data.
CVDPV_AND_STRAIN_IDENTITY_SUPERSEDED = {
    "M29182": "defective-interfering particle",
    "M29183": "defective-interfering particle",
    # Release 5.5.0 (Mike A3 sign-off): non-VP1 5'UTR of Jamaica 2005 EV55-05 whose same-isolate
    # complete VP1 `EU004574.1` measures 0.332% Sabin-like.
    "EU004575": "Sabin-like",
}

# The locked VDPV/wild reconciliation allowlist, migrated 2026-07-30 by
# `scripts/migrate_vdpv_reconciliation.py`. These are not enumerated as 243 literal tuples; they are
# identified by `source_artifact` and then pinned three ways — count, value distribution, and
# agreement with the shipped canonical column. Deriving the *membership* from the ledger would be
# self-certifying on its own, which is why the third pin is the load-bearing one: every row has to
# match what the release already ships, so a fabricated or altered row fails against `final/` rather
# than against a list this file could also have been edited to accept.
VDPV_SOURCE = "vdpv_wild_reconciliation.csv"
EXPECTED_VDPV_ROWS = 243
EXPECTED_VDPV_VALUES = {"wild": 237, "VDPV": 6}
CANONICAL_METADATA = "final/canonical/sequence_metadata.tsv.gz"

# 162 rows were retired on 2026-07-30 because a *rule* now derives their value, not because another
# decision replaced them. That is a second meaning for `retired` and the reason the invariant below
# had to be split.
#
# 11 more on 2026-08-14, under the same reasoning and after a per-group review of all 534
# `applied_unchanged` decisions: bare `serotype` assertions on records whose organism name states
# the serotype outright (`AJ699401`, `EU598475`, `A37539`, `A37564`, `DI499171`-`176`, `JC013129`).
# R-TYPE-2 reaches all 11 with the whole ledger withheld.
#
# **Only** those 11, and the reason the other 523 stay is the interesting half. 500 are
# `poliovirus_classification` made redundant by R-CLASS-2 — a rule rewritten six times in three
# weeks, so a decision agreeing with it today agrees with something still moving. The rest became
# redundant within the last week, through branches added in this release. The branch that retires
# these 11 is R-TYPE-2's oldest and most stable, measured at 220 of 223 organism names mapping to
# exactly one type, and it cannot change without failing `tests/test_typing.py`.
#
# `applied_unchanged` is also a health metric worth keeping non-zero: a rising count means the rules
# are absorbing curation, which is the direction of travel. Driving it to zero each release deletes
# the signal. Curator ruling, 2026-08-14.
RULE_REDUNDANT_RETIREMENTS = 162 + 11

# A third meaning for `retired`, landed 2026-07-31: an adjudication overturned the assertion. Four
# rows, all `engineered_or_construct` TRUEs — `AJ512791`/`AJ512792` (Appendix B Q8, a wild PV1
# contaminant is not engineered) and `DD214215`/`DD214221` (Q4, a defective-interfering particle is
# not engineered). Unlike the 162 these have no successor and no rule deriving the same value: the
# value itself is now different, which is why they are counted apart.
ADJUDICATION_RETIREMENTS = 4

# Two rows added the same day, and one status move: CS406483's FALSE becomes `superseded` by the
# TRUE that replaces it, so `active` gains 2 and loses 1.
ENGINEERED_READJUDICATION_NET_ACTIVE = len(ENGINEERED_READJUDICATION_ADDITIONS) - 1
# The vocabulary repairs are net-zero on `active`: each new row replaces one it supersedes, so the
# three arrive and three leave. Stated as an explicit zero rather than omitted, because "this
# addition does not move the active count" is the claim being made.
VOCABULARY_REPAIR_NET_ACTIVE = len(VOCABULARY_REPAIR_ADDITIONS) - len(VOCABULARY_REPAIR_ADDITIONS)
# Every record the build still declines a partition for, filled from the upstream release's own
# `virus_group` (2026-08-01). Not a curator adjudication and not a migrated registry, so it carries
# its own `source_artifact` rather than borrowing either vocabulary.
UPSTREAM_PARTITION_SOURCE = "upstream_partition_projection_2026-08-01"
EXPECTED_UPSTREAM_PARTITION_ROWS = 1379

# The six the upstream projection could not reach, because upstream has no row for them either:
# `A08076` and `HW505760`/`61`/`72`/`73`/`74`, patent deposits of 70-100 nt — far below the 50
# compared codons R-MEMBERSHIP-AA-1's capsid-AA band needs, so every predicate declines. The
# sequence settles it: `A08076` is 99.0% identical over its full length to the Sabin 1 reference
# `AY184219.1`, and the five `HW*` fragments align at position 469 of the Sabin 3 reference
# `AY184221.1` at 85.7-100% (`HW505772` is an exact substring). Their own definitions say so too —
# "DNA sequence type PV1" and JP patent "INACTIVATED POLIOVACCINE".
#
# Separate `source_artifact` from the projection above because the basis is different in kind:
# that one adopts another release's assignment, this one measures the deposited sequence.
SHORT_PATENT_MEMBERSHIP_SOURCE = "short_patent_deposit_sequence_membership_2026-08-01"
EXPECTED_SHORT_PATENT_MEMBERSHIP_ROWS = 6

# Release 4.1.0's whole content: thirteen accession-level `poliovirus_classification` adjudications
# (2026-08-01). Eleven change the value the divergence band reaches, and two — `AF065158` and
# `AB467472` — assert the value it already reaches. Two of the eleven supersede an active `wild` row
# on the same record (`CS406483`, `PU749298`), which is why `active` gains 13 and loses 2 while
# `superseded` gains 2.
#
# Those two confirmations were themselves wrong, and the 2026-08-16 review below overturns both.
# What they confirmed was a `compare_vp1` artefact: each record carries a 6 nt in-frame deletion in
# the VP1 BC loop, the ungapped comparison fitted its diagonal to the sequence downstream of the
# deletion, and the ~300 nt upstream then read at the unrelated-sequence rate and averaged in to
# 26%. Both sit at 0.33% and 0.66% from Sabin 1 in the alignment. This is why the comment that used
# to stand here — that recording them made the wild call "a decision rather than an accident" — has
# been removed rather than reworded: confirming a band value is only worth doing when the band value
# was independently checked, and here the check was the thing that was missing.
POLIO_CLASSIFICATION_SOURCE = "curator_adjudication_2026-08-01"
EXPECTED_POLIO_CLASSIFICATION_ROWS = 13
EXPECTED_POLIO_CLASSIFICATION_VALUES = {
    "VDPV": 1,
    "iVDPV": 4,
    "engineered/lab": 2,
    "chimera": 4,
    "wild": 2,
}
POLIO_CLASSIFICATION_SUPERSEDES = 2
# Of the thirteen, the two the 2026-08-16 review overturned. They are still 4.1.0 rows and still
# have to be accounted for by `test_the_4_1_0_classification_adjudications_reach_the_shipped_column`
# — the check is now that the shipped column follows whichever row is *active*, which is the
# property that check was always trying to assert.
POLIO_CLASSIFICATION_OVERTURNED = {"AF065158": "VDPV", "AB467472": "Sabin-like"}

# The `origin_unknown` curation of 2026-05-28, projected on 2026-08-14: 115 accessions were reviewed
# and 110 are asserted here, as 74 `origin_class` rows and 99 `sampling_frame` ones.
#
# Three filters cut 115 x 2 down to 173, and each is a rule about what a ledger row is for:
#
#   − 5 accessions   the four `classical_reference` records and `M37321` carry per-record
#                    dispositions rather than a group rule, and every one of them already holds
#                    active rows; `M37321`'s own recommendation is `unknown / unknown`, which is
#                    not an assertion
#   − 11 rows        `DI499146`/`147`/`171`-`176`, `FV537074`, `FW503126`, `HZ037987` already hold
#                    an active `sampling_frame`, asserting `vaccine/reference` where this pass says
#                    `engineered/lab`. A later human decision supersedes an earlier codex layer —
#                    the constraint the `M37321` date exchange established
#   − 36 rows        the patent-division records take `origin_class` from R-ORIGIN-2's GenBank
#                    division branch instead. A generic reason belongs in a rule, and 36
#                    accession-level rows asserting what `division == PAT` already entails would be
#                    redundant curation the day they landed
#
# What is left is the part no rule can reach: the paper's word for the 62-record Rico-Hesse/Kew wild
# PV1 panel, whose 150 nt deposits carry neither `/host` nor `/isolation_source`, and the
# `engineered/lab` frame for laboratory and patent deposits — a statement about what a record is
# *not*, which no rule in this pipeline asserts from an absence.
EXPECTED_ORIGIN_UNKNOWN_ROWS = 173

# Release 5.0.0's own correctness pass, 2026-08-14. Fourteen rows, three kinds:
#   3  `carve_exclusion` on `FV537075`/`76`/`77` — laboratory conversions of the Mahoney parental
#      sequence, out of the canonical carve on the same footing as `AH004344`
#   5  `serotype` relabels where the organism name and the capsid sequence disagree and the
#      sequence wins (`OR208596`, `AY830709`, `HM537010`, `MG212473`, `AY297766`)
#   6  `engineered_or_construct = TRUE` on the six R-CONSTRUCT-2's two structural tests cannot
#      reach (`M14761`, `S61236`, `S65446`/`447`/`449`/`450`), ratified 2026-08-12
#   1  the seventh of that same class, `DQ205099`, ruled 2026-08-16. It was missed by the batch
#      because its engineered verdict already sat in the ledger under `classification`, so nothing
#      surfaced it as a disagreement — see `tests/test_legacy_registry.py`.
EXPECTED_RELEASE_5_ROWS = 3 + 5 + 6 + 1
RELEASE_5_ADJUDICATION_SOURCE = "curator_adjudication_2026-08-14"
DQ205099_ADJUDICATION_SOURCE = "curator_adjudication_2026-08-16"

# The 5.0.0 review of `wild` records with low synonymous capsid distance, 2026-08-16. Eighteen new
# rows, all `classification`, and five status changes on rows that already existed. It carries its
# own `source_artifact` rather than joining `curator_adjudication_2026-08-16` because the basis is
# different in kind — that one reads a record's own annotation, this one measures the deposited
# sequence against Sabin in `final/alignments/` and against the record's own submission batch.
#
# Fifteen `Sabin-like`, two `VDPV`, two `wild`:
#
#   14  the records `R-CLASS-2`'s reference-title fallback called `wild` from a paper title, or
#       declined for want of a measurable window — the eleven Dahourou/Crainic India VP1-2A
#       deposits `AJ248491`-`AJ248501`, their two PV3 batch-mates `AJ248525`/`AJ248538`, and
#       `AB111812` from the Turkish series. Each is 0-2/150 nt from its Sabin reference while its
#       own batch-mates, same lab and same window, sit at 24-45/150.
#    2  `AF065158` -> `VDPV` and `AB467472` -> `Sabin-like`, overturning the two 4.1.0 confirmations
#       above. Each supersedes the active `wild` row it replaces, so `active` is unmoved by the pair
#       and `superseded` gains 2.
#    1  `AY320423` -> `VDPV`, filling a cell `R-CLASS-2` declines because its homogeneity guard
#       refuses the window — a decline being filled, not a value being corrected.
#    1  `JC013131` -> `wild`, exact MEF1 and byte-identical to `DI499174`, which already shipped
#       `wild` while this twin shipped nothing.
#    1  `HC025129` -> `wild`, found by the coherence invariant this review also added rather than by
#       reading records: it is the tenth deposit of the Mahoney genome, nine of whose twins already
#       carried an active `wild` decision, and the divergence band called it `Sabin-like` at 0.993%
#       because the named-wild-reference guard reads `/strain` and `/isolate` and this deposit
#       carries neither. 2.4.1 shipped `wild` here, so this restores rather than changes.
#
# Plus two retirements that add no row: `JC013131` and `DI499174` held `origin_class = human`
# against `R-ORIGIN-2`'s own PAT branch and the vocabulary's own definition of `non-human`. Retired
# rather than superseded because nothing replaces them — the rule reaches the value unaided, which
# is the same reasoning as the 162 rows retired 2026-07-30.
LOW_SYNONYMOUS_REVIEW_SOURCE = "low_synonymous_capsid_review_2026-08-16"
LOW_SYNONYMOUS_REVIEW_ADDITIONS = 19
LOW_SYNONYMOUS_REVIEW_SUPERSEDES = 2
LOW_SYNONYMOUS_REVIEW_PAT_ORIGIN_RETIREMENTS = 2
LOW_SYNONYMOUS_REVIEW_NET_ACTIVE = (
    LOW_SYNONYMOUS_REVIEW_ADDITIONS
    - LOW_SYNONYMOUS_REVIEW_SUPERSEDES
    - LOW_SYNONYMOUS_REVIEW_PAT_ORIGIN_RETIREMENTS
)

# The curator ruling of 2026-07-30 on the Kuge/Saito/Nomoto defective-interfering series
# (PMID:3031313) had two halves: `engineered_or_construct = FALSE`, because a DI genome arises from
# polymerase error during high-MOI passage rather than being assembled, and a positive tag saying
# what the record *is*. Only the first half ever landed. The vocabulary has carried
# `defective-interfering particle` since the ruling and nothing in the release used it.
#
# All fourteen records of the DI series take the tag as a `classification` row. Where the tag lands:
#  10  the ten PMID:3031313 records outside `M30213`/`M30219` landed in 5.1.0. The column was
#      blank there and the tag only filled it.
#   2  `M29182`/`M29183` (PMID:3007445) held an *active* `classification = Sabin` row from the
#      2026-07-31 sweep, one day after the ruling. Read closely, that reason argues the record is a
#      lab-passaged deletion variant rather than a field isolate; it rules out wild and VDPV and
#      never chooses between the lineage tier and the particle type. Both deposits are verbatim
#      substrings of Sabin 1 `AY184219` with zero differences, so `Sabin` restates what any consumer
#      can measure while the particle type is recoverable only from the deposit's text. Curator
#      ruling of 2026-11-17: supersede, and tag. 5.2.0 declares this as a transition in
#      `oracle/parity.py`, because it moves a value a consumer already read.
#   2  `M30213`/`M30219` were held outside the poliovirus partition by an active
#      `membership_confirmation_not_polio` row, because their `organism_name` reads `Enterovirus C`
#      where the other ten PMID:3031313 records read `Human poliovirus sp.`. Since 3.2.0 a curated
#      `classification` entails poliovirus membership, so the tag could not land without first
#      withdrawing the membership row. Curator ruling of 2026-11-17: they are poliovirus, on the
#      deposit's own definition line and its membership of the same submission.
#
# The last pair is eight rows and two supersessions rather than two rows:
#   2  `membership_confirmation_polio` / `is_poliovirus = TRUE`, superseding the two
#      `membership_confirmation_not_polio` rows.
#   2  `classification = defective-interfering particle`.
#   4  `origin_class = non-human` and `sampling_frame = engineered/lab`. These are not new
#      curation. The ten batch-mates already carry both from `origin_unknown_curation.csv`, and
#      2.4.1 shipped both values for these two. They were left out of the 2026-05-28 origin review
#      because they sat outside the partition, so the ledger migration never carried the cells.
#      Written under this source, not `origin_unknown_curation.csv`, so the provenance reads as one
#      curation pass and that file stays exactly as the migration produced it.
DEFECTIVE_INTERFERING_SOURCE = "defective_interfering_curation_2026-11-17"
DEFECTIVE_INTERFERING_PARTICLE_TYPE_SUPERSEDES = 2
DEFECTIVE_INTERFERING_MEMBERSHIP_SUPERSEDES = 2
DEFECTIVE_INTERFERING_SUPERSEDES = (
    DEFECTIVE_INTERFERING_PARTICLE_TYPE_SUPERSEDES + DEFECTIVE_INTERFERING_MEMBERSHIP_SUPERSEDES
)
DEFECTIVE_INTERFERING_ADDITIONS = (
    10  # 5.1.0
    + 2  # M29182/M29183, replacing their Sabin rows
    + 8  # M30213/M30219: membership, classification, origin_class, sampling_frame, two each
)
DEFECTIVE_INTERFERING_NET_ACTIVE = (
    DEFECTIVE_INTERFERING_ADDITIONS - DEFECTIVE_INTERFERING_SUPERSEDES
)

# Fourteen placeholder `confirmed_serotype = unknown` rows retired on 2026-11-20 (release 5.4.0):
# the KR/JP patent CAVA cold-adapted vaccine full genomes (`LY501104`-`110`, `LZ216099`-`105`,
# 873-881 capsid codons, 0.3-4.6% AA distance to nearest Sabin). `polio_recovery_confirmed.csv`
# had recorded `unknown` where no manual serotype override was entered, which blocked R-TYPE-2's
# capsid-AA serotype branch from assigning the serotype 2.4.1 already shipped for all 14.
CAVA_UNKNOWN_SEROTYPE_RETIREMENTS = 14
CAVA_UNKNOWN_SEROTYPE_EXPECTED = {
    "LY501104": "PV1",
    "LY501105": "PV2",
    "LY501106": "PV1",
    "LY501107": "PV3",
    "LY501108": "PV3",
    "LY501109": "PV1",
    "LY501110": "PV2",
    "LZ216099": "PV1",
    "LZ216100": "PV2",
    "LZ216101": "PV1",
    "LZ216102": "PV3",
    "LZ216103": "PV3",
    "LZ216104": "PV1",
    "LZ216105": "PV2",
}

# Release 5.5.0 (2026-12-12, Issue #9): Exhaustive Stage 1 + Stage 2 VDPV lineage curation,
# classification/construct hygiene, and date overrides under one dedicated `source_artifact`:
#   2,494  direct active `vdpv_lineage_assignment` rows (1,814 Stage 1 + 680 Stage 2; the
#          remaining 249 same-isolate non-VP1 siblings resolve via `isolate_linked_vdpv_lineage`,
#          and `KX162715` stays unresolved due to its verified 6,707-bp vs 7,422-bp deposit swap)
#     460  active `manual_override` hygiene/promotion rows (Stage 1: 41 classification overrides,
#          superseding 21 conflicting prior rows; Stage 2: 140 hygiene exclusions [81 wild,
#          58 Sabin-like, 1 patent plasmid construct `E00768`] + 279 peer-reviewed/phylogenetic
#          promotions [216 cVDPV, 63 iVDPV])
#       6  active `date_override` (`collection_year_curated`) rows (4 Amish community contacts
#          `EF682343`/`44`/`45`/`55` -> `2005`; Israel IUUC-2022 typo `OR537386` -> `2022`;
#          Brazil seawater aVDPV2 typo `KU198435` -> `2014`)
VDPV_LINEAGE_CURATION_SOURCE = "vdpv_lineage_curation_2026-12-12"
VDPV_LINEAGE_ASSIGNMENT_ROWS = 1814 + 680
VDPV_LINEAGE_HYGIENE_ROWS = 41 + 140 + 279
VDPV_LINEAGE_DATE_OVERRIDE_ROWS = 4 + 2
EXPECTED_VDPV_LINEAGE_CURATION_ROWS = (
    VDPV_LINEAGE_ASSIGNMENT_ROWS + VDPV_LINEAGE_HYGIENE_ROWS + VDPV_LINEAGE_DATE_OVERRIDE_ROWS
)
VDPV_LINEAGE_SUPERSEDES = 21
VDPV_LINEAGE_NET_ACTIVE = EXPECTED_VDPV_LINEAGE_CURATION_ROWS - VDPV_LINEAGE_SUPERSEDES

# 2026-12-15, V6-4 and V6-5 under issue #15: the collection-date review. `collection_year_curated`
# could only ever publish year precision, so a curator who had corroborated the month or the day
# had no way to say so. `collection_date_curated` is its precision-carrying sibling, and these are
# its first two rows — Brazil `KU198435` at `2014-01` and Senegal `ON604878` at `2020-12-24`.
#   2  active `date_override` (`collection_date_curated`) rows
#   1  supersession: `KU198435`'s year-only `collection_year_curated = 2014`, replaced in place by
#      the month-precision row rather than retired, because a retired row may not disagree with
#      what governs it and `2014` does disagree with `2014-01`
# `OR537386` was left open as V6-6 by that round and decided on 2026-12-16 by the next one, which
# is a second source artifact rather than an edit to the first: the two rounds reached different
# conclusions about the same record and the ledger should say which round reached which. Its day
# and month are corroborated by the record's own isolate name, so the KP004228/KP004229 precedent
# the year-only row cited -- which turns on an *uncorroborated* day and month -- does not reach it.
# Two sibling records from the same 2022-2023 Israel MoH submission block (`OR537385` and
# `OR537392`, V6-8) carried the identical `02-Aug-2002` / `2AUG22` century-digit typo with no prior
# decision and were corrected to `2022-08-02` on the same basis.
#
# The remaining nine active year overrides stay at year precision. Four Amish community contacts
# are dated to an August-October window rather than a month, `KP004228`/`KP004229` record that
# their day and month are uncorroborated, and `AY308802`, `K01392` and `M37321` rest on
# strain-history years alone.
DATE_PRECISION_REVIEW_SOURCE = "v6_date_precision_review_2026-12-15"
DATE_PRECISION_REVIEW_ROWS = 2
DATE_PRECISION_V66_SOURCE = "v6_date_precision_review_2026-12-16"
DATE_PRECISION_V66_ROWS = 3
DATE_PRECISION_SOURCES = (DATE_PRECISION_REVIEW_SOURCE, DATE_PRECISION_V66_SOURCE)
DATE_PRECISION_ROWS = DATE_PRECISION_REVIEW_ROWS + DATE_PRECISION_V66_ROWS
DATE_PRECISION_REVIEW_SUPERSEDES = 2
DATE_PRECISION_REVIEW_SUBJECTS = {
    "KU198435": "2014-01",
    "ON604878": "2020-12-24",
    "OR537385": "2022-08-02",
    "OR537386": "2022-08-02",
    "OR537392": "2022-08-02",
}
# Each withdrawn year override and the curated date that replaced it.
DATE_PRECISION_WITHDRAWN = {"KU198435": "2014", "OR537386": "2022"}

EXPECTED_STATUS = {
    "active": (
        2895
        + EXPECTED_POLIO_CLASSIFICATION_ROWS
        - POLIO_CLASSIFICATION_SUPERSEDES
        + EXPECTED_UPSTREAM_PARTITION_ROWS
        + EXPECTED_SHORT_PATENT_MEMBERSHIP_ROWS
        + EXPECTED_VDPV_ROWS
        - RULE_REDUNDANT_RETIREMENTS
        - ADJUDICATION_RETIREMENTS
        - CAVA_UNKNOWN_SEROTYPE_RETIREMENTS
        + ENGINEERED_READJUDICATION_NET_ACTIVE
        + len(CAVA_PARENTAL_ADDITIONS)
        + VOCABULARY_REPAIR_NET_ACTIVE
        + EXPECTED_CVDPV_AND_STRAIN_IDENTITY_ROWS
        + EXPECTED_ORIGIN_UNKNOWN_ROWS
        + EXPECTED_RELEASE_5_ROWS
        + LOW_SYNONYMOUS_REVIEW_NET_ACTIVE
        + DEFECTIVE_INTERFERING_NET_ACTIVE
        + VDPV_LINEAGE_NET_ACTIVE
        + DATE_PRECISION_ROWS
        - DATE_PRECISION_REVIEW_SUPERSEDES
    ),
    "retired": (
        17
        + RULE_REDUNDANT_RETIREMENTS
        + ADJUDICATION_RETIREMENTS
        + LOW_SYNONYMOUS_REVIEW_PAT_ORIGIN_RETIREMENTS
        + CAVA_UNKNOWN_SEROTYPE_RETIREMENTS
    ),
    "superseded": (
        10
        + len(VOCABULARY_REPAIR_ADDITIONS)
        + POLIO_CLASSIFICATION_SUPERSEDES
        + LOW_SYNONYMOUS_REVIEW_SUPERSEDES
        + DEFECTIVE_INTERFERING_SUPERSEDES
        + VDPV_LINEAGE_SUPERSEDES
        + DATE_PRECISION_REVIEW_SUPERSEDES
    ),
}

# `decision_id` is a digest of exactly these, in this order — `source_artifact` deliberately absent
# so a registry rename does not rehash every id.
ID_COLUMNS = ("decision_type", "subject_key", "field_name", "new_value")

def assertion_key(row: dict[str, str]) -> tuple[str, str, str]:
    return (row["subject_key"], row["field_name"], row["new_value"])


@pytest.fixture(scope="module")
def ledger(repository_root: Path) -> list[dict[str, str]]:
    with (repository_root / LEDGER).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_MINIMAL))


def test_ledger_satisfies_its_own_contract(
    repository_root: Path, decision_contract: DecisionContract
) -> None:
    summary = validate_decision_ledger(repository_root / LEDGER, decision_contract)
    assert (
        summary.rows
        == 3164
        + len(ENGINEERED_READJUDICATION_ADDITIONS)
        + len(CAVA_PARENTAL_ADDITIONS)
        + len(VOCABULARY_REPAIR_ADDITIONS)
        + EXPECTED_CVDPV_AND_STRAIN_IDENTITY_ROWS
        + EXPECTED_UPSTREAM_PARTITION_ROWS
        + EXPECTED_SHORT_PATENT_MEMBERSHIP_ROWS
        + EXPECTED_POLIO_CLASSIFICATION_ROWS
        + EXPECTED_ORIGIN_UNKNOWN_ROWS
        + EXPECTED_RELEASE_5_ROWS
        + LOW_SYNONYMOUS_REVIEW_ADDITIONS
        + DEFECTIVE_INTERFERING_ADDITIONS
        + EXPECTED_VDPV_LINEAGE_CURATION_ROWS
        + DATE_PRECISION_ROWS
    )
    assert summary.active_rows == EXPECTED_STATUS["active"]


def test_status_distribution_is_exactly_as_documented(ledger: list[dict[str, str]]) -> None:
    assert Counter(r["status"] for r in ledger) == Counter(EXPECTED_STATUS)


def test_the_reconciliation_allowlist_agrees_with_the_shipped_column(
    repository_root: Path, ledger: list[dict[str, str]]
) -> None:
    """The migrated allowlist records curation that is *already applied*, and this proves it.

    That distinction is the whole reason these 243 rows are safe to add without adjudicating each
    one. A ledger assertion the release contradicts is the D2 failure mode; a ledger assertion the
    release already reflects is history being captured. If any row disagreed, the migration would
    have introduced a pending delta nobody decided on.
    """
    rows = [r for r in ledger if r["source_artifact"] == VDPV_SOURCE]
    assert len(rows) == EXPECTED_VDPV_ROWS
    assert Counter(r["new_value"] for r in rows) == Counter(EXPECTED_VDPV_VALUES)
    assert {r["field_name"] for r in rows} == {"classification"}
    assert {r["status"] for r in rows} == {"active"}

    with gzip.open(
        repository_root / CANONICAL_METADATA, "rt", encoding="utf-8", newline=""
    ) as handle:
        shipped = {
            r["accession"]: r["poliovirus_classification"]
            for r in csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_MINIMAL)
        }
    disagreements = {
        r["accession"]: (r["new_value"], shipped.get(r["accession"]))
        for r in rows
        if shipped.get(r["accession"]) != r["new_value"]
    }
    assert not disagreements, (
        f"allowlist rows the release does not already reflect: {disagreements}"
    )


def test_the_cvdpv_and_strain_identity_decisions_agree_with_the_shipped_column(
    repository_root: Path, ledger: list[dict[str, str]]
) -> None:
    """Same shape as the VDPV/wild allowlist above, for the 2026-07-31 additions.

    Every one of these 143 values was chosen because 2.4.1 already ships it; the two published
    studies behind the 99 cVDPV rows, the strain-identity reasoning behind the 24 `Sabin`, and the
    patent/reference-lab evidence behind the rest are the *why*, and this is the check that the
    *what* is not a fabrication — a wrong row here fails against `final/`, the same load-bearing
    property the VDPV allowlist check has.
    """
    rows = [
        r
        for r in ledger
        if r["source_artifact"] == CVDPV_AND_STRAIN_IDENTITY_SOURCE
        and r["subject_key"] not in NON_CVDPV_CURATOR_ADJUDICATION_2026_07_31_SUBJECTS
    ]
    assert len(rows) == EXPECTED_CVDPV_AND_STRAIN_IDENTITY_ROWS
    assert Counter(r["new_value"] for r in rows) == Counter(
        EXPECTED_CVDPV_AND_STRAIN_IDENTITY_VALUES
    )
    assert {r["field_name"] for r in rows} == {"classification"}
    assert {r["subject_key"] for r in rows if r["status"] == "superseded"} == set(
        CVDPV_AND_STRAIN_IDENTITY_SUPERSEDED
    )
    assert {r["status"] for r in rows} <= {"active", "superseded"}
    in_force = [r for r in rows if r["status"] == "active"]

    with gzip.open(
        repository_root / CANONICAL_METADATA, "rt", encoding="utf-8", newline=""
    ) as handle:
        shipped = {
            r["accession"]: r["poliovirus_classification"]
            for r in csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_MINIMAL)
        }
    # A carve-excluded record has no shipped classification to agree with, and that is not a
    # disagreement. Checked rather than skipped: the records absent from the column must be exactly
    # the ones the ledger itself excludes, so a record vanishing for any other reason still fails.
    carve_excluded = {
        r["accession"] for r in ledger
        if r["decision_type"] == "carve_exclusion" and r["status"] == "active"
    }
    absent = {r["accession"] for r in in_force if r["accession"] not in shipped}
    assert absent <= carve_excluded, (
        f"decisions on records the release does not carry, and the ledger does not exclude: "
        f"{sorted(absent - carve_excluded)}"
    )
    disagreements = {
        r["accession"]: (r["new_value"], shipped.get(r["accession"]))
        for r in in_force
        if r["accession"] in shipped and shipped[r["accession"]] != r["new_value"]
    }
    assert not disagreements, f"decisions the release does not already reflect: {disagreements}"
    # The other direction, for the two the ruling withdrew: the release has to ship what replaced
    # them. Without this the supersession could be a note in the ledger and nothing more.
    assert {
        subject: shipped.get(subject) for subject in CVDPV_AND_STRAIN_IDENTITY_SUPERSEDED
    } == CVDPV_AND_STRAIN_IDENTITY_SUPERSEDED


POLIO_CLASSIFICATION_EXPECTED = {
    "AB467472": "wild",
    "AF065158": "wild",
    "AY563379": "VDPV",
    "CS406483": "engineered/lab",
    "KR817054": "iVDPV",
    "KR817055": "iVDPV",
    "KR817056": "iVDPV",
    "KR817060": "iVDPV",
    "OR208593": "chimera",
    "OR208600": "chimera",
    "OR208605": "chimera",
    "OR208612": "chimera",
    "PU749298": "engineered/lab",
}


def test_the_4_1_0_classification_adjudications_reach_the_shipped_column(
    repository_root: Path, ledger: list[dict[str, str]]
) -> None:
    """Release 4.1.0's entire content, checked where it has to land rather than where it is written.

    Same shape as the two allowlist checks above, and the same reason: a ledger row the release does
    not reflect is the D2 failure mode. The `decision_applications` half is what distinguishes
    *applied* from *coincidentally agreeing* — two of these thirteen asserted the value the
    divergence band already reached, so column agreement alone would have passed for them even if
    the decision never reached the projection at all.

    Those same two are why this now reads the *active* row rather than assuming all thirteen still
    are. `AF065158` and `AB467472` were superseded on 2026-08-16 once the band value they confirmed
    turned out to be a `compare_vp1` artefact. A superseded row must stop governing the column —
    that is the whole content of the status — so the assertion is that the shipped value follows
    whichever row is in force, and that the withdrawn rows are recorded as withdrawn rather than
    silently still matching.
    """
    rows = [r for r in ledger if r["source_artifact"] == POLIO_CLASSIFICATION_SOURCE]
    assert len(rows) == EXPECTED_POLIO_CLASSIFICATION_ROWS
    assert Counter(r["new_value"] for r in rows) == Counter(EXPECTED_POLIO_CLASSIFICATION_VALUES)
    assert {r["field_name"] for r in rows} == {"classification"}
    assert {r["accession"]: r["new_value"] for r in rows} == POLIO_CLASSIFICATION_EXPECTED

    active = [r for r in rows if r["status"] == "active"]
    withdrawn = [r for r in rows if r["status"] != "active"]
    assert {r["accession"] for r in withdrawn} == set(POLIO_CLASSIFICATION_OVERTURNED)
    assert {r["status"] for r in withdrawn} == {"superseded"}
    assert len(active) == EXPECTED_POLIO_CLASSIFICATION_ROWS - len(POLIO_CLASSIFICATION_OVERTURNED)

    expected_shipped = {
        accession: POLIO_CLASSIFICATION_OVERTURNED.get(accession, value)
        for accession, value in POLIO_CLASSIFICATION_EXPECTED.items()
    }
    with gzip.open(
        repository_root / CANONICAL_METADATA, "rt", encoding="utf-8", newline=""
    ) as handle:
        shipped = {
            r["accession"]: r["poliovirus_classification"]
            for r in csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_MINIMAL)
        }
    assert {accession: shipped.get(accession) for accession in expected_shipped} == expected_shipped

    with gzip.open(
        repository_root / "final/audit/decision_applications.tsv.gz",
        "rt",
        encoding="utf-8",
        newline="",
    ) as handle:
        applications = {
            r["decision_id"]: r
            for r in csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_MINIMAL)
            if r["canonical_field"] == "poliovirus_classification"
        }
    for row in active:
        application = applications.get(row["decision_id"])
        assert application is not None, f"{row['decision_id']} reaches no canonical classification"
        assert application["application_status"] in {
            "applied_changed",
            "applied_unchanged",
            "applied_filled_unresolved",
        }, f"{row['decision_id']}: {application['application_status']}"
        assert application["final_value"] == row["new_value"]


def test_decision_ids_are_unique_without_source_artifact_in_the_hash(
    ledger: list[dict[str, str]],
) -> None:
    """Dropping source_artifact from the identity could have collided assertions; it did not."""
    ids = [r["decision_id"] for r in ledger]
    assert len(set(ids)) == len(ids)


def test_no_two_active_decisions_govern_the_same_subject_and_field(
    ledger: list[dict[str, str]],
) -> None:
    active = [r for r in ledger if r["status"] == "active"]
    pairs = Counter((r["subject_key"], r["field_name"]) for r in active)
    clashes = {k: n for k, n in pairs.items() if n > 1}
    assert clashes == {}, f"ambiguous governing decisions: {clashes}"


def test_retired_rows_agree_with_the_decision_that_governs_them(
    ledger: list[dict[str, str]],
) -> None:
    """`retired` means "redundant", so a retired row must NOT contradict what now governs it.

    A retired row whose value differed would be a silently buried conflict — exactly what the status
    vocabulary is supposed to prevent.

    **`retired` now carries two meanings** and this test assumed only the first. Originally it meant
    "another decision replaced this one", so every retired row had an active counterpart. As of
    2026-07-30 it also means "a rule now derives this value", where there is no counterpart to point
    at — 162 such rows, retired precisely because `decision_applications` showed them as
    `applied_unchanged`. Those are checked differently: not against another ledger row, but by the
    fact that retiring them moved no canonical value, which `oracle/parity.py`'s unchanged
    `final_value` witness digests establish over the whole corpus.
    """
    governing = {
        (r["subject_key"], r["field_name"]): r["new_value"]
        for r in ledger
        if r["status"] == "active"
    }
    superseded_by_a_decision = 0
    superseded_by_a_rule = 0
    for row in ledger:
        if row["status"] != "retired":
            continue
        key = (row["subject_key"], row["field_name"])
        if key not in governing:
            superseded_by_a_rule += 1
            continue
        superseded_by_a_decision += 1
        assert row["new_value"] == governing[key], (
            f"retired {row['decision_id']} contradicts the active decision "
            f"({row['new_value']!r} vs {governing[key]!r}) — that is a conflict, not redundancy"
        )

    # All four populations pinned, so a row cannot drift from one meaning to another unnoticed.
    # `JC013131`/`DI499174`'s withdrawn `origin_class = human` rows and the 14 CAVA placeholder
    # `confirmed_serotype = unknown` rows join the second meaning: no counterpart, because
    # R-ORIGIN-2's PAT branch and R-TYPE-2's capsid-AA serotype branch govern those cells now.
    assert superseded_by_a_rule == (
        RULE_REDUNDANT_RETIREMENTS
        + ADJUDICATION_RETIREMENTS
        + LOW_SYNONYMOUS_REVIEW_PAT_ORIGIN_RETIREMENTS
        + CAVA_UNKNOWN_SEROTYPE_RETIREMENTS
    )
    assert superseded_by_a_decision == 17


def test_retired_cava_unknown_serotype_rows_resolve_in_the_shipped_column(
    repository_root: Path, ledger: list[dict[str, str]]
) -> None:
    """Retiring the 14 CAVA `confirmed_serotype = unknown` rows lets R-TYPE-2 1.1.0 project the
    capsid-AA serotype that 2.4.1 already shipped for each record."""
    cava_retired = [
        r
        for r in ledger
        if r["subject_key"] in CAVA_UNKNOWN_SEROTYPE_EXPECTED
        and r["field_name"] == "confirmed_serotype"
    ]
    assert len(cava_retired) == CAVA_UNKNOWN_SEROTYPE_RETIREMENTS
    assert {r["status"] for r in cava_retired} == {"retired"}
    with gzip.open(
        repository_root / CANONICAL_METADATA, "rt", encoding="utf-8", newline=""
    ) as handle:
        shipped = {
            r["accession"]: r["virus_type"]
            for r in csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_MINIMAL)
        }
    assert {
        acc: shipped.get(acc) for acc in CAVA_UNKNOWN_SEROTYPE_EXPECTED
    } == CAVA_UNKNOWN_SEROTYPE_EXPECTED


def test_superseded_rows_are_only_the_adjudicated_conflict(ledger: list[dict[str, str]]) -> None:
    """Nine distinct causes of supersession, asserted separately so none can absorb another.

    D2 overturned a legacy `classification=engineered` call on evidence. The AB180070-73 rows are a
    curator revision preserved through the 2.3.0 resync that would otherwise have deleted them.
    JC013129's two rows are a curator revision preserved through the 2.4.1 resync, same shape. All
    three must record *why*, but they say different things and are not interchangeable.

    The vocabulary repairs are partitioned out *first*: DQ205099's superseded row is also a
    `classification=engineered`, so a D2 filter written on value alone would swallow it and report
    four D2 subjects. Selecting by subject keeps the classes disjoint.
    """
    superseded = [r for r in ledger if r["status"] == "superseded"]
    # Fifth cause, 2026-07-31: the value was outside the controlled vocabulary and a repair replaced
    # it. Distinguished from every class below by what it does NOT claim — no verdict was
    # overturned, so the note must say the judgement is carried forward rather than name evidence
    # against it.
    repair_subjects = {subject for subject, _, _ in VOCABULARY_REPAIR_ADDITIONS}
    repaired_vocabulary = [r for r in superseded if r["subject_key"] in repair_subjects]
    # Sixth cause, 2026-08-01: the 4.1.0 adjudication reclassified `CS406483` and `PU749298` as
    # `engineered/lab`, overturning the `wild` each carried. Partitioned by note text rather than by
    # subject, because `CS406483` already appears in two other classes and would otherwise be
    # claimed twice.
    reclassified = [r for r in superseded if "superseded 2026-08-01 by" in r["notes"]]
    # Seventh cause, 2026-08-16: the low-synonymous-capsid review overturned the two 4.1.0
    # confirmations whose band value was a `compare_vp1` artefact. Partitioned by note text for the
    # same reason `reclassified` is — the value being withdrawn is `wild` in both classes, so a
    # filter on value alone would merge them and hide that they were withdrawn for different
    # reasons: one because a later adjudication reclassified the record, this one because the
    # measurement the row confirmed was wrong.
    remeasured = [r for r in superseded if "superseded 2026-08-16 by" in r["notes"]]
    # Eighth cause, 2026-11-17: the defective-interfering ruling preferred the particle type over
    # the lineage tier on `M29182`/`M29183`. Partitioned by note text, like the two classes above,
    # and for a third reason of its own — nothing was overturned here. The withdrawn `Sabin` is
    # true and stays measurable from the sequence; the ruling is about which of two true statements
    # a single-valued column should carry. The note has to say that, so a later reader does not
    # read this class as a correction.
    particle_type = [
        r
        for r in superseded
        if "superseded 2026-11-17 by classification=defective-interfering particle" in r["notes"]
    ]
    # Ninth cause, 2026-11-17: the same ruling withdrew the membership row holding `M30213` and
    # `M30219` outside the poliovirus partition. A membership row rather than a classification, and
    # the only class here that withdraws a *partition* decision, which is why it is selected by its
    # own note text and not folded into `particle_type`. The withdrawn row decided on organism name
    # and the capsid-AA band alone; the replacement weighs the deposit's definition line and its
    # submission, so the note says what the earlier row did not consider.
    membership_withdrawn = [
        r for r in superseded if "superseded 2026-11-17 by is_poliovirus=TRUE" in r["notes"]
    ]
    # Tenth cause, 2026-12-12 (release 5.5.0, Issue #9 hygiene): 21 conflicting prior
    # classification/verified_classification overrides superseded under Mike's A1-A3 adjudications
    # (12 Madagascar 2005 Sabin-like control non-VP1s, 6 DRC RDC-08-1147/RDC-12-0269 non-VP1s,
    # Jamaica EU004575, South Africa immunocompetent control AJ783781, and South Africa P95
    # AJ699401 promoted to iVDPV for isolate-level consistency).
    lineage_hygiene = [
        r for r in superseded if "superseded 2026-12-12 by classification=" in r["notes"]
    ]
    # Eleventh cause, 2026-12-15 (V6-4, issue #15): the only class here that withdraws a row for
    # being too *coarse* rather than wrong. `collection_year_curated = 2014` on `KU198435` is
    # true; it is withdrawn because the field cannot carry the January the same paper establishes,
    # and `collection_date_curated = 2014-01` replaces it. A retirement would not do: a retired
    # row may not contradict what governs it, and these two values do differ. So the note has to
    # say the verdict is unchanged and name what the earlier field could not express.
    date_precision = [
        r for r in superseded if "by collection_date_curated=" in r["notes"]
    ]
    remainder = [
        r
        for r in superseded
        if r["subject_key"] not in repair_subjects
        and r not in reclassified
        and r not in remeasured
        and r not in particle_type
        and r not in membership_withdrawn
        and r not in lineage_hygiene
        and r not in date_precision
    ]
    d2 = [
        r
        for r in remainder
        if r["field_name"] == "classification" and r["new_value"] == "engineered"
    ]
    carried = [r for r in remainder if r["new_value"] == "iVDPV"]
    jc013129 = [r for r in remainder if r["subject_key"] == "JC013129"]
    # Fourth cause, 2026-07-31: the re-adjudication reversed a value rather than retiring it. One
    # row. It is a supersession and not a retirement precisely because the check above would call a
    # retired row disagreeing with its active successor a buried conflict — which it would be.
    reversed_value = [
        r for r in remainder if r["field_name"] == "engineered_or_construct"
    ]
    assert len(d2) + len(carried) + len(jc013129) + len(reversed_value) + len(
        repaired_vocabulary
    ) + len(reclassified) + len(remeasured) + len(particle_type) + len(
        membership_withdrawn
    ) + len(lineage_hygiene) + len(date_precision) == len(superseded), (
        "an unexplained supersession class appeared"
    )
    assert len(lineage_hygiene) == VDPV_LINEAGE_SUPERSEDES

    assert len(date_precision) == DATE_PRECISION_REVIEW_SUPERSEDES
    assert {r["subject_key"]: r["new_value"] for r in date_precision} == DATE_PRECISION_WITHDRAWN
    for row in date_precision:
        assert row["field_name"] == "collection_year_curated"
        replacement = DATE_PRECISION_REVIEW_SUBJECTS[row["subject_key"]]
        assert f"by collection_date_curated={replacement}" in row["notes"], (
            "a supersession must name the value that replaced it"
        )
        assert "unchanged" in row["notes"], (
            "this class withdraws a true value for being too coarse, so the note must record "
            "that the verdict was carried forward rather than overturned"
        )
        assert "could not express" in row["notes"], (
            "the note must say what the withdrawn field could not carry, not only that a newer "
            "row replaced it"
        )
    assert {r["field_name"] for r in lineage_hygiene} == {
        "classification",
        "verified_classification",
    }

    assert {r["subject_key"] for r in particle_type} == {"M29182", "M29183"}
    assert len(particle_type) == DEFECTIVE_INTERFERING_PARTICLE_TYPE_SUPERSEDES
    for row in particle_type:
        assert row["field_name"] == "classification"
        assert row["new_value"] == "Sabin"
        assert (
            "superseded 2026-11-17 by classification=defective-interfering particle"
            in row["notes"]
        ), "a supersession must name the value that replaced it"
        assert "never chose between" in row["notes"], (
            "this class withdraws a true value, so the note must say the earlier reason did not "
            "decide the question rather than that it was wrong"
        )

    assert {r["subject_key"] for r in membership_withdrawn} == {"M30213", "M30219"}
    assert len(membership_withdrawn) == DEFECTIVE_INTERFERING_MEMBERSHIP_SUPERSEDES
    for row in membership_withdrawn:
        assert row["decision_type"] == "membership_confirmation_not_polio"
        assert row["field_name"] == "is_poliovirus"
        assert row["new_value"] == "FALSE"
        assert (
            "superseded 2026-11-17 by is_poliovirus=TRUE (membership_confirmation_polio)"
            in row["notes"]
        ), "a supersession must name the value and decision type that replaced it"
        assert "definition line" in row["notes"], (
            "the note must say what the withdrawn row did not weigh, not only that it was withdrawn"
        )

    assert {r["subject_key"] for r in remeasured} == set(POLIO_CLASSIFICATION_OVERTURNED)
    assert len(remeasured) == LOW_SYNONYMOUS_REVIEW_SUPERSEDES
    for row in remeasured:
        assert row["field_name"] == "classification"
        assert row["new_value"] == "wild"
        replacement = POLIO_CLASSIFICATION_OVERTURNED[row["subject_key"]]
        assert f"superseded 2026-08-16 by classification={replacement}" in row["notes"], (
            "a supersession must name the value that replaced it"
        )

    assert {r["subject_key"] for r in reclassified} == {"CS406483", "PU749298"}
    for row in reclassified:
        assert row["field_name"] == "classification"
        assert row["new_value"] == "wild"
        assert "superseded 2026-08-01 by classification=engineered/lab" in row["notes"], (
            "a supersession must name the value that replaced it"
        )

    assert {r["subject_key"] for r in repaired_vocabulary} == repair_subjects
    for row in repaired_vocabulary:
        assert row["field_name"] == "classification"
        assert row["new_value"] in {"CHAT", "engineered", "iVPDV"}, (
            "a repair supersedes an out-of-vocabulary value; this one was already valid"
        )
        assert "superseded 2026-07-31 by classification=" in row["notes"], (
            "a repair must name the value that replaced it"
        )
        assert "unchanged" in row["notes"], (
            "a vocabulary repair must record that the verdict was carried forward, not overturned"
        )
    assert {r["subject_key"] for r in reversed_value} == {"CS406483"}
    for row in reversed_value:
        assert row["new_value"] == "FALSE"
        assert "rules out" in row["notes"], "a supersession must record why it was overturned"

    assert {r["subject_key"] for r in d2} == {"CS406436", "CS406482", "CS406483"}
    for row in d2:
        assert "rules out" in row["notes"], "a supersession must record why it was overturned"

    assert {r["subject_key"] for r in carried} == {
        "AB180070",
        "AB180071",
        "AB180072",
        "AB180073",
    }
    for row in carried:
        assert row["field_name"] == "classification"
        assert "superseded 2026-07-30 by classification=cVDPV" in row["notes"], (
            "a carried-forward supersession must name what replaced it"
        )

    assert {r["field_name"] for r in jc013129} == {"classification", "origin_class"}
    for row in jc013129:
        assert row["new_value"] in {"engineered/lab", "non-human"}
        assert "superseded 2026-07-30 by" in row["notes"], (
            "a carried-forward supersession must name what replaced it"
        )


def test_repaired_reasons_are_no_longer_truncated(ledger: list[dict[str, str]]) -> None:
    """The six reasons the release shipped cut off mid-phrase."""
    recovered = {
        r["subject_key"]: r["reason"]
        for r in ledger
        if r["source_artifact"] == "polio_recovery_confirmed.csv"
    }
    assert recovered["KY748286"].endswith("Sabin2/VDPV2-like, Nigeria 2015")
    for accession in ("A27232", "A27233", "DI499165", "S72981", "S72984"):
        assert recovered[accession].endswith("fragment-filtered)")
        assert "(<50nt," in recovered[accession]
    # And no double space from rejoining on ", " instead of ",".
    assert not any("  " in reason for reason in recovered.values())


def test_reasons_carry_no_synthetic_column_prefixes(ledger: list[dict[str, str]]) -> None:
    """The release wrote `"note: ..."` / `"reason: ... | note: ..."`; the ledger must not."""
    for row in ledger:
        for prefix in ("note:", "reason:", "evidence:", "source:"):
            assert not row["reason"].startswith(prefix), f"{row['decision_id']}: {row['reason']!r}"
        for prefix in ("reference_label:", "serotype:", "source:", "evidence:"):
            assert not row["evidence_reference"].startswith(prefix), row["decision_id"]


def test_subject_attributes_are_not_recorded_as_evidence(ledger: list[dict[str, str]]) -> None:
    """canonical_reference_confirmation and legacy overrides must carry no faux evidence."""
    for row in ledger:
        if row["decision_type"] in {
            "canonical_reference_confirmation",
            "legacy_classification_override",
        }:
            assert row["evidence_reference"] == "", (
                f"{row['decision_id']} records a subject attribute as evidence: "
                f"{row['evidence_reference']!r}"
            )


def test_effective_dates_are_blank_because_no_source_records_them(
    ledger: list[dict[str, str]],
) -> None:
    assert all(not r["effective_from"] and not r["effective_through"] for r in ledger)


def test_accession_less_subjects_are_retained(ledger: list[dict[str, str]]) -> None:
    """The Lansing family asserts that NO canonical reference exists — subject_key is a label."""
    lansing = [r for r in ledger if r["subject_key"] == "Lansing"]
    assert len(lansing) == 1
    assert lansing[0]["accession"] == ""
    assert lansing[0]["field_name"] == "canonical_reference_available"
    assert lansing[0]["new_value"] == "FALSE"


def collapse_whitespace(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def labelled(*pairs: tuple[str, str]) -> str:
    """The release's synthesis: `"{column}: {collapsed}"` joined by `" | "`, blanks dropped."""
    return " | ".join(f"{k}: {collapse_whitespace(v)}" for k, v in pairs if collapse_whitespace(v))


def ledger_attributes(notes: str) -> dict[str, str]:
    return dict(part.split("=", 1) for part in notes.split("; ") if "=" in part)


def resynthesize(row: dict[str, str]) -> tuple[str, str]:
    """Rebuild the release's `reason` and `evidence_reference` from a ledger row.

    Stated here independently rather than imported from the migration: a gate that asks the
    migration what it believes and then checks the migration against that belief proves nothing.
    """
    attributes = ledger_attributes(row["notes"])

    # The plain-TSV normalization converts ASCII double quotes to typographic pairs in *every* text
    # column, so the inverse has to be applied to every text column too. This read `reason` only
    # until the 2.3.0 resync, which was the first time a quoted phrase appeared in
    # `evidence_reference` (`JX181922`/`OR538735` quote a GenBank title). The gap was invisible for
    # as long as no such row existed, which is the whole problem with a check that has never had the
    # chance to fail.
    def unnormalize(text: str) -> str:
        return text.replace("“", '"').replace("”", '"')

    reason = unnormalize(row["reason"])
    evidence = unnormalize(row["evidence_reference"])
    kind = row["decision_type"]
    if kind in {"manual_override", "date_override"}:
        return labelled(("note", reason)), labelled(("source", evidence))
    if kind in {"carve_exclusion", "membership_exclusion"}:
        return labelled(("reason", reason), ("note", row["notes"])), ""
    if kind == "isolate_linkage_approval":
        return "", labelled(
            ("verification_evidence", evidence),
            ("linked_sibling", attributes.get("linked_sibling", "")),
        )
    if kind == "canonical_reference_confirmation":
        return labelled(("note", reason)), labelled(
            ("reference_label", attributes.get("reference_label", "")),
            ("serotype", attributes.get("serotype", "")),
        )
    if kind == "legacy_classification_override":
        return labelled(("notes", reason)), labelled(
            ("curation_source", "legacy_accession_override")
        )
    if kind in {"membership_confirmation_polio", "membership_confirmation_not_polio"}:
        return labelled(("note", reason)), labelled(("evidence", evidence))
    if kind == "polio_recovery_confirmation":
        return labelled(("note", reason)), ""
    raise AssertionError(f"no resynthesis rule for decision_type {kind!r}")


def test_every_decision_id_matches_its_own_content(ledger: list[dict[str, str]]) -> None:
    """`decision_id` is documented as a digest of the identity tuple; verify it actually is.

    Nothing previously recomputed this, so all 2,756 ids could have been replaced with arbitrary
    hashes and every test would still have passed.
    """
    occurrences: Counter[str] = Counter()
    for row in sorted(
        ledger,
        key=lambda r: (
            *(r[c] for c in ID_COLUMNS),
            r["reason"],
            r["evidence_reference"],
            r["confirmed_by"],
        ),
    ):
        digest = hashlib.sha256("|".join(row[c] for c in ID_COLUMNS).encode("utf-8")).hexdigest()[
            :12
        ]
        occurrences[digest] += 1
        n = occurrences[digest]
        expected = f"D-{digest}" if n == 1 else f"D-{digest}-{n}"
        assert row["decision_id"] == expected, (
            f"{row['decision_id']} does not match a digest of its own content (expected {expected})"
        )


def test_naive_tab_splitting_agrees_with_the_csv_reader(
    repository_root: Path, ledger: list[dict[str, str]]
) -> None:
    """The ledger's whole point is that unsophisticated tools get it right.

    `cut -f5`, `awk -F'\\t'`, a spreadsheet import and `csv` must all see the same 14 fields per
    row. That only holds if no field is ever escaped, which is why curator double quotes were
    converted to typographic pairs.
    """
    # No `'"' not in text` assertion here: that is `validate_decision_ledger`'s own refusal, run
    # against this same file by `test_ledger_satisfies_its_own_contract`. What is unique to this
    # test is the consequence — that a naive split sees the same 14 fields the csv reader does.
    text = (repository_root / LEDGER).read_text(encoding="utf-8")
    lines = text.splitlines()
    assert {len(line.split("\t")) for line in lines} == {14}
    assert len(lines) == len(ledger) + 1

    # A naive reader must reproduce the csv reader's view exactly.
    header = lines[0].split("\t")
    naive = [dict(zip(header, line.split("\t"), strict=True)) for line in lines[1:]]
    assert naive == ledger


def test_ledger_text_uses_typographic_quotes(ledger: list[dict[str, str]]) -> None:
    """Checked across every free-text column, not just `reason`.

    The normalization applies to all of them, and scoping the check to `reason` hid a real gap in
    `resynthesize` for as long as no `evidence_reference` happened to contain a quote.

    Balance is the property the normalization guarantees, and it is now asserted over every row
    rather than over rows preselected as already containing a quote. A companion pin of the exact
    quoted-row counts (42 / 2 / 0) was removed on 2026-07-30: it was satisfied by *any* 42/2/0
    partition, and it broke on any legitimate new quoted row — a maintenance cost with no
    corresponding failure it alone could catch. What the three counts stood in for is covered:

    * a regression to ASCII quotes is refused by `validate_decision_ledger` itself, asserted here by
      `test_ledger_satisfies_its_own_contract` and again by
      `test_naive_tab_splitting_agrees_with_the_csv_reader`;
    * quoted text going missing entirely would fail the full-column resynthesis in
      `test_ledger_reproduces_every_shipped_column_not_just_the_key`;
    * the `notes: 0` case is covered by that same resynthesis, which passes `notes` to `labelled`
      *without* `unnormalize` for `carve_exclusion`/`membership_exclusion`, so a typographic quote
      appearing there diverges from the shipped text.
    """
    for column in ("reason", "evidence_reference", "notes"):
        for row in ledger:
            assert row[column].count("“") == row[column].count("”"), (
                f"{row['decision_id']}: unbalanced typographic quotes in {column}"
            )


def test_every_row_names_where_it_actually_came_from(ledger: list[dict[str, str]]) -> None:
    """Eleven migrated registries, plus the adjudication that authored the five new rows.

    An earlier version asserted "10 sources, all .csv", which forced the D2 additions to claim
    `manual_review_overrides.csv` — a file that does not record them. A test should not make the
    honest answer fail.

    Eleven since 2026-07-30: `vdpv_wild_reconciliation.csv` is the locked reconciliation allowlist,
    the last input to `poliovirus_classification` that had no counterpart here. Twelve since
    2026-08-14, with `origin_unknown_curation.csv` — deliberately *not* a
    `curator_adjudication_<date>` name, a prefix this file restricts to `classification` and
    `engineered_or_construct` rows.
    """
    sources = Counter(r["source_artifact"] for r in ledger)
    registries = {s for s in sources if s.endswith(".csv")}
    assert len(registries) == 12
    assert sources[VDPV_SOURCE] == EXPECTED_VDPV_ROWS
    assert sources["curator_adjudication_2026-07-29"] == len(D2_ADDITIONS) + len(
        ENGINEERED_READJUDICATION_ADDITIONS
    )
    assert sources["curator_adjudication_2026-07-31"] == (
        len(CAVA_PARENTAL_ADDITIONS)
        + len(VOCABULARY_REPAIR_ADDITIONS)
        + EXPECTED_CVDPV_AND_STRAIN_IDENTITY_ROWS
    )
    assert sources[POLIO_CLASSIFICATION_SOURCE] == EXPECTED_POLIO_CLASSIFICATION_ROWS
    # The 2026-08-14 adjudication asserts `engineered_or_construct` only, which is what the
    # `curator_adjudication_` prefix permits. The carve exclusions and serotype relabels landing the
    # same day went to `carve_exclusions_confirmed.csv` and `manual_review_overrides.csv` instead.
    assert sources[RELEASE_5_ADJUDICATION_SOURCE] == 6
    assert sources[DQ205099_ADJUDICATION_SOURCE] == 1
    # Same day as `DQ205099_ADJUDICATION_SOURCE` and deliberately a different name. That one reads a
    # record's own `/note`; this one measures the deposited sequence. Sharing a `source_artifact`
    # would have made the pin above read 19 and stopped saying anything about either.
    assert sources[LOW_SYNONYMOUS_REVIEW_SOURCE] == LOW_SYNONYMOUS_REVIEW_ADDITIONS
    assert sources[DEFECTIVE_INTERFERING_SOURCE] == DEFECTIVE_INTERFERING_ADDITIONS
    assert sources[UPSTREAM_PARTITION_SOURCE] == EXPECTED_UPSTREAM_PARTITION_ROWS
    assert (
        sources[SHORT_PATENT_MEMBERSHIP_SOURCE] == EXPECTED_SHORT_PATENT_MEMBERSHIP_ROWS
    )
    assert sources[VDPV_LINEAGE_CURATION_SOURCE] == EXPECTED_VDPV_LINEAGE_CURATION_ROWS
    # Its own name rather than a `curator_adjudication_` one, and for the reason that prefix was
    # restricted in the first place: this review authors `collection_date_curated` rows and
    # nothing else, so the pin below stops saying anything the moment a classification row
    # borrows the name.
    assert sources[DATE_PRECISION_REVIEW_SOURCE] == DATE_PRECISION_REVIEW_ROWS
    assert sources[DATE_PRECISION_V66_SOURCE] == DATE_PRECISION_V66_ROWS
    assert {
        r["subject_key"]: r["new_value"]
        for r in ledger
        if r["source_artifact"] in DATE_PRECISION_SOURCES
    } == DATE_PRECISION_REVIEW_SUBJECTS
    for row in ledger:
        if row["source_artifact"] not in DATE_PRECISION_SOURCES:
            continue
        assert row["decision_type"] == "date_override"
        assert row["field_name"] == "collection_date_curated"
        assert row["status"] == "active"
        assert row["confirmed_by"] == "Mike"
        assert row["evidence_reference"], "a date correction must name the evidence for it"
    assert set(sources) == registries | {
        "curator_adjudication_2026-07-29",
        "curator_adjudication_2026-07-31",
        POLIO_CLASSIFICATION_SOURCE,
        RELEASE_5_ADJUDICATION_SOURCE,
        DQ205099_ADJUDICATION_SOURCE,
        LOW_SYNONYMOUS_REVIEW_SOURCE,
        DEFECTIVE_INTERFERING_SOURCE,
        UPSTREAM_PARTITION_SOURCE,
        SHORT_PATENT_MEMBERSHIP_SOURCE,
        VDPV_LINEAGE_CURATION_SOURCE,
        DATE_PRECISION_REVIEW_SOURCE,
        DATE_PRECISION_V66_SOURCE,
    }

    repair_subjects = {subject for subject, _, _ in VOCABULARY_REPAIR_ADDITIONS}
    cvdpv_and_strain_identity_subjects = {
        r["subject_key"]
        for r in ledger
        if r["source_artifact"] == CVDPV_AND_STRAIN_IDENTITY_SOURCE
        and r["subject_key"] not in NON_CVDPV_CURATOR_ADJUDICATION_2026_07_31_SUBJECTS
    }
    classification_subjects = repair_subjects | cvdpv_and_strain_identity_subjects
    for row in ledger:
        if row["source_artifact"].startswith("curator_adjudication_"):
            # `engineered_or_construct` for every adjudication row except the ones that assert
            # `classification` instead — the three vocabulary repairs and, since 2026-07-31, the 143
            # cVDPV/strain-identity decisions. Named as two explicit populations rather than widened
            # to "any field", so a third field arriving by accident still fails here.
            # 2026-08-01 is a classification adjudication throughout, and it is keyed by its own
            # source rather than by subject: two of its records (`CS406483`, `PU749298`) also carry
            # `engineered_or_construct` rows from the 2026-07-29 adjudication, so a subject-keyed
            # rule would demand the wrong field of those.
            # 2026-08-14 is keyed by source for the same reason, and it is the case that proves
            # the point: `M14761` carries a `classification = recombinant/lab` row from the
            # 2026-07-31 adjudication *and* an `engineered_or_construct = TRUE` row from this one.
            # A subject-keyed rule demands `classification` of both.
            if row["source_artifact"] in {
                RELEASE_5_ADJUDICATION_SOURCE,
                DQ205099_ADJUDICATION_SOURCE,
            }:
                assert row["field_name"] == "engineered_or_construct"
            elif (
                row["source_artifact"] == POLIO_CLASSIFICATION_SOURCE
                or row["subject_key"] in classification_subjects
            ):
                assert row["field_name"] == "classification"
            else:
                assert row["field_name"] == "engineered_or_construct"
            # `active` for four of the five. The fifth is CS406483's FALSE, superseded on 2026-07-31
            # by the TRUE assertion the same adjudication's Q2 answer requires — so the adjudication
            # now authors both sides of one reversal, and the note has to say which side it is.
            assert row["status"] in {"active", "superseded"}
            assert row["notes"].startswith("superseded") == (row["status"] == "superseded")
