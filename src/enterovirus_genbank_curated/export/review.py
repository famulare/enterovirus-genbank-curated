"""Apply the version-agnostic review register and generate live decision indexes."""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import re
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from enterovirus_genbank_curated.contracts import ContractError
from enterovirus_genbank_curated.derive.partition import (
    BASIS_REVIEW_REGISTER,
    BASIS_UNREVIEWED_DEFAULT,
)
from enterovirus_genbank_curated.export.source import write_tsv

REVIEW_REGISTER_PATH = "registry/review_register.tsv.gz"
REVIEW_REGISTER_COLUMNS = ("version", "curation_status", "inputs_sha256", "reviewed_release")

DECISION_INDEX_PATH = "audit/decision_index.tsv.gz"
DECISION_SOURCES_PATH = "audit/decision_sources.tsv.gz"
REVIEW_OUTCOMES_PATH = "audit/review_outcomes.tsv.gz"
PUBLICATIONS = (DECISION_INDEX_PATH, DECISION_SOURCES_PATH, REVIEW_OUTCOMES_PATH)

DECISION_INDEX_COLUMNS = (
    "decision_id",
    "status",
    "attribution",
    "reason_recorded",
    "citation_count",
    "link_count",
    "ledger_row_sha256",
)
DECISION_SOURCES_COLUMNS = (
    "decision_id",
    "ledger_field",
    "kind",
    "reference",
    "availability",
)
REVIEW_OUTCOMES_COLUMNS = (
    "version",
    "prior_version",
    "inputs_sha256",
    "curation_status",
    "review_basis",
)

_LEGACY_BATCH = "upstream_partition_projection_2026-08-01"
_LEGACY_INHERITED = "releases/2.4.1/canonical/sequence_metadata.tsv.gz"
_CITATION = re.compile(
    r"\bPMIDs?\s*[:#]?\s*(?P<pmid>\d+(?:,\s*\d{5,9}\b)*)"
    r"|\bPMC(?:ID\s*:?\s*(?:PMC)?)?\s*(?P<pmc>\d+)"
    r"|\b(?P<doi>10\.\d{4,9}/[-._;()/:A-Z0-9]+)",
    re.I,
)
_CITATION_FIELDS = ("evidence_reference", "reason", "notes")


def digest(value: object) -> str:
    data = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


@dataclass(frozen=True)
class Review:
    version: str
    inputs_sha256: str
    status: str
    reviewed_release: str = ""


def load_review_register(root: Path) -> dict[str, Review]:
    """Load `registry/review_register.tsv.gz` keyed by unversioned accession."""
    path = root / REVIEW_REGISTER_PATH
    if not path.exists():
        raise ContractError(f"missing required review register: {path}")
    prior: dict[str, Review] = {}
    with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if tuple(reader.fieldnames or ()) != REVIEW_REGISTER_COLUMNS:
            raise ContractError(
                f"{path} header is {reader.fieldnames}, not {list(REVIEW_REGISTER_COLUMNS)}"
            )
        for row in reader:
            version = row["version"]
            accession = version.rsplit(".", 1)[0]
            status = row["curation_status"]
            if accession in prior or status not in {"vouched", "provisional"}:
                raise ContractError(f"invalid or duplicate review register entry for {version}")
            prior[accession] = Review(
                version=version,
                inputs_sha256=row["inputs_sha256"],
                status=status,
                reviewed_release=row["reviewed_release"],
            )
    return prior


def review_statuses_by_version(register: Mapping[str, Review]) -> dict[str, str]:
    """Map version -> registered curation_status for `RecordView` construction."""
    return {entry.version: entry.status for entry in register.values()}


def _decision_links(decision: Mapping[str, str]) -> Iterable[tuple[str, str, str, str]]:
    for field in _CITATION_FIELDS:
        text = decision[field]
        for match in _CITATION.finditer(text):
            kind = match.lastgroup
            assert kind is not None
            if kind == "pmid":
                for number in match[kind].split(","):
                    yield field, "citation", "pmid:" + number.strip(), "unverified"
                continue
            value = match[kind].lower().rstrip(".,;")
            if value.endswith(")") and value.count("(") < value.count(")"):
                value = value[:-1]
            yield field, "citation", f"{kind}:{value}", "unverified"
        if field != "evidence_reference":
            if "2.4.1" in text:
                yield field, "version_mention", "2.4.1", "unresolved"
            continue
        if not text.strip():
            yield field, "missing_reference", "", "missing"
        elif decision["source_artifact"] == _LEGACY_BATCH and text == _LEGACY_INHERITED:
            yield field, "inherited", _LEGACY_INHERITED, "in_repository"
        elif "private repo" in text.lower():
            if "2.4.1" in text:
                yield field, "version_mention", "2.4.1", "unresolved"
            yield field, "private_file", "", "restricted"
        elif "dispositions confirmed by" in text.lower():
            yield field, "curator_observation", "", "ledger_only"
        elif "2.4.1" in text:
            yield field, "version_mention", "2.4.1", "unresolved"
        elif _CITATION.sub("", text).strip(" ;,.()\t"):
            yield field, "unclassified_text", "", "unresolved"


