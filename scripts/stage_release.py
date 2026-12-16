"""Assemble a verified release candidate outside the working checkout."""

from __future__ import annotations

import argparse
import json
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from enterovirus_genbank_curated.contracts import ContractError, sha256_file, verify_raw_input
from enterovirus_genbank_curated.export.release import (
    RELEASE_VERSION,
    SCHEMA_VERSION,
    code_digest,
)
from enterovirus_genbank_curated.inventory import (
    CARRIED_FILES,
    SOURCE_FILES,
    release_paths,
    resolve_git_commit,
    verify_release,
    write_inventory,
)
from enterovirus_genbank_curated.oracle.parity import run_guarded_build

ROOT = Path(__file__).resolve().parents[1]


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=ROOT)


def stage(destination: Path, *, carry_from: str = "HEAD", allow_dirty: bool = False) -> Path:
    destination = destination.resolve()
    if destination.is_relative_to(ROOT):
        raise ContractError("use a new directory outside the checkout")
    if not allow_dirty and git(
        "status",
        "--porcelain",
        "--",
        "src",
        "registry",
        "raw",
        "pixi.lock",
        "scripts/stage_release.py",
    ):
        raise ContractError("commit the code, lockfile, and inputs before staging")

    carry_sha = resolve_git_commit(ROOT, carry_from)
    verify_raw_input(ROOT)

    destination.mkdir(parents=True, exist_ok=False)
    candidate = destination / "candidate"
    final = candidate / "final"
    final.mkdir(parents=True)
    shutil.copytree(ROOT / "raw", candidate / "raw", ignore=shutil.ignore_patterns(".DS_Store"))

    record: dict[str, object] = {
        "release_version": RELEASE_VERSION,
        "schema_version": SCHEMA_VERSION,
        "revision": git("rev-parse", "HEAD").decode().strip(),
        "dirty": allow_dirty,
        "code_sha256": code_digest(ROOT),
        "registry": git("rev-parse", "HEAD:registry").decode().strip(),
        "environment": [platform.platform(), sys.version, sha256_file(ROOT / "pixi.lock")],
        "carry_from": carry_sha,
        "carried_files": sorted(CARRIED_FILES),
        "output": str(candidate),
        "commands": [],
    }

    with tempfile.TemporaryDirectory(dir=destination) as scratch:
        for verb, output in [("build-metadata", final), ("build-source", Path(scratch))]:
            record["commands"].append(
                [
                    sys.executable,
                    "-m",
                    "enterovirus_genbank_curated.cli",
                    verb,
                    "--repository-root",
                    str(ROOT),
                    "--output",
                    str(output),
                    "--guard-inputs",
                ]
            )
            print(verb, flush=True)
            run_guarded_build(ROOT, verb, output)
        produced = release_paths(Path(scratch))
        expected = {name.removeprefix("source/") for name in SOURCE_FILES}
        if produced != expected | {"genbank_source.duckdb"}:
            raise ContractError(f"unexpected source outputs: {sorted(produced ^ expected)}")
        for name in sorted(SOURCE_FILES):
            target = final / name
            target.parent.mkdir(parents=True, exist_ok=True)
            (Path(scratch) / name.removeprefix("source/")).rename(target)

    carried_origin = f"carried@{carry_sha[:12]}"
    for name in sorted(CARRIED_FILES):
        target = final / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(git("cat-file", "blob", f"{carry_sha}:final/{name}"))

    manifest_sha = write_inventory(final, carried_origin=carried_origin)
    verify_release(ROOT, final, approved_digest=manifest_sha, check_build_manifest=True)
    record["manifest_sha256"] = manifest_sha
    (destination / "run.json").write_text(
        json.dumps(record, indent=2) + "\n", encoding="utf-8"
    )
    print(f"staged {RELEASE_VERSION} (schema {SCHEMA_VERSION}) manifest sha256={manifest_sha}")
    return candidate


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument(
        "--carry-from",
        default="HEAD",
        help="Git revision to carry alignments and duckdb from (default: HEAD)",
    )
    parser.add_argument(
        "--allow-dirty",
        action="store_true",
        help="Allow staging from an uncommitted working tree (for local verification only)",
    )
    args = parser.parse_args()
    stage(args.destination, carry_from=args.carry_from, allow_dirty=args.allow_dirty)
