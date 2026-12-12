"""Check a rebuild of the source layer, and the metadata build's declared declines.

## What retired here, and when

Until 2026-08-01 this module also compared the metadata transport to `final/` cell by cell, and
its provenance row by row. `final/` now *is* this pipeline's output — see `build.reject_immutable_
output` and `docs/reproducibility.md` — so those comparisons would read the build's own bytes and
pass by construction. A gate that cannot fail is worse than an absent one, so they were deleted
rather than left green.

What survives is the part that still has an oracle:

* **The source layer**, compared by **file hash** against `oracle.release.SOURCE_LAYER_HASHES` —
  hashes pinned in code, carried forward from the 2.4.1 manifest before the metadata build began
  rewriting that file. Every one of its artifacts is fully regenerated from `raw/`, so a byte
  comparison is the right shape.
* **The declared declines**, checked against a fresh metadata build. These are not release
  comparisons: `UNRESOLVED_*` states how many cells each rule refuses to decide, and a rule quietly
  starting to guess (or a decision quietly resolving a population) moves a number here whether or
  not any release exists to compare against.

## Why the build runs in a child process

`--guard-inputs` on a `parity-*` verb used to install the audit hook in the *same* process that then
read `final/` to compare. That made the guard structurally unable to catch the thing it exists to
catch here: a build that read the comparison target would look identical to the comparison itself.
The build runs as a guarded child and the check happens in the unguarded parent, so `sandbox`'s
refusal to read a `final/` file the build did not itself write applies to the build and only to the
build.

`sandbox.ESCAPE_EVENTS` refuses `subprocess`, so the parent cannot be guarded — it is the process
doing the spawning and the release reading. That is the intended arrangement, not a gap.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path

from enterovirus_genbank_curated.build import build_metadata_layer, build_source_layer
from enterovirus_genbank_curated.contracts import (
    BASELINE_CANONICAL_COLUMNS,
    CANONICAL_COLUMNS,
    ContractError,
    sha256_file,
)
from enterovirus_genbank_curated.export.canonical import read_canonical_table
from enterovirus_genbank_curated.export.metadata import read_projection_provenance
from enterovirus_genbank_curated.genbank.parse import TABLE_COLUMNS
from enterovirus_genbank_curated.oracle.release import SOURCE_LAYER_HASHES, read_tsv_gz

SHIPPED_SOURCE_DIR = "final/source"
SHIPPED_CANONICAL_METADATA = "final/canonical/sequence_metadata.tsv.gz"
VERSION_COLUMN = "version"
GUARD_PASS_MARKER = "undeclared-input guard: PASS"

# The preserved 2.4.1 canonical table, and the only thing in this repository that can still say
# what changed between the hand-curated baseline and what the pipeline builds.
#
# It is a *fixture*, not an input and not a parity target. `build.py` never sees it; only this
# module and the tests read it. It exists because the alternative — comparing against nothing —
# is how two declared deltas drifted unnoticed: the date-family delta moved 4,549 -> 4,564 behind
# a gate (`SUPERSEDED_FIELD_DELTAS`) that had been deleted, and the classification migration-gap
# document lost two records out of its own categorisation. A delta nobody can recompute is a delta
# nobody is checking.
#
# It also does the opposite of what it was commissioned for, twice. `sequence_scope` and
# `collection_date` were both recorded as unreachable from `raw/`; both were reproduced against this
# fixture and are now absent from `DECLARED_TRANSITIONS` entirely. A comparand is how you find out
# that a declared gap was a mis-specification.
#
# 2.4.1 is not coming back and is not being reproduced. The claim this supports is narrower and
# permanent: *every* cell that differs from the baseline belongs to a class someone declared below.
BASELINE_CANONICAL = "releases/2.4.1/canonical/sequence_metadata.tsv.gz"

# The carve delta, by version. Nine records the pipeline admits that 2.4.1 excluded (eight short
# `synthetic construct` patent deposits that `R-MEMBERSHIP-AA-1` rescues on capsid amino-acid
# distance, plus `AF326751.2`, which carries `Enterovirus` in its own GenBank lineage and which the
# release excluded with no recorded reason), and two the pipeline leaves out —
# `derive/metadata.py`'s `SEQUENCE_RESCUED_INCLUSIONS`, both sitting in R-MEMBERSHIP-AA-1's
# undecided 8-15% band.
DECLARED_ROW_DELTA = {
    "added": (
        "A06086.1", "A06087.1", "A08076.1", "AF326751.2",
        "HW505760.1", "HW505761.1", "HW505772.1", "HW505773.1", "HW505774.1",
    ),
    "dropped": (
        "E00765.1", "E01571.1",
        # Carve-excluded 2026-08-14: three FV5370xx deposits converted from the Mahoney parental
        # sequence, laboratory products rather than field samples. `FV537074`, the unconverted
        # Mahoney reference they were made from, stays.
        "FV537075.1", "FV537076.1", "FV537077.1",
    ),
}

# Every canonical cell that differs from the 2.4.1 baseline, by class, over the 24,296 shared rows.
# The sixteen columns absent from this table are identical on every shared row. Until the curator
# ruling of 2026-11-17 landed, `virus_group` and `curation_status` were among them and the
# partition reproduced exactly. `M30213` and `M30219` are now the two shared rows where it does
# not: 2.4.1 and every release up to 5.2.0 carved them as non-poliovirus, and the ruling moves them
# into the poliovirus partition. Each cell that follows from that is declared below, in the three
# columns that were previously absent (`virus_group`, `curation_status`, `sequence_scope`).
#
# Read a `('x', '')` entry as "2.4.1 asserted x and this pipeline declines or blanks", and a
# `('x', 'y')` entry as "both assert, differently". A blanking is not automatically a loss: 94.8% of
# the `specimen_type` blankings (5,812 of 6,130) drop `default_stool`, a structural assumption the
# upstream stage applied after `/isolation_source` failed to match, and the 11,670
# `('unknown', 'human')` cells are this pipeline reading a `/host` the upstream stage never
# examined. Both numbers are the table below's own, and must be re-read off it when it moves.
DECLARED_TRANSITIONS: dict[str, dict[tuple[str, str], int]] = {
    # Two columns were absent from this table, and their absence was the result rather than an
    # omission. `sequence_scope` held 24,296 cells in 6 classes — every shared row, because the
    # column shipped empty — and `collection_date` held 1,761 in 59 per-year classes. Both were
    # recorded as unreachable from `raw/`; both were reproduced exactly on 2026-08-12, by
    # `R-SCOPE-2` and by `R-DATE-2`'s identifier branch. A column moving from "differs on every row"
    # to "no declared class at all" is the strongest form this contract can take, and it is why
    # neither was listed as zero: there was no transition left to declare. `collection_date` still
    # has none. `sequence_scope` has one again, two cells, and the reason is the partition rather
    # than the rule: see the entry at the end of this table.
    #
    # 427 cells left `virus_type` the same day, when R-TYPE-2 began reading the depositor's own
    # definition line for the abbreviated type forms an NCBI organism name never uses.
    #
    # 322 more left on 2026-11-20 (release 5.4.0, R-TYPE-2 1.1.0), when R-TYPE-2 began consuming
    # the poliovirus capsid-AA serotype evidence (`R-MEMBERSHIP-AA-1`'s <8.0% capsid-AA band over
    # >=50 compared codons) that R-CLASS-2 already used for VP1 divergence, and 14 placeholder
    # `confirmed_serotype = unknown` rows on the full-length CAVA patent genomes (`LY501104`-`110`,
    # `LZ216099`-`105`) were retired. `('PV1', '')` goes 90 -> 0 and leaves the table; `('PV2', '')`
    # goes 149 -> 4 (`FR715548`-`51`, Romanian 2008 3D-region fragments with zero capsid overlap);
    # `('PV3', '')` goes 96 -> 9 (`FR715555`-`57`, five 36-39 nt JP patent oligos `JA792237`/`38`/
    # `49`/`50`/`51`, and 195 nt `AX664691`, none overlapping the capsid). What is left is 561 cells
    # 2.4.1 typed from sequence: those 13 capsid-free poliovirus fragments, plus 548 non-polio
    # records waiting on the deferred EV reference-panel pass.
    "virus_type": {
        ('PV3', ''): 9,
        ('PV2', ''): 4,
        ('EV-C99', ''): 62,
        ('CVA13', ''): 58,
        ('E6', ''): 42,
        ('CVA24', ''): 40,
        ('CVB1', ''): 39,
        ('CVA11', ''): 38,
        ('E7', ''): 36,
        ('CVA20', ''): 31,
        ('E19', ''): 21,
        ('CVA17', ''): 20,
        ('CVB3', ''): 13,
        ('E11', ''): 11,
        ('E24', ''): 11,
        ('CVA1', ''): 10,
        ('CVB4', ''): 10,
        ('CVB5', ''): 7,
        ('CVA22', ''): 6,
        ('CVA9', ''): 6,
        ('EV-C105', ''): 6,
        ('E13', ''): 5,
        ('EV-C96', ''): 5,
        ('CVA19', ''): 4,
        ('CVA5', ''): 4,
        ('E1', ''): 4,
        ('E20', ''): 4,
        ('EV-B80', ''): 4,
        ('EV-B93', ''): 4,
        ('', 'PV2'): 3,
        ('CVA16', ''): 3,
        ('CVA2', ''): 3,
        ('CVB2', ''): 3,
        ('E21', ''): 3,
        ('EV-B75', ''): 3,
        ('CVA21', ''): 2,
        ('E12', ''): 2,
        ('E14', ''): 2,
        ('E26', ''): 2,
        ('E3', ''): 2,
        ('E30', ''): 2,
        ('EV-B111', ''): 2,
        ('EV-B97', ''): 2,
        ('EV-C104', ''): 2,
        ('EV-C116', ''): 2,
        ('EV-C117', ''): 2,
        ('EV-C118', ''): 2,
        ('', 'CVA18'): 1,
        ('', 'PV1'): 1,
        ('CVA18', ''): 1,
        ('CVA4', ''): 1,
        ('E25', ''): 1,
        ('E33', ''): 1,
        ('E9', ''): 1,
        ('EV-B100', ''): 1,
        ('EV-B107', ''): 1,
        ('EV-C109', ''): 1,
        # The five relabels where the deposit's organism name and its sequence disagree left on
        # 2026-08-14, as five `serotype` decisions. R-TYPE-2 reading the name stays correct policy;
        # a mislabelled deposit is what a decision is for. They sit outside the 2026-07-30 serotype
        # adjudication, whose population was records under 100 compared capsid codons — these have
        # 138 to 879, so the measurement is not a short-fragment artifact.
    },
    # The named wild parents left on 2026-08-14. `('wild', 'VDPV')` was 14 and is 2 — the 12 that
    # went were Mahoney, Brunhilde, Lansing and Saukett deposits, and `KY026068`/`AB060337`, not
    # reference strains, stay with the divergence band. `('wild', 'Sabin-like')` fell 7 -> 1 the
    # same way.
    #
    # The one that remains is `V01132.1`, and it is 2.4.1 disagreeing with itself rather than a
    # value lost. It is a Leon VP1 fragment measuring 0.222% over 900 nt — the same measurement to
    # the digit as `V01540.1` and `AY082684.1`, which 2.4.1 calls `wild`. All three are `wild` now.
    # The tiny divergence is the whole point: Sabin 3 differs from its Leon parent by a handful of
    # nucleotides, so the band reads "Sabin-like" on a record that *is* the wild ancestor.
    # Eight of the classes below moved on 2026-08-16, and all eight are one review: `wild` records
    # whose synonymous capsid distance from Sabin was too low for the label. Nineteen records, every
    # movement traceable to a named record, so the classes are restated rather than loosened:
    #
    #   12  ('wild', 'Sabin-like') 1 -> 13, then back to 12 when `HC025129` was corrected: the
    #       byte-identical-classification invariant added by the same review found the tenth deposit
    #       of the Mahoney genome shipping `Sabin-like`, which 2.4.1 had right, so fixing it removes
    #       a transition rather than adding one. The twelve that remain are the eleven
    #       Dahourou/Crainic India VP1-2A deposits
    #       `AJ248491`-`AJ248501` and `AB111812`, each 0-2/150 nt from its Sabin reference while its
    #       own batch-mates sit at 24-45/150. R-CLASS-2 had read `wild` out of a paper title.
    #    2  ('Sabin-like', 'wild') 3 -> 1 and ('Sabin-like', 'VDPV') 5 -> 6. `AB467472` returns to
    #       the baseline's own value and `AF065158` moves past it; both had shipped `wild` on a
    #       26% divergence that a 6 nt in-frame VP1 deletion had manufactured.
    #    3  ('Sabin-like', '') 82 -> 81, ('VDPV', '') 13 -> 11. `AJ248525`, `AY320423` and
    #       `AJ248538` were declines; two now agree with the baseline and one moves to
    #       ('VDPV', 'Sabin-like'), a class that had no members before.
    #    1  ('wild', '') 69 -> 68. `JC013131` was a decline on a record byte-identical to a twin
    #       that shipped `wild`; it now says what its twin says.
    "poliovirus_classification": {
        ('unresolved', ''): 276,
        ('Sabin-like', ''): 81,
        ('wild', ''): 68,
        # `compare_vp1` learned to skip ambiguous positions on 2026-08-15, and a `cVDPV`/`iVDPV`
        # attestation learned to survive a Sabin-like measurement on the same day. These 14 and the
        # 4 below are the second change: records whose `/isolation_source` reads "stool specimen
        # from an immunodeficient infant" and whose VP1 measures barely diverged, which is what an
        # early-detected iVDPV looks like. The release calls them Sabin-like; the depositor's own
        # field says otherwise, and divergence cannot see a host.
        ('Sabin-like', 'iVDPV'): 18,
        ('VDPV', ''): 11,
        ('Sabin', ''): 10,
        # `('defective-interfering particle', ''): 10` stood here until 2026-11-17. 2.4.1 shipped
        # the tag on the Kuge/Saito/Nomoto series and 5.0.0 blanked it, because the 2026-07-30
        # curator ruling reached `engineered_or_construct` and never `poliovirus_classification`.
        # 5.1.0 restores it from the ledger, so the transition is gone rather than declared.
        ('VDPV', 'iVDPV'): 69,
        ('VDPV', 'cVDPV'): 229,
        ('Sabin-like', 'VDPV'): 2,
        ('cVDPV', 'cVDPV-n'): 5,
        ('engineered/lab', ''): 5,
        ('Sabin-like', 'cVDPV'): 1,
        ('chimera', ''): 4,
        ('Sabin', 'Sabin-like'): 3,
        # New on 2026-11-17, release 5.2.0: `M29182` and `M29183`, the Kitamura/Semler
        # defective-interfering fragments. 2.4.1 and every release since shipped `Sabin`, which
        # is true and measurable — both deposits are verbatim substrings of Sabin 1 `AY184219`
        # with zero differences. The curator ruling of 2026-11-17 prefers the particle type
        # anyway, because the lineage is recoverable from the sequence and the particle type is
        # only in the deposit's text. This is the one class in this table where the release is
        # not correcting the baseline but carrying a fact the baseline had no column for.
        ('Sabin', 'defective-interfering particle'): 2,
        # New on 2026-11-18: `M30213` and `M30219`. 2.4.1 carved both as non-poliovirus, where the
        # column is blank by determination; the curator ruling of 2026-11-17 puts them in the
        # partition and they take the same tag as their ten batch-mates. Not a correction of a
        # value 2.4.1 asserted: the baseline had nothing to assert in the column for these rows.
        ('', 'defective-interfering particle'): 2,
        ('Sabin-like', 'wild'): 1,
        # Release 5.5.0 (2026-12-12, Issue #9 Stage 1 + Stage 2 hygiene and promotions):
        # Stage 1: `('cVDPV', 'Sabin-like')` 2 -> 20, `('Sabin-like', 'cVDPV')` 4 -> 1,
        # `('Sabin-like', 'iVDPV')` 14 -> 18, `('iVDPV', 'Sabin-like')` 0 -> 1.
        # Stage 2: 140 upstream hygiene exclusions (81 Gavrilin wild non-VP1 -> `('VDPV', 'wild')`
        # 0 -> 81; 58 `Sabin-like` demotions -> `('VDPV', 'Sabin-like')` 1 -> 55 and
        # `('Sabin-like', 'VDPV')` 6 -> 2; 1 patent construct `E00768` -> `engineered_or_construct`
        # `('TRUE', 'FALSE')` 501 -> 500) + 280 peer-reviewed/phylogenetic promotions
        # (`('VDPV', 'cVDPV')` 13 -> 229 [+216]; `('VDPV', 'iVDPV')` 6 -> 69 [+63]).
        ('cVDPV', 'Sabin-like'): 20,
        ('iVDPV', 'Sabin-like'): 1,
        ('wild', 'VDPV'): 2,
        ('wild', 'engineered/lab'): 2,
        ('Sabin', 'VDPV'): 1,
        ('Sabin-like', 'engineered/lab'): 1,
        ('wild', 'Sabin-like'): 12,
        ('VDPV', 'Sabin-like'): 55,
        ('VDPV', 'wild'): 81,
    },
    # The GenBank division branch landed 2026-08-13 (curator ruling) and resolves 571 records: 112
    # `ENV` and 459 `PAT`. Against the baseline that is 19 + 56 = 75 cells recovered — declines the
    # release fills — and 21 + 395 = 416 moved off the release's `unknown`.
    #
    # The moved cells are not a new kind of claim. They land in the two classes below that already
    # count 11,649 and 149 of exactly this correction: a record whose GenBank division states its
    # origin structurally, which 2.4.1 left `unknown` because its `origin_class` was curated for
    # poliovirus only. The 21 are non-poliovirus sewage isolates, every one already streamed
    # `environmental`; the 377 of the 395 that were not previously declined are non-poliovirus
    # patent deposits, not samples taken from an organism whatever their virus group. That is a
    # fact about the upstream process rather than about the record — the same 2026-07-30 decision
    # this rule already applies to `/host`, which is why the branch sits above the partition scope.
    "sample_origin": {
        ('unknown', 'human'): 11670,
        ('human', ''): 2680,
        ('unknown', 'non-human'): 544,
        ('vaccine', ''): 24,
        ('unknown', ''): 17,
        # 10 until 2026-11-18. Eight records remain; `M30213` and `M30219` were two of the ten and
        # take `non-human` again from the ledger, the value 2.4.1 shipped for them.
        ('non-human', 'unknown'): 8,
        ('non-human', ''): 7,
        # 1 -> 3 on 2026-08-16. `JC013131` and `DI499174` held `origin_class = human` decisions that
        # outranked R-ORIGIN-2's PAT branch and asserted the opposite of what the vocabulary says a
        # patent deposit is. Retiring the two rows lets the rule reach the value it reaches on the
        # other 456 carved PAT records.
        ('human', 'non-human'): 3,
    },
    "surveillance_stream": {
        ('AFP/clinical', ''): 6676,
        ('not_applicable', 'environmental'): 2354,
        ('not_applicable', 'AFP/clinical'): 920,
        ('environmental', ''): 260,
        ('unknown', ''): 225,
        ('not_applicable', ''): 192,
        ('not_applicable', 'healthy/community'): 111,
        ('AFP/clinical', 'healthy/community'): 92,
        ('engineered/lab', ''): 46,
        ('vaccine/reference', ''): 49,
        ('AFP/clinical', 'environmental'): 6,
        ('unknown', 'not_applicable'): 6,
        # `('engineered/lab', 'not_applicable'): 2` stood here until 2026-11-18. Both were
        # `M30213` and `M30219`, which the ledger now returns to the value 2.4.1 shipped, so the
        # class is gone rather than declared.
        ('non-human experimental', 'not_applicable'): 3,
        ('AFP/clinical', 'not_applicable'): 2,
        ('unknown', 'environmental'): 2,
    },
    # 80 cells left on 2026-08-12, when R-SPECIMEN-2 gained the keyword families its declined
    # population turned out to name: 'treatment plant' and 'trunk line' for the Israeli sewage
    # series, the bare 'environment', and 'central nervous system' for one deposit. The
    # `('CNS', '')` class went to zero and is gone rather than listed. What is left is almost all
    # `default_stool`: 5,812 records where 2.4.1 assumed stool after `/isolation_source` failed to
    # match, which is a surveillance context and not a material.
    "specimen_type": {
        ('stool', ''): 5812,
        ('environmental', ''): 314,
        ('respiratory', ''): 4,
        ('stool', 'environmental'): 1,
    },
    # `collection_date`'s own 1,761 blankings are the ones the header above records as gone — the
    # population `docs/reproducibility.md` blamed on an archival reconstruction outside this
    # repository, recovered from `/strain`, `/isolate`, the definition line and the other `source`
    # qualifiers at the year 2.4.1 shipped.
    #
    # (Its 59 per-year classes were themselves a correction worth keeping in mind here. The first
    # draft folded the from-side to a wildcard and measured green while the 1,761 blankings were
    # *relocated* onto different records, because only the total was checked. Every from-value in
    # this table is enumerated for that reason.)
    #
    # What is left below is the vocabulary break and nothing else: 2,800 records that deposited no
    # date and whose identifier carries no year either. 2.4.1 called their precision `unknown`; a
    # record with no date has no precision, so this pipeline calls it `NA`.
    # Release 5.5.0 (2026-12-12, `R-DATE-2` 1.1.0 + 6 `date_override` rows): enforces the
    # GenBank `Direct Submission` year ceiling, adds `city_case_year` above
    # `geo_loc_slash_or_dash_year`, guards bare `MM/DD`, Japan `[GOS]##-##` lab codes, and
    # hyphen-chained/consecutive numeric range tails (`SVK1491-7879-80`), and excludes `/note`
    # from `country_year_case`. Across the shared 24,296 rows this fixes 131 dates:
    # 97 false positives blanked (`year -> NA`, incl. `JX913618` `1980 -> ""`), 12 previously
    # blank Turkish `AB11` records newly dated to `1998` (`unknown -> year`), 16 Turkish `AB11`
    # records corrected to `1996`/`1997`/`1998`, 4 Amish community contacts (`EF682343`/`44`/
    # `45`/`55`) curated to `2005`, Israel `OR537386` curated `2002-08-02 -> 2022`, and Brazil
    # `KU198435` curated `2015-01 -> 2014` (`PMID:27019095`).
    "collection_date": {
        ('', '1998'): 12,
        ('1952', '1998'): 2,
        ('1953', '1998'): 2,
        ('1973', '1998'): 2,
        ('1976', '1998'): 2,
        ('1980', ''): 1,
        ('2001', ''): 4,
        ('2002', ''): 8,
        ('2002-08-02', '2022'): 1,
        ('2003', ''): 2,
        ('2004', ''): 2,
        ('2005', ''): 1,
        ('2006', ''): 2,
        ('2007', ''): 1,
        ('2008', ''): 10,
        ('2009', ''): 8,
        ('2010', ''): 17,
        ('2010', '2005'): 4,
        ('2011', ''): 7,
        ('2012', ''): 2,
        ('2013', ''): 3,
        ('2014', ''): 2,
        ('2015', ''): 6,
        ('2015-01', '2014'): 1,
        ('2016', ''): 3,
        ('2017', ''): 2,
        ('2018', ''): 1,
        ('2019', ''): 2,
        ('2021', ''): 4,
        ('2021', '1996'): 2,
        ('2022', ''): 2,
        ('2022', '1997'): 2,
        ('2023', ''): 6,
        ('2023', '1997'): 2,
        ('2024', ''): 1,
        ('2024', '1997'): 2,
    },
    "collection_date_precision": {
        ('day', 'year'): 1,
        ('month', 'year'): 1,
        ('unknown', 'NA'): 2788,
        ('unknown', 'year'): 12,
        ('year', 'NA'): 97,
    },
    # 502 until 2026-08-16 (`DQ205099` restored to TRUE), 501 until 2026-12-12 (Release 5.5.0
    # Stage 2 hygiene: Japanese patent plasmid construct `E00768` restored to TRUE).
    "engineered_or_construct": {
        ('TRUE', 'FALSE'): 500,
    },
    # The three columns below hold the whole of what moving `M30213` and `M30219` across the
    # partition changes against 2.4.1, apart from the two classes above. Both records are
    # defective-interfering deposits from PMID:3031313 whose `organism_name` reads `Enterovirus C`
    # where their ten batch-mates read `Human poliovirus sp.`; 2.4.1 followed the organism name and
    # the curator ruling of 2026-11-17 follows the deposit's own definition line and its membership
    # of the submission. `virus_group` and `curation_status` move together, because the vouched
    # table is the poliovirus partition. `sequence_scope` moves with them: 2.4.1 shipped `unknown`
    # outside the partition, and inside it R-SCOPE-2 reads the deposit's annotation, which names no
    # region, so it lands on `other_fragment` like every other 60 nt deposit of the series.
    "virus_group": {
        ('non_polio_enterovirus', 'poliovirus'): 2,
    },
    "curation_status": {
        ('provisional', 'vouched'): 2,
    },
    "sequence_scope": {
        ('unknown', 'other_fragment'): 2,
    },
}

# `final/` paths the alignment layer (`align/`) derives from, declared here rather than in
# `align/contract.py` so that module has exactly one path to `final/canonical/sequence_metadata`
# rather than two. `align/` reads the release for the same reason this module does, so it is
# oracle-adjacent rather than a build module, and `test_module_boundaries.py` does not constrain it.
# It still must not *redeclare* a path oracle already owns; `SHIPPED_CANONICAL_METADATA` above is
# that path for the canonical metadata table.
#
# Note that `align/` is pinned to 2.4.1 rather than waiting on stages that do not exist —
# `derive/`+`curate/` now build a full canonical table. `SHIPPED_SEQUENCE_EVIDENCE` in particular
# has no successor: `derive/evidence.py` deliberately writes a different, narrower schema, so the
# tier predicate in `align/population.py` has no native producer. See `align/__init__.py` and
# `docs/reproducibility.md`'s "The alignment layer's anchor".
SHIPPED_CANONICAL_FASTA = "final/canonical/sequences.fasta.gz"
SHIPPED_SEQUENCE_EVIDENCE = "final/audit/sequence_evidence.tsv.gz"
# The curation ledger's per-record disposition. Read by `align.shape` so a shipped alignment row
# absent from a rebuild can be attributed to a deliberate carve exclusion rather than merely
# observed to be missing from canonical.
SHIPPED_RECORD_DISPOSITION = "final/audit/record_disposition.tsv.gz"
SHIPPED_SOURCE_FEATURES = "final/source/normalized_tsv/features.tsv.gz"
SHIPPED_SOURCE_FEATURE_PARTS = "final/source/normalized_tsv/feature_location_parts.tsv.gz"
SHIPPED_SOURCE_FEATURE_QUALIFIERS = "final/source/normalized_tsv/feature_qualifiers.tsv.gz"


def run_guarded_build(repository_root: Path, verb: str, output_dir: Path) -> None:
    """Run one build verb in a guarded child, and require the guard to have passed.

    Checking the marker rather than only the exit status matters: a build that never installed the
    guard also exits 0, and this function exists to establish that the guard was in force while the
    artifacts under comparison were produced.
    """
    result = subprocess.run(
        [
            sys.executable, "-m", "enterovirus_genbank_curated.cli", verb,
            "--repository-root", str(repository_root),
            "--output", str(output_dir),
            "--guard-inputs",
        ],
        capture_output=True, text=True, cwd=repository_root, timeout=1800, check=False,
    )
    combined = result.stdout + result.stderr
    if result.returncode != 0:
        raise ContractError(f"guarded `evgc {verb}` failed:\n{combined}")
    if GUARD_PASS_MARKER not in result.stdout:
        raise ContractError(
            f"guarded `evgc {verb}` exited 0 without reporting {GUARD_PASS_MARKER!r}, so the "
            f"artifacts it produced are not covered by the guard:\n{combined}"
        )


def compare_source_to_release(repository_root: Path, built_dir: Path) -> dict[str, str]:
    """Compare every regenerated artifact against the hash pinned in `SOURCE_LAYER_HASHES`.

    Comparing against the on-disk copy in `final/source/` would be self-certifying: a build that
    had overwritten the release would then be compared against itself and pass. The authority used
    to be `final/audit/release_file_manifest.tsv`; since 2026-08-01 that file is regenerated by
    every metadata build, so it can no longer be an oracle for anything, and the source layer's
    hashes moved into `oracle/release.py` as code. The on-disk copy is checked too, so a tampered
    release is reported separately from a bad build.

    Covers the twelve TSVs and the twelve Parquet files. Only `genbank_source.duckdb` is excluded,
    because DuckDB file bytes are genuinely not reproducible.
    """
    declared = dict(SOURCE_LAYER_HASHES)

    results: dict[str, str] = {}
    for relative, expected in sorted(declared.items()):
        built = built_dir / Path(relative).relative_to("source")
        shipped = repository_root / SHIPPED_SOURCE_DIR / Path(relative).relative_to("source")
        if not built.is_file():
            results[relative] = f"not produced by the build: {built}"
            continue
        built_hash = sha256_file(built)
        if built_hash != expected:
            results[relative] = f"rebuilt sha256 {built_hash} != pinned {expected}"
            continue
        if not shipped.is_file():
            results[relative] = f"shipped artifact missing: {shipped}"
            continue
        shipped_hash = sha256_file(shipped)
        if shipped_hash != expected:
            results[relative] = (
                f"shipped artifact does not match its pinned hash ({shipped_hash} != {expected}) "
                f"— the release on disk has been altered"
            )
            continue
        results[relative] = "match"
    return results


def verify_source_parity(repository_root: Path, *, guarded: bool = False) -> dict[str, str]:
    """Rebuild the source layer and check it against the hashes pinned in code."""
    expected_tables = {f"source/normalized_tsv/{name}.tsv.gz" for name in TABLE_COLUMNS}
    missing = sorted(expected_tables - set(SOURCE_LAYER_HASHES))
    if missing:
        raise ContractError(
            f"SOURCE_LAYER_HASHES does not pin byte hashes for {missing}; parity would silently "
            f"skip them"
        )

    with tempfile.TemporaryDirectory(prefix="evgc-parity-") as scratch:
        if guarded:
            run_guarded_build(repository_root, "build-source", Path(scratch))
        else:
            build_source_layer(repository_root, Path(scratch), relational=True)
        results = compare_source_to_release(repository_root, Path(scratch))

    mismatches = {k: v for k, v in results.items() if v != "match"}
    if mismatches:
        detail = "; ".join(f"{k}: {v}" for k, v in sorted(mismatches.items()))
        raise ContractError(f"source layer does not reproduce the shipped release — {detail}")
    return results

# Declared residuals live here rather than beside the rules, so the build cannot reach them at all:
# `tests/test_module_boundaries.py` forbids `derive/` from importing `oracle`. The two sets in
# `derive/metadata.py` predate this file and should move here too.
#
# `virus_group` declines on every record whose organism name cannot determine polio membership — the
# polio-containing species at species level, the bare genus, or a non-identification, and that R-
# MEMBERSHIP-AA-1's own capsid-AA two-sided band does not settle either. Upstream resolved these by
# capsid amino-acid distance (R-MEMBERSHIP-AA-1).
#
# The count is the *input* population, not the population where a default would have landed wrong.
# That second number is 414, and an earlier draft of this work mistook it for the size of the
# problem — which is how a rule ends up scoring 98.3% by guessing.
#
# 1,855 = 1,765 records carrying an uninformative organism name in the shipped canonical table
#         − 2 that are `SEQUENCE_RESCUED_INCLUSIONS` and so are not in the carve at all
#         − 15 carved ones the ledger's `is_poliovirus` decisions resolve
#              (17 such decisions exist; 2 are on records literally named `Poliovirus 2`/`3`, which
#               the name predicate already decides, so only 15 land on uninformative names)
#         + 99 a review found were being guessed: 95 named `Human enterovirus`, the unqualified
#           pre-2016 species name, and 4 named for a strain rather than a type
#         + 8 the membership rescue admits and the release excludes (`UNDECLARED_EXCLUSIONS` less
#           AF326751.2, which the genus predicate already reached)
#         − 259 whose partition a curated *classification* now entails: the value comes from a
#           poliovirus-only vocabulary, so asserting it asserts membership. See derive/partition.py.
#           All 259 ship as poliovirus/vouched in 2.4.1, so this moves three columns toward parity.
#
# The whole +23 of the membership rescue lands here, and that is the expected shape rather than a
# surprise: a record is rescued *because* its organism name is `unidentified`, `synthetic construct`
# or `Homo sapiens`, which is exactly the name the partition rule cannot decide from. The sequence
# settles membership in the carve; it does not write the column — R-PARTITION-1 reads the name.
#
# 1,596 fell to 1,385 on 2026-08-01: `derive.evidence.measure_poliovirus_membership_band` resolves
# 211 of them directly, using the parameters R-MEMBERSHIP-AA-1 already declares for the carve-rescue
# half above — below 8.0% capsid-AA distance from a poliovirus reference rescues to `poliovirus`
# (140), at or above 15.0% confirms `non_polio_enterovirus` (71), and the 8-15% middle (or under 50
# compared codons) stays declined exactly as before. Validated per record against the shipped
# `virus_group`: all 71 `non_polio_enterovirus` calls agree; of the 140 `poliovirus` calls, 138
# agree and the other 2 are not in the 24,296 shared rows at all (not a disagreement — there is
# nothing on the release side to disagree with). `poliovirus_classification` benefits too: a
# `poliovirus`-banded record with no name serotype now measures VP1/capsid divergence against the
# band's own identified serotype (`BASIS_VP1_BY_MEMBERSHIP_BAND`/`BASIS_CAPSID_BY_MEMBERSHIP_BAND`
# in `derive/evidence.py`), not a name that was never going to state it.
#
# 1,385 fell to **0** on 2026-08-01 (commit `c245dd3`). The upstream release already assigns 1,379
# of them, projected into the ledger as `is_poliovirus` decisions under
# `upstream_partition_projection_2026-08-01`; the remaining six — `A08076` and `HW505760`/`61`/`72`/
# `73`/`74` — are absent upstream and 70-100 nt, far below the 50 compared codons the capsid-AA band
# needs, and the curator calls them poliovirus fragments directly. No record now ships a blank
# partition.
#
# Kept as a named zero rather than deleted, like `UNRESOLVED_ENGINEERED_ROWS` below: the next
# organism name the rule cannot decide from should fail this gate rather than appear as a new key
# nobody pinned. It is also the load-bearing one — `align/population.py` requires a partition on
# every row, so a decline here is not a blank cell but a broken alignment layer.
UNRESOLVED_PARTITION_ROWS = 0
# `specimen_type` rows R-SPECIMEN-2 declines, over the built carve: 10,265 that deposit no
# `/isolation_source` at all, 2,351 where it names no keyword the patterns recognise, and 4 where
# two categories match, naming two specimens rather than one. All 23 rescued records decline —
# patent deposits carry no `/isolation_source` — so this moved with them.
#
# Down 80 from 12,780 on 2026-08-12: the treatment-plant, trunk-line, bare-environment and
# central-nervous-system keyword families. What is left of the second group is mostly text naming
# an epidemiological frame rather than a material — `AFP case`, `paralytic polio case` — which 2.4.1
# resolved with the `default_stool` assumption this pipeline declines to inherit.
UNRESOLVED_SPECIMEN_ROWS = 12617
# `sample_origin` rows R-ORIGIN-2 declines, over the built carve: poliovirus records that
# deposited neither a `/host` nor a recognisable human specimen, plus those whose partition is
# itself undecided and so cannot be scoped either way. 19 of the 23 rescued records decline; the
# other four carry an active `origin_class` decision (E01570, E01572 vaccine; HV932178 human;
# MA400487 non-human). Down 30 from 3,712 when the curated-classification entailment landed: those
# 30 records are now scoped as poliovirus and read their `/host`, 26 of them into the already-
# declared `human` vs shipped `unknown` disagreement and 4 into agreement.
#
# Down a further 21, 2026-08-01, when the capsid-AA membership band resolved `virus_group` directly
# for 140 more records: 21 of them deposit a `/host` and so read it here for the first time; the
# other 119 have none and stay declined.
#
# Down a further 101, 2026-08-13, with the GenBank division branch: 19 `ENV` records and 82 `PAT`
# ones were declining and now resolve. The branch reaches 571 records in all; the other 470 were
# already answered by their `/host` or by the outside-scope value. See the transition note above.
#
# Down a further 73, 2026-08-14: the `origin_unknown` curation reaches the ledger. 62 are the
# Rico-Hesse/Kew wild PV1 panel, whose 150 nt deposits carry neither `/host` nor `/isolation_source`
# and whose human origin is in the paper; 11 are laboratory constructs outside the patent division,
# which the rule above cannot reach.
#
# Down a further 759 the same day, when the upstream partition projection closed `virus_group`
# entirely: those 759 are now scoped and read their `/host`. The rest of the 1,385 newly-partitioned
# records deposit no `/host` and no recognisable human specimen, so they stay declined here — a
# resolved partition makes the question askable, not answered.
#
# Unchanged on 2026-11-18, when `M30213` and `M30219` moved into the partition. Neither was ever a
# decline: outside poliovirus the rule returns `unknown` by determination
# (`not_determined_outside_poliovirus`), and inside it the two records now read their ledger rows.
UNRESOLVED_ORIGIN_ROWS = 2728
# `surveillance_stream` rows R-SURVEILLANCE-2 declines: 7,342 whose text names no surveillance
# context at all — including the 2,823 poliovirus records the release spreads across all seven of
# its values — plus those whose partition is undecided and so cannot be scoped either way. 20 of the
# 23 rescued records decline; E01570, E01572 and HV932178 carry an active `sampling_frame` decision.
#
# Down a further 56, 2026-08-01, when the capsid-AA membership band resolved `virus_group` directly
# for 211 more records: 56 of them name a surveillance context in their own text and read it here
# for the first time; the rest do not and stay declined.
#
# Down a further 1,023 the same day, with the upstream partition projection. Same shape as
# `sample_origin` above: a scoped record can be asked the question, and 1,023 of the newly-scoped
# ones name a surveillance context in their own text. The others name none.
#
# Down a further 98, 2026-08-14, with the `origin_unknown` curation: 62 wild PV1 panel records take
# `AFP/clinical` from the paper and 36 laboratory or patent deposits take `engineered/lab`. Neither
# is derivable — a patent deposit's surveillance frame is a statement about what it is *not*, and no
# rule in this pipeline asserts a frame from the absence of one.
#
# Down 17 before that, 2026-08-12, when the `/environmental_sample` branch fired for the first time.
# It had tested the *value* of a valueless GenBank flag since the rule was written, so it had never
# resolved anything; presence is the signal. Only 17 rather than the 148 flagged records in the
# carve, because 95 already read `environmental` from their own text and 36 name an individual's
# specimen, which the flag does not overrule — see `derive/epi.py`.
#
# Unchanged on 2026-11-18, for the same reason as `sample_origin` above: `M30213` and `M30219` held
# the determined `not_applicable` outside the partition, and now hold `engineered/lab` from the
# ledger.
UNRESOLVED_STREAM_ROWS = 7456
# `engineered_or_construct` now declines on nothing. It declined on `LY501105` and `LZ216100`, the
# CAVA cold-adaptation pair Appendix B of the re-adjudication recorded as open in either direction,
# and the curator closed both FALSE on 2026-07-31 on the precedent already set inside patent
# WO2006042156 — a parental deposit is FALSE, only the constructed product is TRUE. The rule still
# declines rather than emitting a structural FALSE where no decision exists; there is simply no
# such record left. Kept as a named zero so the next one to appear fails this gate rather than
# passing.
UNRESOLVED_ENGINEERED_ROWS = 0
# `virus_type` rows R-TYPE-2 declines: 1,752 whose organism name *and* definition line both state no
# type — species-level names like `Enterovirus C`, the pre-2016 bare numbering (`Enterovirus 19`),
# simian species outside the A-to-D scheme (`Enterovirus J115`), and the chimera label
# `Enterovirus coxsackiepol` the release types PV2 — plus 37 where an active decision records the
# type as `unknown`, which is a curator stating that it is undetermined. All 23 rescued records land
# in the first group, for the same reason they land in `UNRESOLVED_PARTITION_ROWS`.
#
# Down 427 from 2,216 on 2026-08-12, when the definition-line reading landed. Every one of the 427
# lands on the type 2.4.1 shipped; none gains a type the release leaves blank.
#
# Down a further 324 from 1,789 on 2026-11-20 (release 5.4.0, R-TYPE-2 1.1.0): 310 declines where
# the organism name and definition line stated no type now resolve via the poliovirus capsid-AA
# serotype band (298 `UNINFORMATIVE_ORGANISMS` + 10 poliovirus-named deposits lacking a serotype
# digit + 2 `synthetic construct` patent deposits `A06086`/`A06087` absent from 2.4.1), and 14
# declines under `curated_type_is_unknown` resolve after retiring the placeholder `unknown` rows on
# the full-length CAVA patent genomes (`LY501104`-`110`, `LZ216099`-`105`). Remaining declines:
# 1,442 `organism_name_states_no_type` + 23 `curated_type_is_unknown` = 1,465.
UNRESOLVED_TYPE_ROWS = 1465
# `poliovirus_classification` rows R-CLASS-2 declines: 1,596 whose virus group is itself undecided,
# 1,409 poliovirus records with too little usable sequence by either basis to measure divergence
# over, 33 with no serotype in the organism name to pick a Sabin reference with, and 3 whose active
# decision asserts a value outside the declared controlled vocabulary.
#
# Down 259 from 3,448 when a curated classification began entailing membership — every one of those
# 259 is a curated call the previous order threw away: the partition declined on an uninformative
# organism name, this rule declined for "following" it, and the `classification` decision stating
# cVDPV or wild was never read. A rule declining because a *weaker* signal was silent is the failure
# mode; see derive/partition.py.
#
# Down a further 148 from 3,189 when the capsid (P1) nucleotide fallback landed: of the 1,911
# carved, name-serotyped records VP1 alone cannot reach, 159 clear the fallback's own guards, and
# 11 of those already had an active ledger decision that would have resolved them regardless, so
# only 148 newly resolve here. All 148 agree with the shipped classification wherever 2.4.1 has one
# to compare against — the same measured floor and homogeneity guard `derive/evidence.py` documents,
# applied to the real corpus rather than to the three records that motivated it.
#
# Down a further 3 on 2026-07-31 when the vocabulary repairs resolved `AJ416942`, `DQ205099` and
# `FJ517648`, whose active decisions the rule was declining rather than shipping (an out-of-
# vocabulary asserted value) until each was repaired to a value the controlled vocabulary contains.
# The 115 cVDPV/strain-identity decisions the same day do not move this count: every one of those
# 115 already had a resolved value before the decision, just the wrong one, so none was declined.
#
# Down a further 28 the same day: 24 reference_or_lab_text records (12 `Sabin`, 10 `engineered/lab`,
# 1 `recombinant/lab`, 1 `reference/lab` — strain-identity/patent deposits too short to reach a
# divergence measurement) and 4 more `group_A_text_owned` `cVDPV` records, none of which had a prior
# decision, so all 28 leave the declined population for the first time.
#
# Down a further 60 the same day, when `MIN_VP1_NT`/`MIN_CAPSID_NT` dropped to 50 nt (the upstream
# `MIN_SEROTYPE_COMPARED_NT`), guarded by extending the chunked-homogeneity check to VP1 below its
# old 300 nt floor. Every one of the 60 agrees with the shipped classification.
#
# Down a further 708 the same day, when the reference-title text fallback landed
# (`needs_other_data_text_fallback`): every one of the 708 had no divergence measurement by either
# basis and so was declined before; 705 landed on the value 2.4.1 shipped and 3 did not — a decline
# turned into a value either way, which is what leaves the declined population. (The per-column
# disagreement tables those figures were declared in retired with the release comparison; the
# measurements are kept here as the history of how this number got where it is.)
#
# Down a further 191 the same day, when isolate-linked inference landed: 192 candidates, 191 applied
# (one, a short unverified key with no batch corroboration, stays declined). 190 of the 191 landed
# on the value 2.4.1 shipped; the one that did not was `X70506`.
#
# Down a further 211, 2026-08-01, when the capsid-AA membership band resolved `virus_group`
# directly: 71 records banded `non_polio_enterovirus` resolve to a determined blank
# (`not_applicable_outside_ poliovirus`, the same value the release ships for every non-poliovirus
# row) rather than declining for "following" an undecided partition, and the other 140 banded
# `poliovirus` now measure VP1/ capsid divergence against the band's own identified serotype and
# resolve outright — 130 of the 140 landed on the value 2.4.1 shipped, 8 genuinely disagreed, and 2
# were not in the shared carve at all.
#
# Down a further 1,364 on 2026-08-01, when the upstream partition projection closed `virus_group`:
# this rule declined on 1,385 records for "following" an undecided partition and now follows a
# decided one instead — 1,364 of them resolve outright (most to the determined blank
# `not_applicable_outside_poliovirus`, since the projection lands far more records in
# `non_polio_enterovirus` than in `poliovirus`), and 21 are newly-scoped poliovirus records that
# still have too little usable sequence to measure divergence over.
#
# Down 1 on 2026-08-14, with the named-wild-reference guard: one record was declining for want of a
# usable divergence measurement and its strain name settles it without one.
#
# Down 4 on 2026-08-16, from the low-synonymous-capsid review: `AJ248525`, `AJ248538`, `AY320423`
# and `JC013131` were declining for want of a measurable window — three because `compare_vp1` cannot
# reach a VP1 window under ~180 comparable nt, one because 127 nt is below every floor — and each
# now carries an accession-level decision. The other 14 rows that review wrote change a value rather
# than fill a decline, so they do not move this number. Filling a decline by ledger row is the
# intended escape hatch for a rule that correctly refuses to guess; it is not a substitute for
# B56's R1, which is that the refusal is unsatisfiable rather than merely conservative.
#
# Down 10 on 2026-11-17, release 5.1.0: the Kuge/Saito/Nomoto defective-interfering series. These
# were declining for the same reason as the three above — 60 nt carries no VP1 window `compare_vp1`
# can reach — and each now carries an accession-level decision landing the half of the 2026-07-30
# ruling that only ever reached `engineered_or_construct`. The refusal was correct; what was missing
# was the curation to answer it.
#
# Unchanged on 2026-11-18. `M30213` and `M30219` shipped a determined blank, the outside-poliovirus
# branch, and now ship the particle type from the ledger. Neither was declining, so the count that
# fell by 10 in 5.1.0 does not fall by two more here.
UNRESOLVED_CLASSIFICATION_ROWS = 461
# `vdpv_lineage_group` rows `R-LINEAGE-1` declines (release 5.5.0, exhaustive Stage 1 + Stage 2):
# 9 honestly unresolved VDPVs — 8 non-VP1 / <250-nt fragments (5 3D-recombination-risk: Nigeria
# 2012 `KM233675`, `KM235192`, `KM235193` + Greece `EU598488`, `EU715814`; 3 unlinked non-VP1:
# `AF380621`, `AY320423`, `KY079155`) plus 1 verified GenBank deposit-swap anomaly (`KX162715`,
# reported 6,707 bp in Montmayeur 2017 Table 1 but deposited as a 7,422-bp byte-identical copy
# of `KX162703` `NIE0611531`).
UNRESOLVED_LINEAGE_ROWS = 9
# `vdpv_lineage_group_status` is total over the carve (`grouped`, `singleton`, `unresolved`,
# `not_applicable`), so it declines on zero rows — kept as a named zero so any future decline fails.
UNRESOLVED_LINEAGE_STATUS_ROWS = 0

# Pinned per-status census for release 5.5.0 (2,523 + 220 + 9 + 21,553 = 24,305).
EXPECTED_LINEAGE_STATUS_COUNTS = {
    "grouped": 2523,
    "singleton": 220,
    "unresolved": 9,
    "not_applicable": 21553,
}


# Canonical field -> the declared decline count above. Every field a rule can decline appears here,
# including named zeros: a named zero fails when the first new decline appears, where an absent key
# would simply not be looked at.
DECLARED_DECLINES = {
    "virus_group": UNRESOLVED_PARTITION_ROWS,
    "curation_status": UNRESOLVED_PARTITION_ROWS,
    "specimen_type": UNRESOLVED_SPECIMEN_ROWS,
    "sample_origin": UNRESOLVED_ORIGIN_ROWS,
    "surveillance_stream": UNRESOLVED_STREAM_ROWS,
    "engineered_or_construct": UNRESOLVED_ENGINEERED_ROWS,
    "virus_type": UNRESOLVED_TYPE_ROWS,
    "poliovirus_classification": UNRESOLVED_CLASSIFICATION_ROWS,
    "vdpv_lineage_group": UNRESOLVED_LINEAGE_ROWS,
    "vdpv_lineage_group_status": UNRESOLVED_LINEAGE_STATUS_ROWS,
}


def count_declines(provenance: list[dict[str, str]]) -> dict[str, int]:
    """Declined cells per canonical field, over one build's projection provenance."""
    counts: dict[str, int] = {}
    for row in provenance:
        if row["unresolved_reason"]:
            field = row["canonical_field"]
            counts[field] = counts.get(field, 0) + 1
    return counts