def index_decisions(
    decisions: Mapping[str, Mapping[str, str]],
) -> tuple[list[dict[str, str]], list[dict[str, str]], int]:
    """Generate live `decision_sources` and `decision_index` rows from `registry/decisions.tsv`."""
    sources: list[dict[str, str]] = []
    index: list[dict[str, str]] = []
    total_citations = 0
    for key, decision in sorted(decisions.items()):
        found = sorted(set(_decision_links(decision)))
        citations = {ref for _, kind, ref, _ in found if kind == "citation"}
        total_citations += len(citations)
        for field, kind, ref, availability in found:
            sources.append(
                {
                    "decision_id": key,
                    "ledger_field": field,
                    "kind": kind,
                    "reference": ref,
                    "availability": availability,
                }
            )
        name = decision["confirmed_by"].strip()
        attribution = (
            "missing" if not name else "generic" if name.lower() == "curator" else "recorded"
        )
        index.append(
            {
                "decision_id": key,
                "status": decision["status"],
                "attribution": attribution,
                "reason_recorded": str(bool(decision["reason"].strip())),
                "citation_count": str(len(citations)),
                "link_count": str(len(found)),
                "ledger_row_sha256": digest(decision),
            }
        )
    return sources, index, total_citations


def record_review_inputs(
    row: Mapping[str, str],
    transport_record: Mapping[str, str],
    provenance_sources: Sequence[tuple[str, str, str]],
    linked_decisions: Sequence[Mapping[str, str]],
) -> dict[str, object]:
    """Deterministic fingerprint input for one record's curatorial review."""
    return {
        "transport": dict(transport_record),
        "sources": sorted(provenance_sources),
        "decisions": list(linked_decisions),
        "values": {k: v for k, v in row.items() if k != "curation_status"},
    }


def assess(history: Review | None, version: str, inputs: Mapping[str, object]) -> tuple[str, str]:
    """Carry a review forward only when version and inputs_sha256 match exactly."""
    if history and history.version == version and history.inputs_sha256 == digest(inputs):
        return history.status, "unchanged"
    reason = (
        "new"
        if not history
        else "version_changed"
        if history.version != version
        else "inputs_changed"
    )
    return "provisional", reason


def apply_reviews(
    prior: Mapping[str, Review],
    canonical: list[dict[str, str]],
    transport: Sequence[Mapping[str, str]],
    provenance: list[dict[str, str]],
    ledger: Mapping[str, Mapping[str, str]],
    applications: Sequence[Mapping[str, str]],
) -> list[dict[str, str]]:
    """Reconcile canonical `curation_status` against the committed review register."""
    linked: dict[str, set[str]] = defaultdict(set)
    for item in applications:
        if item.get("accession"):
            linked[item["accession"]].add(item["decision_id"])
    records = {r["version"]: r for r in transport}
    sources: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
    statuses: dict[str, dict[str, str]] = {}
    for cell in provenance:
        version = cell["version"]
        field = cell["canonical_field"]
        if field == "curation_status":
            if version in statuses:
                raise ContractError(f"duplicate curation_status provenance for {version}")
            statuses[version] = cell
        else:
            sources[version].append((field, cell["source_field"], cell["source_value"]))
    if len(records) != len(transport) or records.keys() != statuses.keys():
        raise ContractError("review input versions disagree")

    outcomes: list[dict[str, str]] = []
    for row in canonical:
        version = row["version"]
        accession = row["accession"]
        record = records.pop(version)
        if record["accession"] != accession:
            raise ContractError(f"accession mismatch for {version}")
        inputs = record_review_inputs(
            row,
            record,
            sources[version],
            [ledger[k] for k in sorted(linked[accession])],
        )
        computed = digest(inputs)
        history = prior.get(accession)
        status, reason = assess(history, version, inputs)
        row["curation_status"] = status
        status_cell = statuses[version]
        status_cell["final_value"] = status
        if reason == "unchanged":
            status_cell["evidence_basis"] = BASIS_REVIEW_REGISTER
            status_cell["source_value"] = status
        else:
            status_cell["evidence_basis"] = BASIS_UNREVIEWED_DEFAULT
            status_cell["source_value"] = ""
        outcomes.append(
            {
                "version": version,
                "prior_version": history.version if history else "",
                "inputs_sha256": computed,
                "curation_status": status,
                "review_basis": reason,
            }
        )
    if records:
        raise ContractError("unmatched transported metadata")
    return outcomes


