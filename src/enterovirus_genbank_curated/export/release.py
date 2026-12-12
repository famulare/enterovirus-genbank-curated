"""Stamp a build as a release: what it contains, what it is missing, and what it was built from.

`final/` is this pipeline's own output, not an immutable input — `build.py` writes it, and
`build.reject_immutable_output` guards `raw/` alone. This module writes the manifests that make a
build citable: a build manifest naming its inputs and its coverage, and a file manifest hashing
every artifact, so a consumer can tell one build from another without diffing gigabytes.

## The version is 5.5.0

Release 5.5.0 adds exhaustive VDPV emergence and longitudinal patient lineage-group annotations
across all non-engineered poliovirus VDPV records (`vdpv_lineage_group` and
`vdpv_lineage_group_status`, appended as columns 27-28 of the canonical table under `R-LINEAGE-1`
and `R-LINEAGE-STATUS-1`), backed by schema-validated `registry/vdpv_lineage_groups.tsv` (357
active groups) and `registry/vdpv_lineage_reconciliation.tsv` (2,752 reconciled Stage 1 + Stage 2
VDPV records: 2,523 grouped, 220 singleton, and 9 honestly unresolved — 8 non-VP1/<250-nt fragments
plus 1 verified deposit-swap anomaly `KX162715`),
plus their exported `audit/vdpv_lineage_groups.tsv.gz` and
`audit/vdpv_lineage_reconciliation.tsv.gz` views. It also lands `R-DATE-2` /
`R-DATE-PRECISION-2` 1.1.0 (enforcing GenBank `Direct Submission` year ceilings, `city_case_year`,
and false-positive token/note guards across 129 collection-date transitions, including 4 Amish
community `2005` overrides and 1 Israel `OR537386` `2022` typo fix) and 461 curated classification/
construct hygiene and peer-reviewed promotion overrides (with 21 conflicting prior ledger overrides
explicitly superseded). No new GenBank sequences are pulled and the carried MSA alignment artifacts
are unchanged.

## Release 5.4.0 history

Release 5.4.0 closes the 3.0.0/4.0.0 poliovirus `virus_type` regression (`R-TYPE-2` 1.0.0 → 1.1.0).
`R-MEMBERSHIP-AA-1` already identified the poliovirus Sabin serotype by capsid amino-acid distance
(<8.0% over at least 50 compared capsid codons) and passed it to `R-CLASS-2`, while `R-TYPE-2`
never consumed it — leaving 335 poliovirus records blank in `virus_type` relative to 2.4.1 (and 332
dropped from `PV{1,2,3}_unified`, including 146 `cVDPV` records deposited under
`organism_name = Enterovirus C`). Wiring `R-TYPE-2` to consume `view.serotype_evidence` (and
retiring 14 placeholder `confirmed_serotype = unknown` rows on full-length CAVA vaccine patent
genomes `LY501104`–`LY501110` and `LZ216099`–`LZ216105`) recovers 324 `virus_type` cells (`PV1`
+92, `PV2` +145, `PV3` +87; 100% agreement with 2.4.1 on the 322 shared records, zero other
canonical columns changed) and restores all 322 shared capsid-bearing poliovirus records to
`PV1_unified` (4,333 → 4,425), `PV2_unified` (3,791 → 3,936), and `PV3_unified` (1,597 → 1,684).

## Release 5.0.0 history

Release 5.0.0 retires the 2.4.1 inheritance. Two things make it major rather than minor, and both
are visible to a consumer who changes nothing:

* **`sequence_scope` goes empty → populated on all 24,305 rows.** 3.0.0 blanked it because the
  determinant was believed to be coverage geometry, which `derive/evidence.py` measured and could
  not reproduce. It is not geometry: it is the record's own annotation and definition line, and
  `R-SCOPE-2` (`derive/scope.py`) reproduces 2.4.1's column on **0 differing cells** across the
  24,296 rows the two releases share.
* **The carve loses three rows, 24,308 → 24,305.** `FV537075/76/77` are carve-excluded by curator
  decision. Every alignment artifact moves with it (`align/contract.py`).

Also recovered from declared inputs, none of it new science and all of it verified cell-for-cell
against the 2.4.1 fixture in `releases/2.4.1/`:

* **1,761 `collection_date` cells** from surveillance identifiers (`derive/date_identifiers.py`,
  21 naming conventions, `R-DATE-YEAR-FROM-ID-1`). The docs blamed a vanished archival stage; the
  values were in `/strain`, `/isolate` and the definition line all along.
* **427 `virus_type` cells** from the definition line (`R-TYPE-2` widened), plus 80 specimen, 53
  stream and 82 origin cells from pattern and division branches that had never fired.
* **187 new ledger rows** (4,713 → 4,900): 172 projecting the `origin_unknown` curation, 5 serotype
  relabels, 3 carve exclusions and 7 `engineered_or_construct` adjudications — six ratified
  2026-08-14 and `DQ205099` on 2026-08-16, all seven records R-CONSTRUCT-2's two structural tests
  cannot reach.

Two correctness fixes move shipped values. `compare_vp1` no longer counts an ambiguity code as a
mismatch, so divergence is measured over unambiguous sites only; and a depositor's `cVDPV`/`iVDPV`
attestation now survives a Sabin-like measurement, because the depositor is asserting transmission
the sequence alone cannot show. The alignment layer drops codon columns no record sequenced
(`align/codon.drop_unsequenced_codon_columns`), which discards zero unambiguous nucleotides and
narrows `NPEV_unified`'s CDS from 14,598 columns to 7,503.

What is *not* fixed here: `final/audit/sequence_evidence.tsv.gz` still has no producer, waiting on
the deferred EV reference-panel pass, and `docs/classification-migration-gap.md` still records 518
`poliovirus_classification` differences against 2.4.1, 469 of them declines rather than
disagreements.

Release 4.1.0 is a curation-only patch on 4.0.0's line: thirteen accession-level
`poliovirus_classification` decisions landed in `registry/decisions.tsv`, and nothing else moved. No
rule, no threshold, no column semantics — `AY563379` becomes `VDPV`, the four `KR8170*` records of
the 28-year immunodeficient-shedder series become `iVDPV`, `CS406483` and its byte-identical twin
`PU749298` become `engineered/lab` (the tier now says what `engineered_or_construct=TRUE` already
said), the four `OR2086*` Uganda AFP records become `chimera` as accession-level overrides rather
than the reverted generalized recombinant rule, and `AF065158` and `AB467472` are confirmed `wild`
against the papers that could have been read the other way. Eleven cells change value and two are
recorded confirmations of the value the divergence band already reaches. Minor rather than patch
because a consumer's existing query returns a different classification for eleven accessions, which
is a data change even though no code moved.

Release 4.0.0 shipped the accumulated 3.0.0-3.3.0 line below as one major bump, for two reasons.
First, it is the release at which reconciliation against the hand-curated 2.4.1 baseline is complete
in the sense this pipeline can make that claim: every one of the remaining
`poliovirus_classification` differences is categorized rather than merely counted (see
`docs/classification-migration-gap.md`), 97.8% of the shared carve agrees, and the residue is either
an epidemiological judgement no sequence property carries or a named, reverted attempt (chimera
detection) rather than an unexplained gap. Second, this is the version reference multiple-sequence
alignments ship under — not yet in this build, but the version number is reserved for that pairing
rather than incrementing again once they land.

Release 3.0.0 was the major break within that accumulated line. Three properties of it were
incompatible with 2.4.1 for anyone reading the columns; 5.0.0 closes the second:

* `engineered_or_construct` moves TRUE to FALSE on 502 records, because 2.4.1's predicate matched
  the database division code as free text and reported where a sequence was deposited;
* `sequence_scope` was **empty**, where 2.4.1 filled all 24,301 rows. 5.0.0 fills it again, from the
  determinant 3.0.0 had misidentified;
* about 3,400 `poliovirus_classification` cells and 2,200 `virus_type` cells are blank-because-
  undetermined, where 2.4.1 filled them from inputs this pipeline does not have. 5.0.0 recovers 427
  of the `virus_type` cells; the classification residue is 518 differences, 469 of them declines.

3.1.0 added one thing: `R-MEMBERSHIP-AA-1` now decides carve membership for records whose GenBank
lineage does not name the `Enterovirus` genus, so the row set is 24,308 rather than 24,285. That is
23 rows *added* and none removed, and no column semantics change — a consumer's existing queries
return the same answers for the same accessions. Hence a minor bump.

The 23 are the honest consequence of measuring rather than assuming. 15 of them are records 2.4.1
carves and 3.0.0 could not reach, which was 3.0.0's largest declared gap. The other 8 are records
2.4.1 does *not* carve and the declared rule says it should: six are byte-identical to a record the
release already carves, and two are poliovirus capsid by the catalog's own amino-acid threshold.
`derive/metadata.UNDECLARED_EXCLUSIONS` names all eight — it holds nine, the ninth being
`AF326751.2`, which the genus predicate rather than the membership rule reaches — and
`audit/membership_rescue.tsv` shows the distance or the twin that admitted each one.

Two records remain outside: `E00765.1` and `E01571.1`, which sit in the rule's undecided 8-15% band.

3.2.0 added two more things, both additive in the same sense.

**A curated classification now entails poliovirus membership.** A curator asserting
`classification=cVDPV` has asserted a poliovirus, because that vocabulary is poliovirus-only —
there is no non-polio reading of `cVDPV` or `nOPV-L`. The precedence check in `derive/partition.py`
tested the organism name before the ledger, so 259 records whose organism name is `Enterovirus C`
or `Enterovirus coxsackiepol` (the polio-*containing* species, hence uninformative on its own)
declined `virus_group`, and then declined `poliovirus_classification` for "following" a partition
that a paper-based judgement in the ledger had already settled. All 259 fill `virus_group`,
`curation_status` and `poliovirus_classification`, all 259 land on the value 2.4.1 already ships,
and none was filled before.

**Two audit views the build could already produce were written.** `audit/rules.tsv.gz`
reproduces `final/audit/rules.tsv.gz` byte-for-byte, and the divergence measurement R-CLASS-2
decides `poliovirus_classification` from — previously computed on every build and discarded once
the verdict was recorded — got its own audit view. Both were new files; no existing column or file
changed shape.

3.3.0 adds one more, to the same rule and the same view. **A capsid (P1: VP4-VP2-VP3-VP1)
nucleotide fallback for records VP1 alone cannot reach.** 1,911 carved, name-serotyped records have
no usable VP1; `derive/evidence.compare_capsid_nt` measures divergence over the whole capsid
instead, over the same published thresholds — the same VP1-first / P1-fallback precedence
the upstream sequence classifier states outright. 148 records newly resolve, all agreeing with the
shipped classification wherever 2.4.1 has one to compare against, which is why `audit/
classification_divergence.tsv.gz` carries that name rather than `vp1_divergence.tsv.gz`: a `basis`
column now names which region decided each row.

The fallback needed a guard VP1 does not. VP1 in poliovirus has no indels relative to Sabin — a
measured fact, and the reason an ungapped single-offset comparison is exact there — but that fact
does not extend to VP4, VP2 or VP3. Two records surfaced this directly: a run of mismatches at the
unrelated-sequence rate beginning at one exact position, resolved by shifting the query one
nucleotide from that point on. A real indel in a coding, replicating poliovirus genome must be a
multiple of three to preserve the reading frame, so a one-nucleotide break is a single bad base
call in the deposit, not biology. `derive/evidence.py` declines the whole comparison when any
150 nt chunk of it deviates from the window's own divergence by more than a measured floor — the
three broken windows this found sit at 21.5, 21.8 and 55.2 percentage points of internal deviation;
the next-highest genuine one sits at 8.1.

`docs/classification-migration-gap.md` accounts for every one of the 2,011 remaining differences
from 2.4.1's `poliovirus_classification` by category — mostly epidemiological attribution (`cVDPV`
vs `iVDPV` vs `wild`) that no property of a sequence carries, which is why this pipeline still ships
`VDPV` or blank rather than guessing.

## Why the manifest names hashes rather than a git sha

A git sha identifies a checkout, not the data. What determines this build is three inputs — the
frozen archive, the decision ledger and the rule catalog — plus the code. All four are hashed here,
so two builds can be compared for equality without either tree being present, and a difference
points at *which* of the four moved.

There is no git sha at all, and that started as a constraint and ended as the better design.
Reading `.git` is refused under `--guard-inputs` in a git worktree, where `.git` points at
`<main repo>/.git/worktrees/<name>/` and really is outside the clone. But a commit would have been
the weaker stamp anyway: it covers documentation and test edits that cannot change an artifact, and
misses uncommitted ones that can.

## What is deliberately absent

No wall-clock timestamp. A date in a hashed artifact makes the same inputs produce different bytes
tomorrow, which would destroy the one property that makes a rebuild checkable. The release is
identified by its inputs and its commit, both of which are facts about the build rather than about
when it happened.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

from enterovirus_genbank_curated.contracts import (
    CANONICAL_COLUMNS,
    DECISIONS_LEDGER_PATH,
    LINEAGE_GROUPS_PATH,
    LINEAGE_RECONCILIATION_PATH,
    ContractError,
    sha256_file,
)
from enterovirus_genbank_curated.derive.metadata import PENDING_COLUMNS, TRANSPORTED_COLUMNS
from enterovirus_genbank_curated.export.source import deterministic_text_writer, write_tsv
from enterovirus_genbank_curated.registry.rules import RULES_CATALOG_PATH

RELEASE_VERSION = "5.5.0"
SCHEMA_VERSION = "2.4.1"
BASELINE_RELEASE = "2.4.1"

BUILD_MANIFEST_RELATIVE = "audit/build_manifest.json"
FILE_MANIFEST_RELATIVE = "audit/release_file_manifest.tsv"
FILE_MANIFEST_COLUMNS = ("path", "hash_scope", "sha256", "authoritative", "notes")
FILE_BYTES = "file_bytes"

# Every artifact this build writes, declared rather than discovered. The manifest writer used to
# `rglob` its destination, which was harmless while the destination was always an empty scratch
# directory and wrong the moment the build was pointed at `final/`: it would have hashed the carried
# alignment layer, the source layer and a stray `.DS_Store` into a manifest claiming they were this
# build's output. Declaring the list also turns a writer that silently stopped emitting something
# into a failed build rather than a shorter manifest.
BUILD_ARTIFACT_RELATIVES = (
    "alignments/reference_region_coordinates.tsv",
    "audit/build_manifest.json",
    "audit/classification_divergence.tsv.gz",
    "audit/decision_applications.tsv.gz",
    "audit/membership_rescue.tsv",
    "audit/projection_provenance.tsv.gz",
    "audit/record_disposition.tsv.gz",
    "audit/rules.tsv.gz",
    "audit/vdpv_lineage_groups.tsv.gz",
    "audit/vdpv_lineage_reconciliation.tsv.gz",
    "canonical/metadata_transport_coverage.json",
    "canonical/sequence_metadata.tsv.gz",
    "canonical/sequence_metadata_transport.tsv.gz",
    "canonical/sequence_metadata_vouched.tsv.gz",
    "canonical/sequences.fasta.gz",
    "curation/curation_queue.tsv",
    "dictionaries/audit_data_dictionary.tsv",
    "dictionaries/canonical_data_dictionary.tsv",
    "dictionaries/controlled_vocabularies.tsv",
    "dictionaries/source_schema_dictionary.tsv",
)


def code_digest(repository_root: Path) -> str:
    """One digest over every `.py` file under `src/`, identifying the code that produced the build.

    This replaces the git sha an earlier draft recorded, and the replacement is not a workaround.
    Reading `.git` fails under `--guard-inputs` in a git worktree, where `.git` is a pointer to
    `<main repo>/.git/worktrees/<name>/` and really is outside the clone — and the guard records the
    *attempt*, so catching the error is not enough; the read must not happen.

    It is also the better stamp. A commit identifies a checkout, including changes to documentation
    and tests that cannot alter an artifact, and says nothing about uncommitted edits. This says
    exactly what it means: these bytes of code, over the inputs hashed beside it, produce this
    release.
    """
    digest = hashlib.sha256()
    for path in sorted((repository_root / "src").rglob("*.py")):
        digest.update(path.relative_to(repository_root).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def column_coverage(
    rows: Sequence[Mapping[str, str]], provenance: Iterable[Mapping[str, str]]
) -> dict[str, dict[str, object]]:
    """Per canonical column: how it was reached, how many cells it filled, how many it declined.

    This is the block that makes a partial release honest rather than merely incomplete. A blank
    cell in the table cannot say whether a rule chose blank or declined; here the two are separate
    numbers, and `declined` counts the cells whose value a curator still owes.
    """
    declined: dict[str, int] = {}
    rules: dict[str, set[str]] = {}
    for row in provenance:
        field = row["canonical_field"]
        rules.setdefault(field, set()).add(row["winning_rule_id"])
        if row["unresolved_reason"]:
            declined[field] = declined.get(field, 0) + 1

    coverage: dict[str, dict[str, object]] = {}
    for column in CANONICAL_COLUMNS:
        filled = sum(1 for row in rows if row[column])
        # `locality` is both: `derive/metadata.py` fills it from `/geo_loc_name` and
        # R-GEO-LOCALITY-2 projects the same closed-form rule with provenance. Reporting only one of
        # the two would make a reader think the other did not happen.
        if column in TRANSPORTED_COLUMNS and column in rules:
            source = "transported_and_projected"
        elif column in TRANSPORTED_COLUMNS:
            source = "transported"
        elif column in rules:
            source = "projected"
        else:
            source = "pending"
        entry: dict[str, object] = {
            "source": source,
            "filled": filled,
            "blank": len(rows) - filled,
            "declined": declined.get(column, 0),
        }
        if column in rules:
            entry["rules"] = sorted(rules[column])
        if column in PENDING_COLUMNS:
            entry["pending_reason"] = PENDING_COLUMNS[column]
        coverage[column] = entry
    return coverage


def write_release_manifests(
    output_dir: Path,
    repository_root: Path,
    *,
    rows: Sequence[Mapping[str, str]],
    provenance: Sequence[Mapping[str, str]],
    row_counts: Mapping[str, int],
    application_tally: Mapping[str, int],
    raw_input: Mapping[str, object],
) -> dict[str, str]:
    """Write the build manifest, then hash every artifact into the file manifest.

    Order matters: the file manifest covers the build manifest, so the build manifest is written
    first. Nothing hashes the file manifest itself — a file cannot contain its own digest — and that
    is stated in its own `notes` column rather than left for a reader to notice.
    """
    coverage = column_coverage(rows, provenance)
    empty = sorted(name for name, entry in coverage.items() if entry["filled"] == 0)
    undeclared = [name for name in empty if name not in PENDING_COLUMNS]
    if undeclared:
        raise ContractError(
            f"refusing to stamp a release whose columns {undeclared} are empty without a declared "
            f"reason; add them to PENDING_COLUMNS or find out why they emptied"
        )

    manifest = {
        "release_version": RELEASE_VERSION,
        "schema_version": SCHEMA_VERSION,
        "baseline_release": BASELINE_RELEASE,
        "derivation": (
            "Rebuilt from raw/sequence.gb.zip and registry/ alone, by the rules in "
            "registry/rules.json. No curated master, no network, no path outside the clone, and no "
            "read of final/, which is the comparison target."
        ),
        "code_sha256": code_digest(repository_root),
        "inputs": {
            # Both hashes the parity spec declares, because they answer different questions: the
            # archive hash identifies the file in the clone, the uncompressed hash identifies the
            # GenBank text, and a re-zip with a different compressor changes only the first.
            "raw_archive_sha256": raw_input["archive_sha256"],
            "raw_uncompressed_sha256": raw_input["uncompressed_sha256"],
            "raw_record_count": raw_input["record_count"],
            "decisions_sha256": sha256_file(repository_root / DECISIONS_LEDGER_PATH),
            "rules_sha256": sha256_file(repository_root / RULES_CATALOG_PATH),
            "vdpv_lineage_groups_sha256": sha256_file(repository_root / LINEAGE_GROUPS_PATH),
            "vdpv_lineage_reconciliation_sha256": sha256_file(
                repository_root / LINEAGE_RECONCILIATION_PATH
            ),
        },
        "row_counts": dict(row_counts),
        "decision_applications": dict(application_tally),
        "completeness": {
            "canonical_columns": len(CANONICAL_COLUMNS),
            "transported": len(TRANSPORTED_COLUMNS),
            "projected": sum(
                1 for e in coverage.values() if str(e["source"]).endswith("projected")
            ),
            "pending": sorted(PENDING_COLUMNS),
            "columns_with_declined_cells": {
                name: entry["declined"]
                for name, entry in sorted(coverage.items())
                if entry["declined"]
            },
            "reading_a_blank_cell": (
                "A blank is not a claim that the value is absent in nature. It is either a value a "
                "rule chose (a locality that would repeat admin1) or a cell no rule could decide. "
                "audit/projection_provenance.tsv.gz carries unresolved_reason per cell and "
                "curation/curation_queue.tsv groups the undecided ones into questions."
            ),
        },
        "column_coverage": coverage,
    }
    path = output_dir / BUILD_MANIFEST_RELATIVE
    path.parent.mkdir(parents=True, exist_ok=True)
    with deterministic_text_writer(path) as handle:
        handle.write(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")

    entries = []
    for relative in BUILD_ARTIFACT_RELATIVES:
        artifact = output_dir / relative
        if not artifact.is_file():
            raise ContractError(
                f"refusing to stamp a release missing its own declared artifact {relative}"
            )
        entries.append(
            {
                "path": relative,
                "hash_scope": FILE_BYTES,
                "sha256": sha256_file(artifact),
                "authoritative": "TRUE",
                "notes": "",
            }
        )
    entries.append(
        {
            "path": FILE_MANIFEST_RELATIVE,
            "hash_scope": "self",
            "sha256": "",
            "authoritative": "TRUE",
            "notes": "this file; a manifest cannot carry its own digest",
        }
    )
    write_tsv(output_dir / FILE_MANIFEST_RELATIVE, FILE_MANIFEST_COLUMNS, entries)
    return {entry["path"]: entry["sha256"] for entry in entries}