def verify_metadata_declines(
    repository_root: Path, *, guarded: bool = False
) -> dict[str, int]:
    """Rebuild the metadata layer and require its declines to be exactly the declared ones.

    This is what replaced the cell-by-cell release comparison, and it is a different kind of claim:
    not "the build agrees with 2.4.1" but "the build declines where this repository says it
    declines". It needs no oracle, so it survives `final/` becoming the build's own destination,
    and it still fails on the change that matters most — a rule that quietly starts guessing where
    it used to refuse.
    """
    with tempfile.TemporaryDirectory(prefix="evgc-declines-") as scratch:
        if guarded:
            run_guarded_build(repository_root, "build-metadata", Path(scratch))
            provenance = read_projection_provenance(Path(scratch))
        else:
            provenance = build_metadata_layer(repository_root, Path(scratch)).provenance

    counts = count_declines(list(provenance))
    observed = {field: counts.get(field, 0) for field in DECLARED_DECLINES}
    undeclared = {f: n for f, n in counts.items() if f not in DECLARED_DECLINES and n}
    if undeclared:
        raise ContractError(
            f"fields declined that no count is declared for: {sorted(undeclared)}; a decline "
            f"nobody declared is a rule change nobody reviewed"
        )
    if observed != DECLARED_DECLINES:
        differing = {
            f: (observed[f], DECLARED_DECLINES[f])
            for f in DECLARED_DECLINES
            if observed[f] != DECLARED_DECLINES[f]
        }
        detail = "; ".join(
            f"{f}: built {b}, declared {d}" for f, (b, d) in sorted(differing.items())
        )
        raise ContractError(f"declined-cell counts moved — {detail}")
    return observed