def publish_reviews(
    root: Path,
    output: Path,
    canonical: list[dict[str, str]],
    transport: Sequence[Mapping[str, str]],
    provenance: list[dict[str, str]],
    ledger_rows: Sequence[Mapping[str, str]],
    applications: Sequence[Mapping[str, str]],
    *,
    prior: Mapping[str, Review] | None = None,
    allow_downgrade: bool = False,
) -> dict[str, int]:
    """Generate live decision indexes and review outcomes under `audit/`."""
    ledger = {r["decision_id"]: r for r in ledger_rows}
    if len(ledger) != len(ledger_rows):
        raise ContractError("duplicate ledger key")

    sources, index, total_citations = index_decisions(ledger)
    register = load_review_register(root) if prior is None else prior
    outcomes = apply_reviews(register, canonical, transport, provenance, ledger, applications)
    if not allow_downgrade:
        downgraded = [
            row["version"]
            for row in outcomes
            if row["review_basis"] != "unchanged"
            and (entry := register.get(row["version"].rsplit(".", 1)[0])) is not None
            and entry.status == "vouched"
        ]
        if downgraded:
            raise ContractError(
                f"{len(downgraded)} vouched record(s) would downgrade to provisional "
                f"({downgraded[:5]}); refresh registry/review_register.tsv.gz after review"
            )

    write_tsv(output / DECISION_SOURCES_PATH, DECISION_SOURCES_COLUMNS, sources)
    write_tsv(output / DECISION_INDEX_PATH, DECISION_INDEX_COLUMNS, index)
    outcome_count = write_tsv(output / REVIEW_OUTCOMES_PATH, REVIEW_OUTCOMES_COLUMNS, outcomes)
    return {
        "indexed_decisions": len(index),
        "decision_source_links": len(sources),
        "decision_citation_pairs": total_citations,
        "review_outcomes": outcome_count,
    }


VALID_REVIEW_BASES = frozenset({"unchanged", "new", "version_changed", "inputs_changed"})
VALID_REVIEW_STATUSES = frozenset({"vouched", "provisional"})


def _open_outcomes(path: Path):
    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8", newline="")
    return path.open("rt", encoding="utf-8", newline="")


