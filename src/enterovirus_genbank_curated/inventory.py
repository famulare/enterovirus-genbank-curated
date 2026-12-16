"""Release assembly and external-anchor verification, separate from the guarded producer."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import subprocess
from pathlib import Path

from enterovirus_genbank_curated.contracts import (
    DECISIONS_LEDGER_PATH,
    LINEAGE_GROUPS_PATH,
    LINEAGE_RECONCILIATION_PATH,
    SHA256_RE,
    ContractError,
    load_raw_manifest,
    sha256_file,
)
from enterovirus_genbank_curated.export.release import (
    BUILD_ARTIFACT_RELATIVES,
    BUILD_MANIFEST_RELATIVE,
    DICTIONARIES,
    FILE_MANIFEST_RELATIVE,
    RELEASE_VERSION,
    SCHEMA_VERSION,
    code_digest,
    schema_digest,
)
from enterovirus_genbank_curated.export.review import REVIEW_REGISTER_PATH
from enterovirus_genbank_curated.export.source import write_tsv
from enterovirus_genbank_curated.genbank.parse import TABLE_COLUMNS
from enterovirus_genbank_curated.registry.rules import RULES_CATALOG_PATH

COLUMNS = ("path", "hash_scope", "sha256", "authoritative", "notes", "origin", "check")
SOURCE_FILES = frozenset(
    f"source/{folder}/{name}.{ext}"
    for name in TABLE_COLUMNS
    for folder, ext in (("normalized_tsv", "tsv.gz"), ("parquet", "parquet"))
)
CARRIED_STATIC_FILES = frozenset({"source/genbank_source.duckdb"})
ALIGNMENT_SUFFIXES = (".sto.gz", "_aln.fasta.gz", ".coverage.tsv.gz", ".provenance.json")
ALIGNMENT_NAMES = (
    "EV_unified",
    "NPEV_unified",
    "POLIO_unified",
    "PV1_unified",
    "PV2_unified",
    "PV3_unified",
)
CARRIED_ALIGNMENT_FILES = frozenset(
    f"alignments/{name}{suffix}" for name in ALIGNMENT_NAMES for suffix in ALIGNMENT_SUFFIXES
)
CARRIED_FILES = CARRIED_STATIC_FILES | CARRIED_ALIGNMENT_FILES


def release_origins(carried_origin: str = "carried") -> dict[str, str]:
    """Expected release file paths mapped to their producer origin."""
    files = dict.fromkeys(BUILD_ARTIFACT_RELATIVES, "build-metadata")
    files.update(dict.fromkeys(SOURCE_FILES, "build-source"))
    files[FILE_MANIFEST_RELATIVE] = "assembly"
    for path in sorted(CARRIED_FILES):
        if path in files:
            raise ContractError(f"ambiguous producer for {path}")
        files[path] = carried_origin
    return files


def release_paths(directory: Path) -> set[str]:
    """Walk a release directory, refusing symlinks and special files."""
    found: set[str] = set()

    def walk(folder: Path) -> None:
        if folder.is_symlink() or not folder.is_dir():
            raise ContractError(f"expected a directory at {folder}")
        for path in folder.iterdir():
            if path.is_symlink():
                raise ContractError(f"unexpected symlink at {path}")
            if path.is_dir():
                walk(path)
            elif not path.is_file():
                raise ContractError(f"expected regular file at {path}")
            elif path.name != ".DS_Store":
                found.add(path.relative_to(directory).as_posix())

    walk(directory)
    return found


def inventory_rows(
    directory: Path, *, assembling: bool, carried_origin: str = "carried"
) -> list[dict[str, str]]:
    """Compute manifest rows for every expected artifact in `directory`."""
    producers = release_origins(carried_origin=carried_origin)
    expected = set(producers)
    if assembling:
        expected.remove(FILE_MANIFEST_RELATIVE)
    present = release_paths(directory)
    if present != expected:
        raise ContractError(f"unexpected or missing release paths: {sorted(present ^ expected)}")
    rows: list[dict[str, str]] = []
    for path, origin in sorted(producers.items()):
        is_manifest = path == FILE_MANIFEST_RELATIVE
        digest = "" if is_manifest else sha256_file(directory / path)
        rows.append(
            {
                "path": path,
                "hash_scope": "self" if is_manifest else "file_bytes",
                "sha256": digest,
                "authoritative": "TRUE",
                "notes": "Inventory digest recorded externally" if is_manifest else "",
                "origin": origin,
                "check": "external SHA-256" if is_manifest else "SHA-256",
            }
        )
    return rows


def write_inventory(directory: Path, *, carried_origin: str = "carried") -> str:
    """Write `audit/release_file_manifest.tsv` and return its SHA-256 digest."""
    rows = inventory_rows(directory, assembling=True, carried_origin=carried_origin)
    manifest_path = directory / FILE_MANIFEST_RELATIVE
    write_tsv(manifest_path, COLUMNS, rows)
    return sha256_file(manifest_path)


def parse_manifest_bytes(data: bytes) -> list[dict[str, str]]:
    """Parse and validate a `release_file_manifest.tsv` byte payload."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ContractError(f"manifest is not valid UTF-8: {exc}") from exc
    reader = csv.DictReader(io.StringIO(text), delimiter="\t", strict=True)
    if tuple(reader.fieldnames or ()) != COLUMNS:
        raise ContractError(
            f"invalid manifest columns: {reader.fieldnames}, expected {list(COLUMNS)}"
        )
    rows = list(reader)
    if not rows:
        raise ContractError("release manifest is empty")
    seen_paths: set[str] = set()
    for row in rows:
        path = row["path"]
        if path in seen_paths:
            raise ContractError(f"duplicate path in release manifest: {path}")
        seen_paths.add(path)
    return rows


