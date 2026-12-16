"""Quoted tree statistics in lineage notes must stay in step with the table.

The failure this exists to prevent, found by review on 2026-12-15: the
single-threaded re-record moved support values and extra-tip counts across the
reconciliation table, and the prose in `notes` kept quoting the old ones. A
by-hand sweep had reported three stale figures. A structural sweep of all 109
claims in both registry tables found sixteen, and only one of them had been
noticed.

A note quotes the record; it does not define it. So this does not demand that
every claim hold — the project's posture is to annotate a historical claim
rather than edit it. What it demands is that no claim drift unnoticed: the
findings are recorded in `docs/v6-note-claim-audit.tsv`, and a claim that goes
stale, or one that gets repaired, fails here until that file is regenerated:

    python scripts/audit_note_claims.py --write
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/audit_note_claims.py"
REPORT = ROOT / "docs/v6-note-claim-audit.tsv"


def test_recorded_note_claims_match_the_registry() -> None:
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--check"],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    assert result.returncode == 0, result.stderr


def test_the_audit_covers_both_registry_tables() -> None:
    sources = {line.split("\t")[1] for line in REPORT.read_text().splitlines()[1:]}
    assert sources == {"groups.notes", "reconciliation.notes"}