def refresh_review_register(
    root: Path,
    outcomes_path: Path,
    *,
    release: str,
    vouch: Iterable[str] = (),
    vouch_changed: bool = False,
    allow_removals: bool = False,
    dry_run: bool = False,
) -> dict[str, int]:
    """Update `registry/review_register.tsv.gz` from a build's `audit/review_outcomes.tsv.gz`.

    Validates every outcome row against the current register fail-closed (rejecting stale
    outcomes, inconsistent status/basis pairs, version mismatches on version-qualified `--vouch`
    arguments, and unexpected deletions unless `allow_removals=True`). Preserves untouched rows
    verbatim (keeping their original `reviewed_release`). Changed or new rows are written as
    `provisional` unless explicitly promoted via `vouch` (or previously `vouched` records
    re-vouched after human review via `vouch_changed=True`).
    """
    if not outcomes_path.is_file():
        raise ContractError(f"review outcomes file not found: {outcomes_path}")
    if not release.strip():
        raise ContractError("release version must not be blank")

    register = load_review_register(root)
    # Map accession -> explicitly requested version (or None if bare accession was supplied).
    vouch_requested: dict[str, str | None] = {}
    for raw_item in vouch:
        token = raw_item.strip()
        if not token:
            continue
        if "." in token:
            acc = token.rsplit(".", 1)[0]
            if acc in vouch_requested and vouch_requested[acc] not in (None, token):
                raise ContractError(
                    f"conflicting versioned --vouch entries for {acc}: "
                    f"{vouch_requested[acc]!r} vs {token!r}"
                )
            vouch_requested[acc] = token
        else:
            vouch_requested.setdefault(token, None)

    outcomes: list[dict[str, str]] = []
    seen_accessions: set[str] = set()
    version_by_accession: dict[str, str] = {}
    with _open_outcomes(outcomes_path) as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if tuple(reader.fieldnames or ()) != REVIEW_OUTCOMES_COLUMNS:
            raise ContractError(
                f"{outcomes_path} header is {reader.fieldnames}, "
                f"expected {list(REVIEW_OUTCOMES_COLUMNS)}"
            )
        for row in reader:
            version = row["version"].strip()
            prior_version = row["prior_version"].strip()
            basis = row["review_basis"].strip()
            status = row["curation_status"].strip()
            inputs_sha = row["inputs_sha256"].strip()
            if not version or "." not in version:
                raise ContractError(f"invalid version in {outcomes_path}: {version!r}")
            if basis not in VALID_REVIEW_BASES:
                raise ContractError(f"invalid review_basis for {version}: {basis!r}")
            if status not in VALID_REVIEW_STATUSES:
                raise ContractError(f"invalid curation_status for {version}: {status!r}")
            if basis != "unchanged" and status != "provisional":
                raise ContractError(
                    f"inconsistent outcome for {version}: review_basis={basis!r} "
                    f"must have curation_status='provisional', got {status!r}"
                )
            if not inputs_sha:
                raise ContractError(f"blank inputs_sha256 for {version}")
            accession = version.rsplit(".", 1)[0]
            if accession in seen_accessions:
                raise ContractError(f"duplicate accession in {outcomes_path}: {accession}")
            seen_accessions.add(accession)
            version_by_accession[accession] = version

            # Validate outcome consistency against the current register fail-closed.
            prior = register.get(accession)
            if basis == "new":
                if prior is not None or prior_version:
                    raise ContractError(
                        f"stale outcomes for {version}: marked 'new' but register holds "
                        f"{prior.version if prior else prior_version!r}"
                    )
            elif basis == "unchanged":
                if (
                    prior is None
                    or prior_version != prior.version
                    or prior.version != version
                    or prior.inputs_sha256 != inputs_sha
                    or prior.status != status
                ):
                    raise ContractError(
                        f"stale outcomes for {version}: marked 'unchanged' but does not match "
                        f"current register entry"
                    )
            elif basis == "version_changed":
                if (
                    prior is None
                    or prior_version != prior.version
                    or version == prior.version
                ):
                    raise ContractError(
                        f"stale outcomes for {version}: 'version_changed' inconsistent with "
                        f"current register ({prior.version if prior else 'absent'!r})"
                    )
            else:  # inputs_changed
                if (
                    prior is None
                    or prior_version != prior.version
                    or version != prior.version
                    or inputs_sha == prior.inputs_sha256
                ):
                    raise ContractError(
                        f"stale outcomes for {version}: 'inputs_changed' inconsistent with "
                        f"current register ({prior.version if prior else 'absent'!r})"
                    )
            outcomes.append(row)

    if not outcomes:
        raise ContractError(f"review outcomes file is empty: {outcomes_path}")

    unknown_vouch = sorted(set(vouch_requested) - seen_accessions)
    if unknown_vouch:
        raise ContractError(
            f"--vouch accession(s) not present in {outcomes_path}: {unknown_vouch[:10]}"
        )
    for acc, req_ver in sorted(vouch_requested.items()):
        if req_ver is not None and version_by_accession[acc] != req_ver:
            raise ContractError(
                f"--vouch requested {req_ver!r}, but {outcomes_path} holds "
                f"{version_by_accession[acc]!r}"
            )

    removed_count = len(set(register) - seen_accessions)
    if removed_count > 0 and not allow_removals:
        raise ContractError(
            f"refresh would remove {removed_count} register record(s) absent from {outcomes_path}; "
            f"pass --allow-removals if those exclusions are intentional"
        )

    counts = {
        "total": 0,
        "unchanged": 0,
        "refreshed_vouched": 0,
        "refreshed_provisional": 0,
        "new_provisional": 0,
        "removed": removed_count,
    }
    output_rows: list[dict[str, str]] = []
    for row in outcomes:
        version = row["version"].strip()
        accession = version.rsplit(".", 1)[0]
        basis = row["review_basis"].strip()
        inputs_sha = row["inputs_sha256"].strip()
        prior = register.get(accession)

        # Already-vouched unchanged rows stay untouched even if named in --vouch.
        if basis == "unchanged" and (
            accession not in vouch_requested or (prior is not None and prior.status == "vouched")
        ):
            assert prior is not None
            output_rows.append(
                {
                    "version": prior.version,
                    "curation_status": prior.status,
                    "inputs_sha256": prior.inputs_sha256,
                    "reviewed_release": prior.reviewed_release,
                }
            )
            counts["unchanged"] += 1
        elif accession in vouch_requested or (
            vouch_changed
            and basis in ("version_changed", "inputs_changed")
            and prior is not None
            and prior.status == "vouched"
        ):
            output_rows.append(
                {
                    "version": version,
                    "curation_status": "vouched",
                    "inputs_sha256": inputs_sha,
                    "reviewed_release": release,
                }
            )
            counts["refreshed_vouched"] += 1
        else:
            output_rows.append(
                {
                    "version": version,
                    "curation_status": "provisional",
                    "inputs_sha256": inputs_sha,
                    "reviewed_release": release,
                }
            )
            if basis == "new":
                counts["new_provisional"] += 1
            else:
                counts["refreshed_provisional"] += 1

    output_rows.sort(key=lambda r: r["version"])
    counts["total"] = len(output_rows)
    if not dry_run:
        write_tsv(root / REVIEW_REGISTER_PATH, REVIEW_REGISTER_COLUMNS, output_rows)
    return counts