def load_baseline_canonical(repository_root: Path) -> dict[str, dict[str, str]]:
    """Read the preserved 2.4.1 canonical table, keyed on `version`."""
    header, rows = read_tsv_gz(repository_root / BASELINE_CANONICAL)
    if VERSION_COLUMN not in header:
        raise ContractError(f"{BASELINE_CANONICAL} declares no {VERSION_COLUMN} column")
    return {row[header.index(VERSION_COLUMN)]: dict(zip(header, row, strict=True)) for row in rows}


def measure_transitions(
    baseline: Mapping[str, Mapping[str, str]], built: Mapping[str, Mapping[str, str]]
) -> dict[str, dict[tuple[str, str], int]]:
    """Every differing cell over the shared rows, tallied by (baseline value, built value)."""
    shared = sorted(set(baseline) & set(built))
    observed: dict[str, dict[tuple[str, str], int]] = {}
    for version in shared:
        before, after = baseline[version], built[version]
        for column in before.keys() & after.keys():
            was, now = before[column], after[column]
            if was == now:
                continue
            observed.setdefault(column, {})
            observed[column][(was, now)] = observed[column].get((was, now), 0) + 1
    return observed


def compare_to_baseline(
    baseline: Mapping[str, Mapping[str, str]], built: Mapping[str, Mapping[str, str]]
) -> dict[str, dict[tuple[str, str], int]]:
    """Require every difference from the 2.4.1 baseline to be one somebody declared.

    Pure, so the falsification battery in `tests/test_canonical_transitions.py` can mutate the
    declarations and watch this go red without paying for a 25,727-record rebuild each time. The
    build lives in `verify_canonical_transitions` below, which is a thin wrapper over this.

    This is not a parity gate and cannot become one: 2.4.1 is superseded and reproducing it is not
    the goal. What it establishes is that the *set of ways* this release differs from the last
    hand-curated one is closed and reviewed — an undeclared class is a rule change nobody wrote
    down, and a declared class whose count moved is one whose blast radius nobody re-measured. Both
    are what went unnoticed while there was no baseline to compare against.
    """
    # The column set first, because every check below compares only the intersection: a built table
    # that dropped a column would otherwise have that column silently uncompared rather than
    # reported, which is the shape of a gate that passes by having nothing to look at. The 2.4.1
    # baseline carries the 26-column prefix; current builds append additive columns at the suffix.
    for label, table, expected_columns in (
        ("2.4.1 baseline", baseline, BASELINE_CANONICAL_COLUMNS),
        ("the build", built, CANONICAL_COLUMNS),
    ):
        columns = {column for row in table.values() for column in row}
        if columns != set(expected_columns):
            missing = sorted(set(expected_columns) - columns)
            extra = sorted(columns - set(expected_columns))
            raise ContractError(
                f"{label} does not carry the declared canonical columns: missing {missing}, "
                f"undeclared {extra}"
            )

    added = tuple(sorted(set(built) - set(baseline)))
    dropped = tuple(sorted(set(baseline) - set(built)))
    if added != tuple(DECLARED_ROW_DELTA["added"]) or dropped != tuple(
        DECLARED_ROW_DELTA["dropped"]
    ):
        raise ContractError(
            f"the carve delta against {BASELINE_CANONICAL} moved — built adds {list(added)} and "
            f"drops {list(dropped)}; declared adds {list(DECLARED_ROW_DELTA['added'])} and drops "
            f"{list(DECLARED_ROW_DELTA['dropped'])}"
        )

    observed = measure_transitions(baseline, built)
    problems: list[str] = []
    for column in sorted(set(observed) | set(DECLARED_TRANSITIONS)):
        seen = observed.get(column, {})
        declared = DECLARED_TRANSITIONS.get(column, {})
        for key in sorted(set(seen) | set(declared)):
            if seen.get(key, 0) != declared.get(key, 0):
                problems.append(
                    f"{column} {key[0]!r}->{key[1]!r}: built {seen.get(key, 0)}, "
                    f"declared {declared.get(key, 0)}"
                )
    if problems:
        raise ContractError(
            "canonical transitions against the 2.4.1 baseline are not the declared ones — "
            + "; ".join(problems)
        )
    return observed


def verify_canonical_transitions(
    repository_root: Path, *, guarded: bool = False
) -> dict[str, dict[tuple[str, str], int]]:
    """Rebuild the canonical table and compare it to the preserved 2.4.1 baseline."""
    baseline = load_baseline_canonical(repository_root)
    with tempfile.TemporaryDirectory(prefix="evgc-canonical-") as scratch:
        if guarded:
            run_guarded_build(repository_root, "build-metadata", Path(scratch))
        else:
            build_metadata_layer(repository_root, Path(scratch))
        built = {row[VERSION_COLUMN]: row for row in read_canonical_table(Path(scratch))}
    return compare_to_baseline(baseline, built)