def _normalize_digest(value: str, *, label: str = "--approved-digest") -> str:
    normalized = value.strip().lower()
    if not SHA256_RE.fullmatch(normalized):
        raise ContractError(f"{label} must be a 64-character hex SHA-256, got {value!r}")
    return normalized


def resolve_git_commit(root: Path, rev: str) -> str:
    """Resolve `rev` safely to a full 40-character commit SHA, refusing option-like strings."""
    if not rev or rev.startswith("-"):
        raise ContractError(f"invalid git revision {rev!r}")
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--verify", "--end-of-options", f"{rev}^{{commit}}"],
            cwd=root,
            capture_output=True,
            check=False,
        )
    except OSError as exc:
        raise ContractError(f"failed to invoke git: {exc}") from exc
    if result.returncode != 0:
        stderr = result.stderr.decode("utf-8", errors="replace").strip()
        raise ContractError(f"cannot resolve git revision {rev!r}: {stderr}")
    return result.stdout.decode("utf-8").strip()


def load_manifest_from_git(root: Path, rev: str) -> bytes:
    """Load `final/audit/release_file_manifest.tsv` from an independent Git revision."""
    commit = resolve_git_commit(root, rev)
    spec = f"{commit}:final/{FILE_MANIFEST_RELATIVE}"
    try:
        result = subprocess.run(
            ["git", "show", spec],
            cwd=root,
            capture_output=True,
            check=False,
        )
    except OSError as exc:
        raise ContractError(f"failed to invoke git: {exc}") from exc
    if result.returncode != 0:
        stderr = result.stderr.decode("utf-8", errors="replace").strip()
        raise ContractError(
            f"cannot load approved manifest from git revision {rev!r} ({spec}): {stderr}"
        )
    return result.stdout


