"""Check the tree statistics quoted in lineage notes against the shipped table.

Curated notes quote support values and monophyly claims that the reconciliation
table also records. A re-record moves the table but not the prose, so the two
drift apart silently. This walks every note in both registry tables, resolves
each quoted figure to the tree it names, and compares it with the value the
release ships for that group.

Figures the table does not record -- sub-clade and ancestor-node support, values
carried from the literature -- cannot be checked mechanically. Each is named in
UNSCOPED with its reason, so a new one shows up as a failure rather than passing
unseen. This script only reads the registry.
"""

import argparse
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GROUPS = ROOT / "registry/vdpv_lineage_groups.tsv"
RECONCILIATION = ROOT / "registry/vdpv_lineage_reconciliation.tsv"
REPORT = ROOT / "docs/v6-note-claim-audit.tsv"

HEADER = ("group", "source", "quoted", "verdict", "recorded", "scope")

TREES = {
    "primary": ("primary_tree_extra_tips", "primary_tree_support"),
    "masked": ("masked_tree_extra_tips", "masked_tree_support"),
    "pos3": ("pos3_tree_extra_tips", "pos3_tree_support"),
    "p1": ("p1_tree_extra_tips", "p1_tree_support"),
}
VP1_TREES = ("primary", "masked", "pos3")

TREE_WORDS = (
    (re.compile(r"\bP1\b|capsid tree", re.I), "p1"),
    (re.compile(r"\bprimary\b", re.I), "primary"),
    (re.compile(r"\bmasked\b", re.I), "masked"),
    (re.compile(r"\bpos3\b", re.I), "pos3"),
)
ALL_VP1 = re.compile(r"all 3 VP1 trees", re.I)
ALL_FOUR = re.compile(r"all 4 trees", re.I)

SUPPORT = re.compile(
    r"(?P<label>SH-aLRT(?:/UFBoot)?|UFBoot|aLRT|bootstrap)\s*"
    r"(?P<value>\d+(?:\.\d+)?(?:/\d+(?:\.\d+)?)?)"
    r"(?:\s*-\s*(?P<high>\d+(?:\.\d+)?))?",
    re.I,
)
MONOPHYLY = re.compile(r"(?P<neg>non-)?monophyletic(?P<tail>[^.;(]{0,60})", re.I)

ANNOTATION = "Annotation (Claude Opus 5"

# Quoted figures the reconciliation table does not record, so the comparison
# below cannot reach them. Keyed by group and the quoted text.
UNSCOPED = {
    ("PV2-CHA-NDJ-1", "SH-aLRT 100"): (
        "support for the 11-record Egypt sub-clade, not for the group's own clade"
    ),
    ("PV2-COD-2012-KA6", "SH-aLRT 90.5"): (
        "support at the primary-tree grandparent node; the table records the clade"
    ),
    ("PV2-COD-2012-KA6", "aLRT 89.2"): (
        "support at the masked-tree parent node; the table records the clade"
    ),
    ("PV2-COD-2012-KA6", "aLRT 80.2"): (
        "support at the pos3-tree parent node; the table records the clade"
    ),
}

# Claims left standing on the record with an annotation beside them rather than
# a correction. Each names the decision that put it here.
ANNOTATED = {
    "PV1-ISR-2024-1": "V6-3, annotated 2026-12-15",
}


