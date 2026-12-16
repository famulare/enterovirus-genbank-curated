"""Install a staged release candidate into a target directory with strict hash verification."""

from __future__ import annotations

import argparse
import json
import shutil
import tempfile
from pathlib import Path

from enterovirus_genbank_curated.contracts import (
    ContractError,
    load_raw_manifest,
    sha256_file,
    verify_raw_input,
)
from enterovirus_genbank_curated.inventory import release_paths, verify_release

ROOT = Path(__file__).resolve().parents[1]


def _candidate_digest(candidate: Path, explicit_digest: str | None) -> str:
    if explicit_digest:
        return explicit_digest.strip().lower()
    run_json = candidate.parent / "run.json"
    if not run_json.is_file():
        raise ContractError(
            f"no --approved-digest supplied and {run_json} does not exist"
        )
    data = json.loads(run_json.read_text(encoding="utf-8"))
    digest = data.get("manifest_sha256", "")
    if not isinstance(digest, str) or len(digest) != 64:
        raise ContractError(f"{run_json} declares no valid manifest_sha256")
    return digest.strip().lower()


def _verify_raw_matches_root(root: Path, target_root: Path) -> None:
    """Authenticate `target_root/raw` against `root`'s authoritative `raw/raw_manifest.json`."""
    expected_manifest = load_raw_manifest(root)
    verify_raw_input(target_root, expected_manifest)
    root_raw = root / "raw"
    target_raw = target_root / "raw"
    root_files = release_paths(root_raw)
    target_files = release_paths(target_raw)
    if target_files != root_files:
        raise ContractError(
            f"installed raw/ file set differs from repository raw/: "
            f"missing={sorted(root_files - target_files)}, "
            f"extra={sorted(target_files - root_files)}"
        )
    for rel in sorted(root_files):
        if sha256_file(target_raw / rel) != sha256_file(root_raw / rel):
            raise ContractError(f"installed raw/{rel} differs from repository raw/{rel}")


def install(
    candidate: Path,
    destination: Path,
    *,
    approved_digest: str | None = None,
    replace_final: bool = False,
    root: Path = ROOT,
) -> dict[str, object]:
    """Verify `candidate/final` against its manifest digest, then install and re-verify.

    When `replace_final=True`, `destination` is the target `final/` directory (e.g.
    `ROOT / "final"`) and is replaced via a backup-and-rename swap; the backup is removed only
    after both the swap and post-install verification succeed, and is preserved if rollback fails.
    Otherwise `destination` is a standalone target root receiving `final/` and `raw/` (and when
    `destination` already exists, both `raw/` and `final/` are re-verified against `root` and the
    approved manifest).
    """
    if candidate.is_symlink() or destination.is_symlink():
        raise ContractError("expected real directories, not symlinks")
    source = candidate.resolve()
    target = destination.resolve()
    if source.is_relative_to(target) or target.is_relative_to(source):
        raise ContractError("candidate and destination must be separate directories")

    manifest_sha = _candidate_digest(source, approved_digest)
    source_final = source / "final"
    verify_raw_input(root)
    verify_release(root, source_final, approved_digest=manifest_sha, check_build_manifest=True)

    if replace_final:
        parent = target.parent
        parent.mkdir(parents=True, exist_ok=True)
        staging_dir = Path(tempfile.mkdtemp(prefix=".evgc-install-", dir=parent))
        backup_dir = Path(tempfile.mkdtemp(prefix=".evgc-backup-", dir=parent))
        backup_dir.rmdir()
        moved_existing = False
        swap_verified = False
        try:
            staged_final = staging_dir / "final"
            shutil.copytree(
                source_final, staged_final, ignore=shutil.ignore_patterns(".DS_Store")
            )
            verify_release(
                root, staged_final, approved_digest=manifest_sha, check_build_manifest=True
            )
            if target.exists():
                target.rename(backup_dir)
                moved_existing = True
            staged_final.rename(target)
            result = verify_release(
                root, target, approved_digest=manifest_sha, check_build_manifest=True
            )
            swap_verified = True
        except Exception as exc:
            if moved_existing and backup_dir.exists():
                try:
                    if target.exists():
                        target.rename(staging_dir / "failed")
                    backup_dir.rename(target)
                except OSError as restore_exc:
                    raise ContractError(
                        f"install failed ({exc}) and restoring previous final/ also failed "
                        f"({restore_exc}); previous release is preserved at {backup_dir}"
                    ) from exc
            raise
        finally:
            if swap_verified and backup_dir.exists():
                shutil.rmtree(backup_dir)
            if staging_dir.exists():
                shutil.rmtree(staging_dir)
        return result

    _verify_raw_matches_root(root, source)
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        staging_root = Path(tempfile.mkdtemp(prefix=".evgc-target-", dir=target.parent))
        try:
            for tree in ("raw", "final"):
                shutil.copytree(
                    source / tree,
                    staging_root / tree,
                    ignore=shutil.ignore_patterns(".DS_Store"),
                )
            _verify_raw_matches_root(root, staging_root)
            verify_release(
                root,
                staging_root / "final",
                approved_digest=manifest_sha,
                check_build_manifest=True,
            )
            staging_root.rename(target)
        except Exception:
            if staging_root.exists():
                shutil.rmtree(staging_root)
            raise
    _verify_raw_matches_root(root, target)
    return verify_release(
        root, target / "final", approved_digest=manifest_sha, check_build_manifest=True
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path, help="Staged candidate/ directory")
    parser.add_argument("destination", type=Path, help="Target installation directory")
    parser.add_argument(
        "--approved-digest",
        default=None,
        help="Expected SHA-256 of release_file_manifest.tsv (defaults to ../run.json)",
    )
    parser.add_argument(
        "--replace-final",
        action="store_true",
        help="Replace the target final/ directory in place with backup preservation",
    )
    args = parser.parse_args()
    try:
        summary = install(
            args.candidate,
            args.destination,
            approved_digest=args.approved_digest,
            replace_final=args.replace_final,
        )
        print(
            f"install: PASS ({summary['files_checked']} files verified, "
            f"manifest sha256={summary['manifest_sha256']})"
        )
    except (ContractError, ValueError, OSError) as exc:
        parser.error(str(exc))