def _verify_build_manifest_consistency(root: Path, release_dir: Path) -> None:
    """Verify `build_manifest.json` matches current package, raw manifest, and registry inputs."""
    bm_path = release_dir / BUILD_MANIFEST_RELATIVE
    if not bm_path.is_file():
        raise ContractError(f"missing build manifest: {bm_path}")
    try:
        bm = json.loads(bm_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ContractError(f"cannot parse {bm_path}: {exc}") from exc
    if not isinstance(bm, dict):
        raise ContractError(f"{bm_path} must contain a JSON object")

    for key, expected in (
        ("release_version", RELEASE_VERSION),
        ("schema_version", SCHEMA_VERSION),
        ("schema_sha256", schema_digest(root)),
        ("code_sha256", code_digest(root)),
    ):
        if bm.get(key) != expected:
            raise ContractError(
                f"{BUILD_MANIFEST_RELATIVE}: {key}={bm.get(key)!r} != expected {expected!r}"
            )

    inputs = bm.get("inputs")
    if not isinstance(inputs, dict):
        raise ContractError(f"{BUILD_MANIFEST_RELATIVE} declares no `inputs` object")

    raw_manifest = load_raw_manifest(root)
    expected_inputs: dict[str, object] = {
        "raw_archive_sha256": raw_manifest["archive_sha256"],
        "raw_uncompressed_sha256": raw_manifest["uncompressed_sha256"],
        "raw_record_count": raw_manifest["record_count"],
        "decisions_sha256": sha256_file(root / DECISIONS_LEDGER_PATH),
        "rules_sha256": sha256_file(root / RULES_CATALOG_PATH),
        "review_register_sha256": sha256_file(root / REVIEW_REGISTER_PATH),
        "vdpv_lineage_groups_sha256": sha256_file(root / LINEAGE_GROUPS_PATH),
        "vdpv_lineage_reconciliation_sha256": sha256_file(root / LINEAGE_RECONCILIATION_PATH),
        "dictionaries": {name: sha256_file(root / name) for name in DICTIONARIES},
    }
    for key, expected in expected_inputs.items():
        if inputs.get(key) != expected:
            raise ContractError(
                f"{BUILD_MANIFEST_RELATIVE}: inputs.{key}={inputs.get(key)!r} != "
                f"expected {expected!r}"
            )


def verify_release(
    root: Path,
    release_dir: Path,
    *,
    approved_rev: str | None = None,
    approved_digest: str | None = None,
    check_build_manifest: bool = True,
) -> dict[str, object]:
    """Verify `release_dir` against an independent approved manifest anchor.

    At least one external anchor (`approved_rev` or `approved_digest`) is required.
    Never falls back to trusting `release_dir`'s own manifest without an external anchor,
    so simultaneous tampering of a data file and its manifest row always fails.
    """
    if not approved_rev and not approved_digest:
        raise ContractError(
            "verify_release requires an external anchor (--approved-rev and/or --approved-digest)"
        )

    expected_digest = (
        _normalize_digest(approved_digest) if approved_digest is not None else None
    )

    manifest_path = release_dir / FILE_MANIFEST_RELATIVE
    if not manifest_path.is_file():
        raise ContractError(f"release manifest is missing: {manifest_path}")
    candidate_manifest_bytes = manifest_path.read_bytes()
    candidate_manifest_sha = hashlib.sha256(candidate_manifest_bytes).hexdigest()

    if approved_rev:
        approved_bytes = load_manifest_from_git(root, approved_rev)
        approved_sha = hashlib.sha256(approved_bytes).hexdigest()
        if expected_digest and approved_sha != expected_digest:
            raise ContractError(
                f"approved git revision {approved_rev!r} manifest sha256 {approved_sha} "
                f"does not match --approved-digest {expected_digest}"
            )
        if candidate_manifest_bytes != approved_bytes:
            raise ContractError(
                f"release manifest at {manifest_path} (sha256 {candidate_manifest_sha}) "
                f"differs from approved revision {approved_rev!r} (sha256 {approved_sha})"
            )
        expected_rows = parse_manifest_bytes(approved_bytes)
        anchor_sha = approved_sha
    else:
        assert expected_digest is not None
        if candidate_manifest_sha != expected_digest:
            raise ContractError(
                f"release manifest sha256 {candidate_manifest_sha} does not match "
                f"--approved-digest {expected_digest}"
            )
        expected_rows = parse_manifest_bytes(candidate_manifest_bytes)
        anchor_sha = expected_digest

    expected_paths = {row["path"] for row in expected_rows}
    present_paths = release_paths(release_dir)
    if present_paths != expected_paths:
        missing = sorted(expected_paths - present_paths)
        extra = sorted(present_paths - expected_paths)
        raise ContractError(
            f"release file set differs from approved manifest: missing={missing}, extra={extra}"
        )

    checked = 0
    for row in expected_rows:
        rel = row["path"]
        if row["hash_scope"] == "self":
            if rel != FILE_MANIFEST_RELATIVE:
                raise ContractError(f"unexpected self-scoped manifest row: {rel}")
            continue
        if row["hash_scope"] != "file_bytes":
            raise ContractError(f"unsupported hash_scope {row['hash_scope']!r} for {rel}")
        actual = sha256_file(release_dir / rel)
        if actual != row["sha256"]:
            raise ContractError(
                f"{rel}: sha256 {actual} does not match approved manifest {row['sha256']}"
            )
        checked += 1

    if check_build_manifest:
        _verify_build_manifest_consistency(root, release_dir)

    return {
        "files_checked": checked,
        "manifest_sha256": anchor_sha,
        "approved_rev": approved_rev or "",
    }


def source_hashes(root: Path, *, approved_rev: str = "HEAD") -> dict[str, str]:
    """Return pinned SHA-256 digests for `build-source` files from the approved git revision."""
    rows = parse_manifest_bytes(load_manifest_from_git(root, approved_rev))
    sources = [r for r in rows if r["origin"] == "build-source"]
    hashes = {r["path"]: r["sha256"] for r in sources}
    if set(hashes) != SOURCE_FILES or len(sources) != len(hashes):
        raise ContractError("source inventory does not match the table contract")
    return hashes