def read(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def figures(cell: str) -> set[float]:
    return {float(x) for x in re.findall(r"\d+(?:\.\d+)?", cell or "")}


def trees_in(text: str) -> tuple[str, ...]:
    return tuple(tree for pattern, tree in TREE_WORDS if pattern.search(text))


def scope_of(
    text: str, start: int, end: int, tail: str = "", clause_only: bool = False
) -> tuple[str, ...]:
    """The trees a claim speaks for, read from the words closest to it.

    A tree named in the claim's own clause wins over a sentence-level phrase
    like "across all 4 trees": a note reads "monophyletic across all 4 trees
    (P1 SH-aLRT 97.6)", and the figure in the parenthetical is the P1 one.
    """
    windows = (tail,)
    if not clause_only:
        windows += (text[max(0, start - 70) : start], text[end : end + 50])
    for window in windows:
        named = trees_in(window)
        if named:
            return named
    if ALL_FOUR.search(text):
        return tuple(TREES)
    if ALL_VP1.search(text):
        return VP1_TREES
    return ()


def recorded(rows: list[dict[str, str]], column: str) -> set[float]:
    values: set[float] = set()
    for row in rows:
        values |= figures(row[column])
    return values


def check_support(gid, source, text, rows, findings):
    for match in SUPPORT.finditer(text):
        quoted = match.group(0).strip()
        low = {x: precision(x) for x in match.group("value").split("/")}
        high = float(match.group("high")) if match.group("high") else None
        if (gid, quoted) in UNSCOPED:
            findings.append((gid, source, quoted, "unscoped", "", UNSCOPED[(gid, quoted)]))
            continue
        scope = scope_of(text, match.start(), match.end())
        if not scope:
            findings.append((gid, source, quoted, "unscoped", "", "no tree named"))
            continue
        values: set[float] = set()
        for tree in scope:
            values |= recorded(rows, TREES[tree][1])
        if not values:
            findings.append((gid, source, quoted, "unscoped", "", "no support recorded"))
            continue
        quoted_values = {float(x) for x in low}
        if high is not None:
            ok = all(min(quoted_values) <= value <= high for value in values)
            verdict = "ok" if ok else "stale"
        elif any(value in quoted_values for value in values):
            verdict = "ok"
        elif any(round(value, digits) == float(q) for value in values for q, digits in low.items()):
            verdict = "rounded"
        else:
            verdict = "stale"
        shown = "/".join(sorted(f"{v:g}" for v in values))
        findings.append((gid, source, quoted, verdict, shown, "+".join(scope)))


def precision(written: str) -> int:
    """Decimal places in a figure as the note writes it: 94.0 is not 94."""
    return len(written.split(".")[1]) if "." in written else 0


def check_monophyly(gid, source, text, rows, findings):
    for match in MONOPHYLY.finditer(text):
        if match.group("neg"):
            continue
        quoted = match.group(0).strip()
        scope = scope_of(text, match.start(), match.end(), match.group("tail"), clause_only=True)
        if not scope:
            continue
        broken = []
        for tree in scope:
            extra = recorded(rows, TREES[tree][0])
            if extra and max(extra) > 0:
                broken.append(f"{tree}={int(max(extra))}")
        verdict = "contradicted" if broken else "ok"
        findings.append(
            (gid, source, quoted, verdict, ",".join(broken), "+".join(scope))
        )


def audit() -> list[tuple[str, ...]]:
    groups = read(GROUPS)
    reconciliation = read(RECONCILIATION)
    by_group: dict[str, list[dict[str, str]]] = {}
    for row in reconciliation:
        by_group.setdefault(row["vdpv_lineage_group"], []).append(row)

    findings: list[tuple[str, ...]] = []
    for group in groups:
        gid = group["lineage_group_id"]
        rows = by_group.get(gid)
        if not rows:
            continue
        sources = [
            ("groups.notes", group.get("notes", "")),
            ("groups.phylogenetic_basis", group.get("phylogenetic_basis", "")),
        ]
        seen = set()
        for row in rows:
            note = row.get("notes", "")
            if note and note not in seen:
                seen.add(note)
                sources.append(("reconciliation.notes", note))
        for source, text in sources:
            if not text:
                continue
            cut = text.find(ANNOTATION)
            claim = text[:cut] if cut >= 0 else text
            check_support(gid, source, claim, rows, findings)
            check_monophyly(gid, source, claim, rows, findings)
    return findings


def report_rows(findings: list[tuple[str, ...]]) -> list[tuple[str, ...]]:
    rows, seen = [], set()
    for finding in findings:
        if finding[3] == "ok":
            continue
        key = (finding[0], finding[2], finding[3])
        if key in seen:
            continue
        seen.add(key)
        rows.append(finding)
    return sorted(rows)


def write(rows: list[tuple[str, ...]], stream) -> None:
    writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
    writer.writerow(HEADER)
    writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true", help="include claims that hold")
    parser.add_argument("--write", action="store_true", help=f"update {REPORT.name}")
    parser.add_argument("--check", action="store_true", help=f"compare against {REPORT.name}")
    args = parser.parse_args()

    findings = audit()
    rows = report_rows(findings)

    if args.write:
        with REPORT.open("w", newline="") as stream:
            write(rows, stream)
        print(f"wrote {len(rows)} findings to {REPORT.relative_to(ROOT)}", file=sys.stderr)
        return 0

    if args.check:
        with REPORT.open(newline="") as stream:
            recorded_rows = list(csv.reader(stream, delimiter="\t"))
        expected = [tuple(r) for r in recorded_rows[1:]]
        if expected == rows:
            print(f"{len(rows)} findings, all recorded", file=sys.stderr)
            return 0
        for row in rows:
            if row not in expected:
                print(f"NEW      {row}", file=sys.stderr)
        for row in expected:
            if row not in rows:
                print(f"RESOLVED {row}", file=sys.stderr)
        print(f"{REPORT.relative_to(ROOT)} is out of date; rerun with --write", file=sys.stderr)
        return 1

    write(rows if not args.all else sorted(findings), sys.stdout)
    counts: dict[str, int] = {}
    for finding in findings:
        counts[finding[3]] = counts.get(finding[3], 0) + 1
    summary = ", ".join(f"{v} {k}" for k, v in sorted(counts.items()))
    print(f"\n{summary}", file=sys.stderr)
    unresolved = sorted({f[0] for f in rows if f[3] in ("stale", "contradicted")})
    annotated = [g for g in unresolved if g in ANNOTATED]
    print(
        f"{len(unresolved)} groups carry a claim the table does not support"
        f" ({len(annotated)} annotated rather than corrected)",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
