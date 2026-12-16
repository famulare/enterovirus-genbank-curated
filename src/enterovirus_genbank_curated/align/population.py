"""Derive each alignment's row set and family directly from the canonical metadata.

An artifact's membership is a filter over `virus_group` / `virus_type` and nothing else, making
1-to-1 agreement with `final/canonical/` true by construction. Every aligned record enters the
unified `"backbone"` tier (the legacy 2.4.1 `sequence_evidence.tsv.gz` backbone-vs-addon
heuristic has been retired).
"""

from __future__ import annotations

import gzip
import hashlib
from dataclasses import dataclass
from pathlib import Path

from enterovirus_genbank_curated.align import contract
from enterovirus_genbank_curated.contracts import ContractError
from enterovirus_genbank_curated.oracle.release import read_tsv_gz


@dataclass(frozen=True)
class AlignedRecord:
    """One row of one alignment, before any aligner has seen it."""

    accession: str  # version-stripped; this is the alignment row id
    version: str
    virus_group: str
    virus_type: str
    family: str
    tier: str  # "backbone" | "addon"
    sequence: str
    length_nt: int

    @property
    def type_sort_key(self) -> str:
        """Sort key and display label for row order.

        A blank `virus_type` takes the sentinel for its *group*: `PV?` for poliovirus, `unknown` for
        non-polio. Using one sentinel for both would label 877 non-polio rows `PV?` and so assert
        they are poliovirus.
        """
        if self.virus_type:
            return self.virus_type
        return contract.BLANK_TYPE_SENTINEL_BY_GROUP[self.virus_group]


@dataclass(frozen=True)
class AlignmentPopulation:
    spec: contract.AlignmentSpec
    records: tuple[AlignedRecord, ...]

    @property
    def accessions(self) -> frozenset[str]:
        return frozenset(record.accession for record in self.records)

    def digest(self) -> str:
        """sha256 over the sorted row ids.

        Pins the population independently of any alignment content, which is the property this whole
        exercise is about: a provenance file carrying this can be checked for the right *membership*
        without re-running an aligner.
        """
        joined = "\n".join(sorted(self.accessions))
        return hashlib.sha256(joined.encode("utf-8")).hexdigest()

    def tier_counts(self) -> dict[str, int]:
        counts = {"backbone": 0, "addon": 0}
        for record in self.records:
            counts[record.tier] += 1
        return counts

    def family_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for record in self.records:
            counts[record.family] = counts.get(record.family, 0) + 1
        return dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))

    def type_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for record in self.records:
            counts[record.type_sort_key] = counts.get(record.type_sort_key, 0) + 1
        return dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))


def base_accession(accession: str) -> str:
    """Strip the `.N` version suffix. Alignment row ids are version-free, as upstream's were."""
    return accession.split(".", 1)[0]


def _indexed(header: list[str], rows: list[list[str]], label: str) -> dict[str, dict[str, str]]:
    missing = {contract.ACCESSION, contract.VERSION} - set(header)
    if missing:
        raise ContractError(f"{label} is missing required columns {sorted(missing)}")
    out: dict[str, dict[str, str]] = {}
    for row in rows:
        record = dict(zip(header, row, strict=False))
        key = base_accession(record[contract.ACCESSION])
        if key in out:
            raise ContractError(f"{label} has two rows for {key}; membership would be ambiguous")
        out[key] = record
    return out


def load_sequences(path: Path) -> dict[str, str]:
    """Read `sequences.fasta.gz` into {version-stripped accession: uppercase sequence}."""
    sequences: dict[str, str] = {}
    current: str | None = None
    chunks: list[str] = []
    try:
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            for line in handle:
                line = line.rstrip("\n")
                if line.startswith(">"):
                    if current is not None:
                        sequences[current] = "".join(chunks).upper()
                    current = base_accession(line[1:].split()[0])
                    if current in sequences:
                        raise ContractError(f"{path} has two records for {current}")
                    chunks = []
                elif line:
                    chunks.append(line)
    except OSError as exc:
        raise ContractError(f"cannot read {path}: {exc}") from exc
    if current is not None:
        sequences[current] = "".join(chunks).upper()
    if not sequences:
        raise ContractError(f"{path} contains no records")
    return sequences


def load_all_records(repository_root: Path) -> dict[str, AlignedRecord]:
    """Build every canonical record once, shared by all six alignment artifacts."""
    header, rows = read_tsv_gz(repository_root / contract.CANONICAL_METADATA)
    metadata = _indexed(header, rows, contract.CANONICAL_METADATA)
    sequences = load_sequences(repository_root / contract.CANONICAL_FASTA)

    records: dict[str, AlignedRecord] = {}
    for key, row in metadata.items():
        sequence = sequences.get(key)
        if sequence is None:
            raise ContractError(
                f"{key} is in {contract.CANONICAL_METADATA} but not "
                f"{contract.CANONICAL_FASTA}; the population would not be 1-to-1"
            )
        declared_length = int(row[contract.SEQUENCE_LENGTH_NT])
        if len(sequence) != declared_length:
            raise ContractError(
                f"{key} is {len(sequence)} nt in {contract.CANONICAL_FASTA} but "
                f"{contract.SEQUENCE_LENGTH_NT} declares {declared_length}"
            )
        actual_sha = hashlib.sha256(sequence.encode("ascii")).hexdigest()
        if actual_sha != row[contract.SEQUENCE_SHA256]:
            raise ContractError(
                f"{key} sequence sha256 {actual_sha} does not match "
                f"{contract.SEQUENCE_SHA256} {row[contract.SEQUENCE_SHA256]}"
            )
        virus_group = row[contract.VIRUS_GROUP]
        if virus_group not in contract.BLANK_TYPE_SENTINEL_BY_GROUP:
            raise ContractError(
                f"{key} has unknown {contract.VIRUS_GROUP}={virus_group!r}"
            )
        virus_type = row[contract.VIRUS_TYPE]
        records[key] = AlignedRecord(
            accession=key,
            version=row[contract.VERSION],
            virus_group=virus_group,
            virus_type=virus_type,
            family=contract.family_of(virus_type),
            tier="backbone",
            sequence=sequence,
            length_nt=declared_length,
        )
    return records


def select(records: dict[str, AlignedRecord], spec: contract.AlignmentSpec) -> AlignmentPopulation:
    """Filter the shared record set down to one artifact, in declared row order."""
    wanted_groups = set(spec.population.virus_groups)
    wanted_types = spec.population.virus_types
    chosen = [
        record
        for record in records.values()
        if record.virus_group in wanted_groups
        and (wanted_types is None or record.virus_type in wanted_types)
    ]
    chosen.sort(key=lambda record: (record.type_sort_key, record.accession))
    return AlignmentPopulation(spec=spec, records=tuple(chosen))


def load_population(repository_root: Path, name: str) -> AlignmentPopulation:
    try:
        spec = contract.ARTIFACTS[name]
    except KeyError:
        raise ContractError(
            f"unknown alignment {name!r}; declared: {sorted(contract.ARTIFACTS)}"
        ) from None
    return select(load_all_records(repository_root), spec)


def load_populations(repository_root: Path) -> dict[str, AlignmentPopulation]:
    records = load_all_records(repository_root)
    return {name: select(records, spec) for name, spec in contract.ARTIFACTS.items()}
