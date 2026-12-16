"""Tests for external-anchor published-release verification (`evgc verify-release`)."""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

import pytest

from enterovirus_genbank_curated.contracts import ContractError, sha256_file
from enterovirus_genbank_curated.export.release import FILE_MANIFEST_RELATIVE
from enterovirus_genbank_curated.export.source import write_tsv
from enterovirus_genbank_curated.inventory import COLUMNS, verify_release


def _make_git_repo_with_release(tmp_path: Path) -> tuple[Path, str]:
    """Create a minimal git repo with a committed `final/` release and return `(repo, sha)`."""
    repo = tmp_path / "repo"
    final = repo / "final"
    (final / "canonical").mkdir(parents=True)
    (final / "audit").mkdir(parents=True)
    data_file = final / "canonical/sequence_metadata.tsv.gz"
    data_file.write_bytes(b"canonical-payload-v1\n")

    rows = [
        {
            "path": FILE_MANIFEST_RELATIVE,
            "hash_scope": "self",
            "sha256": "",
            "authoritative": "TRUE",
            "notes": "Inventory digest recorded externally",
            "origin": "assembly",
            "check": "external SHA-256",
        },
        {
            "path": "canonical/sequence_metadata.tsv.gz",
            "hash_scope": "file_bytes",
            "sha256": sha256_file(data_file),
            "authoritative": "TRUE",
            "notes": "",
            "origin": "build-metadata",
            "check": "SHA-256",
        },
    ]
    manifest = final / FILE_MANIFEST_RELATIVE
    write_tsv(manifest, COLUMNS, rows)
    manifest_sha = sha256_file(manifest)

    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
    subprocess.run(["git", "add", "final"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "initial release"], cwd=repo, check=True)
    return repo, manifest_sha


def test_verify_release_passes_against_approved_git_rev_and_digest(tmp_path: Path) -> None:
    repo, manifest_sha = _make_git_repo_with_release(tmp_path)
    result = verify_release(
        repo,
        repo / "final",
        approved_rev="HEAD",
        approved_digest=manifest_sha,
        check_build_manifest=False,
    )
    assert result["files_checked"] == 1
    assert result["manifest_sha256"] == manifest_sha


def test_verify_release_refuses_without_external_anchor(tmp_path: Path) -> None:
    repo, _ = _make_git_repo_with_release(tmp_path)
    with pytest.raises(ContractError, match="requires an external anchor"):
        verify_release(repo, repo / "final", check_build_manifest=False)


def test_verify_release_refuses_unavailable_git_rev(tmp_path: Path) -> None:
    repo, _ = _make_git_repo_with_release(tmp_path)
    with pytest.raises(ContractError, match="cannot resolve git revision"):
        verify_release(
            repo, repo / "final", approved_rev="deadbeef1234", check_build_manifest=False
        )


def test_verify_release_catches_data_file_tampering(tmp_path: Path) -> None:
    repo, _ = _make_git_repo_with_release(tmp_path)
    (repo / "final/canonical/sequence_metadata.tsv.gz").write_bytes(b"tampered\n")
    with pytest.raises(ContractError, match="does not match approved manifest"):
        verify_release(repo, repo / "final", approved_rev="HEAD", check_build_manifest=False)


def test_verify_release_catches_simultaneous_file_and_manifest_row_tampering(
    tmp_path: Path,
) -> None:
    """Simultaneously altering BOTH a data file AND its manifest row must fail."""
    repo, manifest_sha = _make_git_repo_with_release(tmp_path)
    tampered_payload = b"tampered-with-recomputed-manifest\n"
    data_file = repo / "final/canonical/sequence_metadata.tsv.gz"
    data_file.write_bytes(tampered_payload)
    new_hash = hashlib.sha256(tampered_payload).hexdigest()

    # Rewrite the working-tree manifest so it is internally self-consistent with the tamper
    manifest = repo / "final" / FILE_MANIFEST_RELATIVE
    write_tsv(
        manifest,
        COLUMNS,
        [
            {
                "path": FILE_MANIFEST_RELATIVE,
                "hash_scope": "self",
                "sha256": "",
                "authoritative": "TRUE",
                "notes": "Inventory digest recorded externally",
                "origin": "assembly",
                "check": "external SHA-256",
            },
            {
                "path": "canonical/sequence_metadata.tsv.gz",
                "hash_scope": "file_bytes",
                "sha256": new_hash,
                "authoritative": "TRUE",
                "notes": "",
                "origin": "build-metadata",
                "check": "SHA-256",
            },
        ],
    )
    # Must fail against BOTH git-rev anchor and external digest anchor
    with pytest.raises(ContractError, match="differs from approved revision"):
        verify_release(repo, repo / "final", approved_rev="HEAD", check_build_manifest=False)
    with pytest.raises(ContractError, match="does not match --approved-digest"):
        verify_release(
            repo, repo / "final", approved_digest=manifest_sha, check_build_manifest=False
        )


