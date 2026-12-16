"""Verify that the committed `final/` release matches the committed code and registries."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from enterovirus_genbank_curated.contracts import (
    DECISIONS_LEDGER_PATH,
    LINEAGE_GROUPS_PATH,
    LINEAGE_RECONCILIATION_PATH,
    sha256_file,
)
from enterovirus_genbank_curated.export.release import (
    BUILD_MANIFEST_RELATIVE,
    RELEASE_VERSION,
    code_digest,
)
from enterovirus_genbank_curated.registry.rules import RULES_CATALOG_PATH


def released_manifest(repository_root: Path) -> dict:
    path = repository_root / "final" / BUILD_MANIFEST_RELATIVE
    assert path.is_file(), (
        f"{path} does not exist, so RELEASE_VERSION {RELEASE_VERSION} names a release that was "
        f"never built. Bumping the constant is not shipping the release."
    )
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def test_the_committed_release_was_built_by_the_committed_code(repository_root: Path) -> None:
    """The determinant that actually drifts. Code changes daily; the archive never does."""
    manifest = released_manifest(repository_root)
    assert manifest["code_sha256"] == code_digest(repository_root), (
        "final/ was built by different code than is in the tree now. Rebuild it before "
        "committing: evgc build-metadata --output final --guard-inputs"
    )


def test_the_committed_release_was_built_from_the_committed_registry(
    repository_root: Path,
) -> None:
    """Separated from the code check so a failure says *which* determinant moved.

    A ledger edit and a code edit need the same remedy but mean different things: one is new
    curation, the other is new logic, and a single combined assertion would not say which.
    """
    manifest = released_manifest(repository_root)
    assert manifest["inputs"]["decisions_sha256"] == sha256_file(
        repository_root / DECISIONS_LEDGER_PATH
    ), f"the decision ledger has changed since final/ ({RELEASE_VERSION}) was built"
    assert manifest["inputs"]["rules_sha256"] == sha256_file(
        repository_root / RULES_CATALOG_PATH
    ), f"the rule catalog has changed since final/ ({RELEASE_VERSION}) was built"
    assert manifest["inputs"]["vdpv_lineage_groups_sha256"] == sha256_file(
        repository_root / LINEAGE_GROUPS_PATH
    ), f"the VDPV lineage catalog has changed since final/ ({RELEASE_VERSION}) was built"
    assert manifest["inputs"]["vdpv_lineage_reconciliation_sha256"] == sha256_file(
        repository_root / LINEAGE_RECONCILIATION_PATH
    ), f"the VDPV lineage reconciliation has changed since final/ ({RELEASE_VERSION}) was built"


def test_the_release_states_its_own_version(repository_root: Path) -> None:
    """Guards the copy-a-directory mistake, which the hashes above cannot see."""
    manifest = released_manifest(repository_root)
    assert manifest["release_version"] == RELEASE_VERSION


@pytest.mark.slow
def test_every_file_the_release_declares_is_present_and_unaltered(repository_root: Path) -> None:
    """Verify every release file and build manifest against the approved Git revision."""
    from enterovirus_genbank_curated.inventory import verify_release

    verify_release(repository_root, repository_root / "final", approved_rev="HEAD")