def test_verify_release_catches_missing_and_extra_files(tmp_path: Path) -> None:
    repo, _ = _make_git_repo_with_release(tmp_path)
    extra = repo / "final/canonical/extra.tsv"
    extra.write_text("rogue\n", encoding="utf-8")
    with pytest.raises(ContractError, match="extra="):
        verify_release(repo, repo / "final", approved_rev="HEAD", check_build_manifest=False)
    extra.unlink()
    (repo / "final/canonical/sequence_metadata.tsv.gz").unlink()
    with pytest.raises(ContractError, match="missing="):
        verify_release(repo, repo / "final", approved_rev="HEAD", check_build_manifest=False)


def test_verify_release_rejects_option_injection_and_bad_digests(tmp_path: Path) -> None:
    repo, manifest_sha = _make_git_repo_with_release(tmp_path)
    with pytest.raises(ContractError, match="invalid git revision"):
        verify_release(
            repo, repo / "final", approved_rev="--output=/tmp/pwn", check_build_manifest=False
        )
    with pytest.raises(ContractError, match="64-character hex SHA-256"):
        verify_release(
            repo, repo / "final", approved_digest="not-a-sha", check_build_manifest=False
        )
    # Uppercase digest is normalized cleanly and accepted
    res = verify_release(
        repo,
        repo / "final",
        approved_digest=manifest_sha.upper(),
        check_build_manifest=False,
    )
    assert res["manifest_sha256"] == manifest_sha


def test_cli_verify_release_requires_explicit_anchor(tmp_path: Path) -> None:
    from enterovirus_genbank_curated.cli import main

    repo, _ = _make_git_repo_with_release(tmp_path)
    rc = main(["verify-release", "--repository-root", str(repo), "--skip-build-manifest-check"])
    assert rc == 1


def test_verify_release_rejects_build_manifest_without_inputs(
    tmp_path: Path, repository_root: Path
) -> None:
    import json

    from enterovirus_genbank_curated.export.release import (
        RELEASE_VERSION,
        SCHEMA_VERSION,
        code_digest,
        schema_digest,
    )

    repo, _ = _make_git_repo_with_release(tmp_path)
    bm = repo / "final/audit/build_manifest.json"
    bm.write_text(
        json.dumps(
            {
                "release_version": RELEASE_VERSION,
                "schema_version": SCHEMA_VERSION,
                "schema_sha256": schema_digest(repository_root),
                "code_sha256": code_digest(repository_root),
            }
        )
        + "\n",
        encoding="utf-8",
    )
    manifest = repo / "final" / FILE_MANIFEST_RELATIVE
    rows = [
        {
            "path": FILE_MANIFEST_RELATIVE,
            "hash_scope": "self",
            "sha256": "",
            "authoritative": "TRUE",
            "notes": "Inventory digest recorded externally",
            "origin": "assembly",
            "check": "external SHA-256",
        },
        {
            "path": "audit/build_manifest.json",
            "hash_scope": "file_bytes",
            "sha256": sha256_file(bm),
            "authoritative": "TRUE",
            "notes": "",
            "origin": "build-metadata",
            "check": "SHA-256",
        },
        {
            "path": "canonical/sequence_metadata.tsv.gz",
            "hash_scope": "file_bytes",
            "sha256": sha256_file(repo / "final/canonical/sequence_metadata.tsv.gz"),
            "authoritative": "TRUE",
            "notes": "",
            "origin": "build-metadata",
            "check": "SHA-256",
        },
    ]
    write_tsv(manifest, COLUMNS, rows)
    new_sha = sha256_file(manifest)
    with pytest.raises(ContractError, match="declares no `inputs` object"):
        verify_release(
            repository_root, repo / "final", approved_digest=new_sha, check_build_manifest=True
        )


def test_install_release_rolls_back_when_post_swap_verification_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import importlib.util

    script_path = Path(__file__).resolve().parents[1] / "scripts/install_release.py"
    spec = importlib.util.spec_from_file_location("install_release", script_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    candidate = tmp_path / "stage/candidate"
    (candidate / "final").mkdir(parents=True)
    (candidate / "final/marker.txt").write_text("new-release\n", encoding="utf-8")
    target = tmp_path / "target/final"
    target.mkdir(parents=True)
    (target / "marker.txt").write_text("old-release\n", encoding="utf-8")

    verified_dirs: list[Path] = []

    def fake_verify_raw(_root: Path) -> None:
        return None

    def fake_verify_release(_root: Path, release_dir: Path, **_kwargs) -> dict[str, object]:
        verified_dirs.append(release_dir)
        # Fail on the 3rd call (post-swap verification of `target`)
        if len(verified_dirs) == 3:
            raise ContractError("simulated post-swap failure")
        return {"files_checked": 1, "manifest_sha256": "a" * 64}

    monkeypatch.setattr(mod, "verify_raw_input", fake_verify_raw)
    monkeypatch.setattr(mod, "verify_release", fake_verify_release)

    with pytest.raises(ContractError, match="simulated post-swap failure"):
        mod.install(candidate, target, approved_digest="a" * 64, replace_final=True, root=tmp_path)

    # Verify source, staged copy, and final target were checked in order
    assert len(verified_dirs) == 3
    assert verified_dirs[0] == candidate / "final"
    assert verified_dirs[1].parent.parent == target.parent
    assert verified_dirs[1].parent.name.startswith(".evgc-install-")
    assert verified_dirs[1].name == "final"
    assert verified_dirs[2] == target
    # Previous release must be restored in place and no stray backup left behind
    assert (target / "marker.txt").read_text(encoding="utf-8") == "old-release\n"
    assert not list(target.parent.glob(".evgc-backup-*"))


def test_install_release_standalone_verifies_before_renaming(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import importlib.util

    script_path = Path(__file__).resolve().parents[1] / "scripts/install_release.py"
    spec = importlib.util.spec_from_file_location("install_release", script_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    candidate = tmp_path / "stage/candidate"
    (candidate / "final").mkdir(parents=True)
    (candidate / "raw").mkdir(parents=True)
    target = tmp_path / "installed"

    verified_dirs: list[Path] = []

    monkeypatch.setattr(mod, "verify_raw_input", lambda _root: None)
    monkeypatch.setattr(mod, "_verify_raw_matches_root", lambda _r, _t: None)

    def fake_verify_release(_root: Path, release_dir: Path, **_kwargs) -> dict[str, object]:
        verified_dirs.append(release_dir)
        if len(verified_dirs) == 2:
            raise ContractError("staged copy corrupted")
        return {"files_checked": 1, "manifest_sha256": "a" * 64}

    monkeypatch.setattr(mod, "verify_release", fake_verify_release)

    with pytest.raises(ContractError, match="staged copy corrupted"):
        mod.install(candidate, target, approved_digest="a" * 64, replace_final=False, root=tmp_path)

    # Verify source and staged copy before rename; target must NOT exist
    assert len(verified_dirs) == 2
    assert verified_dirs[0] == candidate / "final"
    assert verified_dirs[1].parent.parent == target.parent
    assert verified_dirs[1].parent.name.startswith(".evgc-target-")
    assert verified_dirs[1].name == "final"
    assert not target.exists()


def test_verify_release_ignores_ds_store_and_rejects_other_hidden_files(
    tmp_path: Path, repository_root: Path
) -> None:
    repo, approved = _make_git_repo_with_release(tmp_path)
    (repo / "final/.DS_Store").write_text("", encoding="utf-8")
    verify_release(
        repository_root, repo / "final", approved_digest=approved, check_build_manifest=False
    )
    (repo / "final/.other").write_text("hidden", encoding="utf-8")
    with pytest.raises(ContractError, match=r"\.other"):
        verify_release(
            repository_root, repo / "final", approved_digest=approved, check_build_manifest=False
        )


def test_verify_release_rejects_symlink_replacing_regular_file(
    tmp_path: Path, repository_root: Path
) -> None:
    repo, approved = _make_git_repo_with_release(tmp_path)
    target = repo / "final/canonical/sequence_metadata.tsv.gz"
    target.unlink()
    target.symlink_to(repo / "final" / FILE_MANIFEST_RELATIVE)
    with pytest.raises(ContractError, match="symlink"):
        verify_release(
            repository_root, repo / "final", approved_digest=approved, check_build_manifest=False
        )


@pytest.mark.parametrize(
    ("change", "pattern"),
    [
        ("duplicate", "duplicate path"),
        ("scope", "unexpected self-scoped"),
        ("path", "file set differs"),
    ],
)
def test_verify_release_rejects_duplicate_and_invalid_manifest_rows(
    tmp_path: Path, repository_root: Path, change: str, pattern: str
) -> None:
    repo, _ = _make_git_repo_with_release(tmp_path)
    manifest = repo / "final" / FILE_MANIFEST_RELATIVE
    lines = manifest.read_text(encoding="utf-8").splitlines(keepends=True)
    # lines[0] is header, lines[1] is FILE_MANIFEST_RELATIVE (self), lines[2] is canonical data row
    if change == "duplicate":
        lines.append(lines[2])
    else:
        old, new = {
            "scope": ("file_bytes", "self"),
            "path": ("canonical/", "../"),
        }[change]
        lines[2] = lines[2].replace(old, new, 1)
    manifest.write_text("".join(lines), encoding="utf-8")
    with pytest.raises(ContractError, match=pattern):
        verify_release(
            repository_root,
            repo / "final",
            approved_digest=sha256_file(manifest),
            check_build_manifest=False,
        )
