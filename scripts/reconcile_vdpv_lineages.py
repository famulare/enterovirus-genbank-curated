#!/usr/bin/env python3
"""Offline phylogenetic reconciliation and audit helper for VDPV lineage groups.

This script is an OFFLINE curation/audit helper, never invoked by `evgc build-metadata`
(keeping strict build isolation from `final/`). It supports three explicit modes:

1. `--prepare-fastas`: Extracts VDPV VP1 (>=250 unambiguous nt), gatekeeper-masked VP1,
   3rd-codon-position VP1, and P1 capsid (>=1500 unambiguous nt) FASTAs from
   `final/alignments/PV{1,2,3}_unified_aln.fasta.gz` and logs input alignment SHA-256s.
2. `--run-trees`: Runs IQ-TREE2 (GTR+G4, SH-aLRT 1000, seed 42, one thread; plus UFBoot
   1000 on PV1 primary VP1 and all PV3 trees) on prepared FASTAs and logs version +
   exact flags. One thread is what makes `--seed` bind; see `DEFAULT_THREADS`.
3. `--verify`: Independently recomputes VP1/P1 unambiguous coverage, exact-VP1 clusters
   (>=250 nt), 4-tree MRCA extra-tip counts, support strings, and reconciliation actions
   from `--trees-dir`, checking exact agreement against `registry/vdpv_lineage_groups.tsv`
   and `registry/vdpv_lineage_reconciliation.tsv`.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import pathlib
import re
import subprocess
import sys
from collections import Counter, defaultdict

SABIN_OUTGROUP = {"PV1": "AY184219", "PV2": "AY184220", "PV3": "AY184221"}
GATEKEEPER_VP1_CODONS: dict[str, tuple[int, ...]] = {
    "PV1": (99, 106, 134),
    "PV2": (143,),
    "PV3": (6, 54),
}
MIN_VP1_NT = 250
MIN_P1_NT = 1500
IQTREE_SEED = 42
IQTREE_MODEL = "GTR+G4"
# One, and measured rather than conservative: above one thread `--seed` does not determine the
# result. IQ-TREE draws from SPRNG inside a parallel search, so the stream is consumed in
# thread-timing order and two identical invocations land on different optima. Measured on
# PV2_vdpv_vp1_masked (1,832 tips), same command, same seed: -T 4 gave -60698.491 and -60706.161
# on two runs and -T 8 gave -60661.748, while -T 1 gave -60653.685 twice with byte-identical
# treefiles; all 12 trees reproduced byte for byte across two full single-threaded runs. Normalised
# Robinson-Foulds between the two -T 4 runs reached 0.360 on that tree and 0.377 on PV3 VP1, which
# moved recorded support strings, MRCA extra-tip counts and 11 of 357 group reconciliation actions.
# Single-threaded also searched better here (IQ-TREE itself warns that 8 threads is too many for
# these short alignments) and costs about 2x per tree, roughly an hour for all twelve.
DEFAULT_THREADS = 1
GENERIC_STRAINS = frozenset(
    {
        "SABIN",
        "SABIN 1",
        "SABIN 2",
        "SABIN 3",
        "SABIN1",
        "SABIN2",
        "SABIN3",
        "CVDPV",
        "CVDPV1",
        "CVDPV2",
        "CVDPV3",
        "VDPV",
        "VDPV1",
        "VDPV2",
        "VDPV3",
        "IVDPV",
        "IVDPV1",
        "IVDPV2",
        "IVDPV3",
        "AVDPV",
        "AVDPV1",
        "AVDPV2",
        "AVDPV3",
        "VACCINE",
        "ENVIRONMENTAL",
        "SEWAGE",
        "STOOL",
        "POLIOVIRUS",
        "POLIOVIRUS 1",
        "POLIOVIRUS 2",
        "POLIOVIRUS 3",
        "PV1",
        "PV2",
        "PV3",
        "1",
        "2",
        "3",
        "UNKNOWN",
        "NA",
        "N/A",
    }
)
ISO_MAX_VP1_DIFF_NT = 2
ISO_MIN_VP1_OVERLAP_NT = 50
UNRESOLVED_ACTIONS = frozenset(
    {
        "unresolved_non_vp1_3d_recombination_risk",
        "unresolved_non_vp1_unlinked",
        "unresolved_deposit_anomaly",
    }
)


class TreeNode:
    """Minimal Newick tree node for deterministic MRCA and extra-tip audits."""

    __slots__ = ("name", "length", "children", "parent")

    def __init__(self, name: str = "", length: float = 0.0) -> None:
        self.name = name
        self.length = length
        self.children: list[TreeNode] = []
        self.parent: TreeNode | None = None

    def leaves(self) -> list[str]:
        if not self.children:
            return [self.name]
        out: list[str] = []
        for child in self.children:
            out.extend(child.leaves())
        return out


def parse_newick(text: str) -> tuple[TreeNode, dict[str, TreeNode], list[str]]:
    s = text.strip().rstrip(";")
    stack: list[TreeNode] = []
    cur = TreeNode()
    i, n = 0, len(s)
    while i < n:
        ch = s[i]
        if ch == "(":
            child = TreeNode()
            child.parent = cur
            cur.children.append(child)
            stack.append(cur)
            cur = child
            i += 1
        elif ch == ",":
            cur = stack[-1]
            child = TreeNode()
            child.parent = cur
            cur.children.append(child)
            cur = child
            i += 1
        elif ch == ")":
            cur = stack.pop()
            i += 1
            j = i
            while j < n and s[j] not in ",()":
                j += 1
            tok = s[i:j]
            if ":" in tok:
                cur.name, bl = tok.split(":", 1)
                cur.length = float(bl)
            else:
                cur.name = tok
            i = j
        else:
            j = i
            while j < n and s[j] not in ",()":
                j += 1
            tok = s[i:j]
            if ":" in tok:
                cur.name, bl = tok.split(":", 1)
                cur.length = float(bl)
            else:
                cur.name = tok
            i = j

    leaf_map: dict[str, TreeNode] = {}
    leaf_list: list[str] = []

    def walk(node: TreeNode) -> None:
        if not node.children:
            leaf_list.append(node.name)
            leaf_map[node.name] = node
        for child in node.children:
            walk(child)

    walk(cur)
    return cur, leaf_map, leaf_list


def validate_tree_population(
    tree_label: str,
    leaf_list: list[str],
    expected_accessions: set[str],
    outgroup: str,
) -> list[str]:
    """Fail-closed check that a tree's leaf multiset matches expected tips + Sabin outgroup."""
    errors: list[str] = []
    counts = Counter(leaf_list)
    dups = sorted(name for name, count in counts.items() if count > 1)
    if dups:
        errors.append(f"{tree_label}: duplicate leaf tip(s): {dups[:10]}")
    observed = set(leaf_list)
    if outgroup not in observed:
        errors.append(f"{tree_label}: missing required Sabin outgroup {outgroup!r}")
    expected = expected_accessions | {outgroup}
    missing = sorted(expected - observed)
    unexpected = sorted(observed - expected)
    if missing:
        errors.append(f"{tree_label}: missing {len(missing)} expected tip(s) ({missing[:10]})")
    if unexpected:
        errors.append(
            f"{tree_label}: {len(unexpected)} unexpected extra tip(s) ({unexpected[:10]})"
        )
    return errors


def tree_mrca_stats(
    leaf_map: dict[str, TreeNode],
    outgroup: str,
    accessions: set[str],
    ignored_tips: set[str] | None = None,
) -> tuple[int, int, str]:
    """Return `(present_tips, extra_nonmember_tips, support_string)` for a clade."""
    if outgroup not in leaf_map:
        raise ValueError(f"Sabin outgroup {outgroup!r} absent from tree")
    missing = sorted(acc for acc in accessions if acc not in leaf_map)
    if missing:
        raise ValueError(f"Expected group tip(s) absent from tree: {missing[:10]}")
    present = sorted(accessions)
    if len(present) == 0:
        return (0, 0, "NONE")
    if len(present) == 1:
        return (1, 0, "SINGLE_TIP")
    ancestors: list[list[TreeNode]] = []
    for acc in present:
        chain: list[TreeNode] = []
        node: TreeNode | None = leaf_map[acc]
        while node is not None:
            chain.append(node)
            node = node.parent
        ancestors.append(chain[::-1])
    mrca = ancestors[0][0]
    for depth in range(min(len(chain) for chain in ancestors)):
        if len({id(chain[depth]) for chain in ancestors}) == 1:
            mrca = ancestors[0][depth]
        else:
            break
    ignore = {outgroup} | (ignored_tips or set())
    leaves = [leaf for leaf in mrca.leaves() if leaf not in ignore]
    extra = sum(1 for leaf in leaves if leaf not in accessions)
    return (len(present), extra, mrca.name if mrca.name else "NONE")


def is_high_support(support: str) -> bool:
    """High-confidence clade support: SH-aLRT >= 80 or UFBoot >= 90."""
    if not support or support in ("NONE", "SINGLE_TIP"):
        return False
    parts = support.split("/")
    try:
        sh_alrt = float(parts[0])
        ufboot = float(parts[1]) if len(parts) > 1 and parts[1] != "" else None
    except ValueError:
        return False
    return sh_alrt >= 80.0 or (ufboot is not None and ufboot >= 90.0)


def sha256_file(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_unified_alignment(
    aln_path: pathlib.Path, wanted: set[str]
) -> dict[str, str]:
    seqs: dict[str, str] = {}
    with gzip.open(aln_path, "rt", encoding="utf-8") as handle:
        current: str | None = None
        chunks: list[str] = []
        for raw_line in handle:
            line = raw_line.strip()
            if line.startswith(">"):
                if current in wanted:
                    seqs[current] = "".join(chunks).upper()
                current = line[1:].split()[0].split(".")[0]
                chunks = []
            elif current in wanted:
                chunks.append(line)
        if current in wanted:
            seqs[current] = "".join(chunks).upper()
    return seqs


def reference_column_map(ref_seq: str) -> dict[int, int]:
    mapping: dict[int, int] = {}
    pos = 0
    for idx, base in enumerate(ref_seq):
        if base != "-":
            pos += 1
            mapping[pos] = idx
    return mapping


def extract_span(seq: str, cmap: dict[int, int], start: int, end: int) -> str:
    return "".join(seq[cmap[pos]] for pos in range(start, end + 1))


def count_unambiguous_nt(seq: str) -> int:
    return sum(1 for base in seq if base in "ACGT")


def mask_vp1_gatekeepers(vp1_seq: str, codons_1based: tuple[int, ...]) -> str:
    drop = set(codons_1based)
    return "".join(
        vp1_seq[i : i + 3]
        for idx, i in enumerate(range(0, len(vp1_seq), 3), start=1)
        if idx not in drop
    )


def third_codon_positions(vp1_seq: str) -> str:
    return vp1_seq[2::3]


def load_region_coords(repo_root: pathlib.Path) -> dict[tuple[str, str], tuple[int, int]]:
    path = repo_root / "final/alignments/reference_region_coordinates.tsv"
    coords: dict[tuple[str, str], tuple[int, int]] = {}
    with path.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            coords[(row["serotype"], row["region"])] = (int(row["start"]), int(row["end"]))
    return coords


def apply_primer_end_mask(seq: str, trim_ends_nt: int) -> str:
    """Mask the first and last `trim_ends_nt` unambiguous ACGT bases of a partial amplicon to N."""
    if trim_ends_nt <= 0:
        return seq
    acgt_positions = [idx for idx, ch in enumerate(seq) if ch in "ACGT"]
    if len(acgt_positions) <= 2 * trim_ends_nt:
        return "N" * len(seq)
    mask_idx = set(acgt_positions[:trim_ends_nt]) | set(acgt_positions[-trim_ends_nt:])
    return "".join("N" if idx in mask_idx else ch for idx, ch in enumerate(seq))


def prepare_fastas(
    repo_root: pathlib.Path,
    reconciliation_path: pathlib.Path,
    fasta_dir: pathlib.Path,
    partitions_path: pathlib.Path | None = None,
) -> dict[str, object]:
    """Extract clean VDPV VP1, masked VP1, pos3 VP1, and P1 FASTAs."""
    fasta_dir.mkdir(parents=True, exist_ok=True)
    coords = load_region_coords(repo_root)
    part_path = partitions_path or (repo_root / "scripts/vdpv_study_partitions.json")
    partitions: dict[str, object] = json.loads(part_path.read_text(encoding="utf-8"))
    primer_masks: dict[str, dict[str, object]] = partitions.get("primer_masks", {})  # type: ignore[assignment]
    with reconciliation_path.open("r", encoding="utf-8", newline="") as handle:
        rec_rows = list(csv.DictReader(handle, delimiter="\t"))

    manifest: dict[str, object] = {
        "gatekeeper_vp1_codons": {k: list(v) for k, v in GATEKEEPER_VP1_CODONS.items()},
        "primer_masks": {k: int(v["trim_ends_nt"]) for k, v in sorted(primer_masks.items())},
        "min_vp1_nt": MIN_VP1_NT,
        "min_p1_nt": MIN_P1_NT,
        "alignments": {},
    }
    for st in ("PV1", "PV2", "PV3"):
        aln_path = repo_root / f"final/alignments/{st}_unified_aln.fasta.gz"
        ref_acc = SABIN_OUTGROUP[st]
        st_accs = sorted(r["accession"] for r in rec_rows if r["serotype"] == st)
        seqs = load_unified_alignment(aln_path, set(st_accs) | {ref_acc})
        cmap = reference_column_map(seqs[ref_acc])
        vp1_s, vp1_e = coords[(st, "VP1")]
        p1_s = coords[(st, "VP4")][0]

        vp1_records: list[tuple[str, str]] = [
            (ref_acc, extract_span(seqs[ref_acc], cmap, vp1_s, vp1_e))
        ]
        p1_records: list[tuple[str, str]] = [
            (ref_acc, extract_span(seqs[ref_acc], cmap, p1_s, vp1_e))
        ]
        for acc in st_accs:
            if acc not in seqs:
                continue
            vseq = extract_span(seqs[acc], cmap, vp1_s, vp1_e)
            if acc in primer_masks:
                vseq = apply_primer_end_mask(vseq, int(primer_masks[acc]["trim_ends_nt"]))
            pseq = extract_span(seqs[acc], cmap, p1_s, vp1_e)
            if count_unambiguous_nt(vseq) >= MIN_VP1_NT:
                vp1_records.append((acc, vseq))
            if count_unambiguous_nt(pseq) >= MIN_P1_NT:
                p1_records.append((acc, pseq))

        (fasta_dir / f"{st}_vdpv_vp1.fa").write_text(
            "".join(f">{acc}\n{seq}\n" for acc, seq in vp1_records), encoding="utf-8"
        )
        (fasta_dir / f"{st}_vdpv_vp1_masked.fa").write_text(
            "".join(
                f">{acc}\n{mask_vp1_gatekeepers(seq, GATEKEEPER_VP1_CODONS[st])}\n"
                for acc, seq in vp1_records
            ),
            encoding="utf-8",
        )
        (fasta_dir / f"{st}_vdpv_vp1_pos3.fa").write_text(
            "".join(f">{acc}\n{third_codon_positions(seq)}\n" for acc, seq in vp1_records),
            encoding="utf-8",
        )
        (fasta_dir / f"{st}_vdpv_p1.fa").write_text(
            "".join(f">{acc}\n{seq}\n" for acc, seq in p1_records), encoding="utf-8"
        )
        manifest["alignments"][st] = {
            "path": str(aln_path.relative_to(repo_root)),
            "sha256": sha256_file(aln_path),
            "vp1_tips_excl_outgroup": len(vp1_records) - 1,
            "p1_tips_excl_outgroup": len(p1_records) - 1,
        }
    return manifest


def run_trees(
    fasta_dir: pathlib.Path,
    trees_dir: pathlib.Path,
    iqtree_bin: str,
    threads: int,
) -> dict[str, object]:
    """Run all 12 IQ-TREE2 reconstructions with deterministic seed and logged flags."""
    trees_dir.mkdir(parents=True, exist_ok=True)
    version = subprocess.check_output([iqtree_bin, "--version"], text=True).splitlines()[0].strip()
    commands: dict[str, list[str]] = {}
    for st in ("PV1", "PV2", "PV3"):
        outgroup = SABIN_OUTGROUP[st]
        for suffix in ("vp1", "vp1_masked", "vp1_pos3", "p1"):
            use_ufboot = (st == "PV3") or (st == "PV1" and suffix == "vp1")
            cmd = [
                iqtree_bin,
                "-s",
                str(fasta_dir / f"{st}_vdpv_{suffix}.fa"),
                "-m",
                IQTREE_MODEL,
                "-alrt",
                "1000",
                *(["-B", "1000", "-nstop", "50"] if use_ufboot else ["--fast"]),
                "-o",
                outgroup,
                "-T",
                str(threads),
                "--seed",
                str(IQTREE_SEED),
                "--prefix",
                str(trees_dir / f"{st}_vdpv_{suffix}"),
                "--redo",
                "-quiet",
            ]
            subprocess.run(cmd, check=True)
            commands[f"{st}_{suffix}"] = cmd
    return {
        "iqtree_version": version,
        "seed": IQTREE_SEED,
        # Reported next to the seed rather than left to be read out of `commands`, because the two
        # together are what determine the result: a seed without its thread count does not say
        # which tree this was.
        "threads": threads,
        "model": IQTREE_MODEL,
        "commands": commands,
    }


def _normalize_isolate_token(raw: str) -> str:
    val = raw.strip().rstrip("_")
    if val.lower().startswith("individual "):
        val = val[len("individual ") :].strip()
    upper = val.upper()
    return "" if (not upper or upper in GENERIC_STRAINS) else upper


def _vp1_overlap_diff(seq_a: str, seq_b: str) -> tuple[int, int]:
    if not seq_a or not seq_b:
        return (0, 0)
    overlap = 0
    diffs = 0
    for ca, cb in zip(seq_a, seq_b, strict=False):
        if ca in "ACGT" and cb in "ACGT":
            overlap += 1
            if ca != cb:
                diffs += 1
    return (overlap, diffs)


def _year_bounds(canon: dict[str, str]) -> tuple[int, int] | None:
    """Return canonical `(earliest, latest)` collection-year bounds, or `None` when undated."""
    lo_s = canon.get("collection_year_earliest", "")
    hi_s = canon.get("collection_year_latest", "")
    if lo_s.isdigit() and hi_s.isdigit():
        return (int(lo_s), int(hi_s))
    cdate = canon.get("collection_date", "")
    if len(cdate) >= 4 and cdate[:4].isdigit():
        yr = int(cdate[:4])
        return (yr, yr)
    return None


def _years_disjoint(a: tuple[int, int] | None, b: tuple[int, int] | None) -> bool:
    return bool(a and b and (a[1] < b[0] or b[1] < a[0]))


def compute_specimen_replicate_groups(
    rec_rows: list[dict[str, str]],
    canonical_by_acc: dict[str, dict[str, str]],
    partitions: dict[str, object],
    vp1_seqs: dict[str, str],
) -> dict[str, str]:
    """Recompute deterministic `specimen_replicate_group` labels from metadata + partition spec.

    Explicit tiers precede automatic `ISO-*` matching:
      1. `technical_replicates` (`TECH-*` / `REP-*`) — curated cross-submission replicates,
         absorbing any compatible same-lineage-group unassigned sibling sharing a normalized
         non-generic isolate/strain token with a single explicit `TECH-*`/`REP-*` group (so a
         multi-fragment isolate like `RDC-10-2807` never splits across `TECH-*` and `ISO-*`).
      2. `clone_groups` (`CLONE-*`) — curated multi-clone / divergent intrahost co-variants.
      3. `clone_day_groups` (`CLONE-*`) — regex-matched same-day intrahost clone sets.
      4. Automatic `ISO-*` — same-lineage-group records sharing a normalized non-generic
         isolate/strain token, guarded by (a) non-conflicting non-empty `isolate_name`s,
         (b) non-disjoint canonical collection years, and (c) complete-linkage VP1 sequence
         distance `<= ISO_MAX_VP1_DIFF_NT` (2 nt) across any pair sharing
         `>= ISO_MIN_VP1_OVERLAP_NT` (50) unambiguous VP1 sites.
    """
    spec_rep: dict[str, str] = {}
    tech_rep_members: dict[str, set[str]] = defaultdict(set)
    tech_reps: dict[str, list[str]] = partitions.get("technical_replicates", {})  # type: ignore[assignment]
    for rep_id, accs in sorted(tech_reps.items()):
        for acc in accs:
            if acc in spec_rep:
                raise ValueError(f"Duplicate explicit replicate assignment for {acc}: {rep_id}")
            spec_rep[acc] = rep_id
            tech_rep_members[rep_id].add(acc)

    clone_groups: dict[str, list[str]] = partitions.get("clone_groups", {})  # type: ignore[assignment]
    for clone_id, accs in sorted(clone_groups.items()):
        for acc in accs:
            if acc in spec_rep:
                raise ValueError(
                    f"Duplicate explicit clone/replicate assignment for {acc}: {clone_id}"
                )
            spec_rep[acc] = clone_id

    exclusions: set[str] = set(partitions.get("replicate_exclusions", []))  # type: ignore[arg-type]
    clone_specs: dict[str, dict[str, str]] = partitions.get("clone_day_groups", {})  # type: ignore[assignment]
    for gid, spec in sorted(clone_specs.items()):
        prefix = spec["accession_prefix"]
        pattern = re.compile(spec["day_regex"])
        by_day: dict[str, list[str]] = defaultdict(list)
        for row in rec_rows:
            acc = row["accession"]
            if acc in exclusions:
                continue
            if row["vdpv_lineage_group"] == gid and acc.startswith(prefix):
                iso = canonical_by_acc.get(acc, {}).get("isolate_name", "")
                match = pattern.match(iso)
                if match:
                    by_day[match.group(1)].append(acc)
        for day, accs in sorted(by_day.items()):
            if len(accs) > 1:
                cid = f"CLONE-{gid}-{day}"
                for acc in accs:
                    if acc in spec_rep:
                        raise ValueError(
                            f"Duplicate clone_day_groups assignment for {acc}: "
                            f"{spec_rep[acc]} vs {cid}"
                        )
                    spec_rep[acc] = cid

    all_iso_tok: dict[str, str] = {}
    all_tokens: dict[str, set[str]] = {}
    year_bounds: dict[str, tuple[int, int] | None] = {}
    gid_by_acc: dict[str, str] = {}
    for row in rec_rows:
        acc = row["accession"]
        gid_by_acc[acc] = row["vdpv_lineage_group"]
        canon = canonical_by_acc.get(acc, {})
        t_iso = _normalize_isolate_token(canon.get("isolate_name", ""))
        t_str = _normalize_isolate_token(canon.get("strain_name", ""))
        all_iso_tok[acc] = t_iso
        all_tokens[acc] = {t_iso, t_str} - {""}
        year_bounds[acc] = _year_bounds(canon)

    def _vp1_and_year_compatible(a: str, b: str) -> bool:
        if _years_disjoint(year_bounds.get(a), year_bounds.get(b)):
            return False
        overlap, diffs = _vp1_overlap_diff(vp1_seqs.get(a, ""), vp1_seqs.get(b, ""))
        return not (overlap >= ISO_MIN_VP1_OVERLAP_NT and diffs > ISO_MAX_VP1_DIFF_NT)

    # Pass 1.5: Absorb compatible unassigned same-isolate siblings into explicit `TECH-*`/`REP-*`
    # groups so multi-fragment deposits of an isolate cannot split across `TECH-*` and `ISO-*`.
    changed = True
    while changed:
        changed = False
        tech_by_token: dict[tuple[str, str], set[str]] = defaultdict(set)
        for rep_id, mems in sorted(tech_rep_members.items()):
            for acc in mems:
                gid = gid_by_acc.get(acc, "")
                if not gid:
                    continue
                for tok in all_tokens.get(acc, set()):
                    tech_by_token[(gid, tok)].add(rep_id)
        for row in sorted(rec_rows, key=lambda r: r["accession"]):
            acc = row["accession"]
            gid = row["vdpv_lineage_group"]
            if not gid or acc in spec_rep or acc in exclusions:
                continue
            matched_reps: set[str] = set()
            matched_tokens: set[str] = set()
            for tok in all_tokens.get(acc, set()):
                reps_for_tok = tech_by_token.get((gid, tok), set())
                if reps_for_tok:
                    matched_reps |= reps_for_tok
                    matched_tokens.add(tok)
            if len(matched_reps) != 1:
                continue
            target_rep = next(iter(matched_reps))
            anchors = [
                mem
                for mem in tech_rep_members[target_rep]
                if all_tokens.get(mem, set()) & matched_tokens
            ]
            if any(
                all_iso_tok[acc] and all_iso_tok[anc] and all_iso_tok[acc] != all_iso_tok[anc]
                for anc in anchors
            ):
                continue
            if all(_vp1_and_year_compatible(acc, mem) for mem in tech_rep_members[target_rep]):
                spec_rep[acc] = target_rep
                tech_rep_members[target_rep].add(acc)
                changed = True

    by_token_grp: dict[tuple[str, str], set[str]] = defaultdict(set)
    members_by_group: dict[str, list[str]] = defaultdict(list)
    for row in rec_rows:
        acc = row["accession"]
        gid = row["vdpv_lineage_group"]
        if not gid or acc in spec_rep or acc in exclusions:
            continue
        members_by_group[gid].append(acc)
        for tok in all_tokens[acc]:
            by_token_grp[(gid, tok)].add(acc)

    def _compatible(a: str, b: str) -> bool:
        if all_iso_tok[a] and all_iso_tok[b] and all_iso_tok[a] != all_iso_tok[b]:
            return False
        return _vp1_and_year_compatible(a, b)

    # Deterministic greedy complete-linkage pass ordered by sorted (group, token, accession);
    # if A-B and B-C are each compatible while A-C is incompatible, sorted accession order
    # breaks the tie positionally rather than by distance.
    for gid, mems in sorted(members_by_group.items()):
        comp_of: dict[str, set[str]] = {acc: {acc} for acc in mems}
        for (g2, _tok), accs in sorted(by_token_grp.items()):
            if g2 != gid or len(accs) < 2:
                continue
            al = sorted(accs)
            for idx_a, acc_a in enumerate(al):
                for acc_b in al[idx_a + 1 :]:
                    if comp_of[acc_a] is comp_of[acc_b]:
                        continue
                    if all(
                        _compatible(x, y)
                        for x in comp_of[acc_a]
                        for y in comp_of[acc_b]
                    ):
                        merged = comp_of[acc_a] | comp_of[acc_b]
                        for item in merged:
                            comp_of[item] = merged

        seen_comps: set[tuple[str, ...]] = set()
        for acc in sorted(mems):
            comp = comp_of[acc]
            if len(comp) > 1:
                key = tuple(sorted(comp))
                if key not in seen_comps:
                    seen_comps.add(key)
                    digest = hashlib.sha256(",".join(key).encode("utf-8")).hexdigest()[:6]
                    rid = f"ISO-{gid}-{digest}"
                    for item in key:
                        spec_rep[item] = rid
    return spec_rep


def verify_reconciliation(
    repo_root: pathlib.Path,
    groups_path: pathlib.Path,
    reconciliation_path: pathlib.Path,
    trees_dir: pathlib.Path,
    partitions_path: pathlib.Path | None = None,
) -> dict[str, object]:
    """Independently verify coverage, exact-VP1 clusters, specimen replicates, and all 4 trees."""
    with groups_path.open("r", encoding="utf-8", newline="") as handle:
        groups = {r["lineage_group_id"]: r for r in csv.DictReader(handle, delimiter="\t")}
    with reconciliation_path.open("r", encoding="utf-8", newline="") as handle:
        rec_rows = list(csv.DictReader(handle, delimiter="\t"))
    part_path = partitions_path or (repo_root / "scripts/vdpv_study_partitions.json")
    partitions: dict[str, object] = json.loads(part_path.read_text(encoding="utf-8"))
    adjudicated_actions: dict[str, dict[str, str]] = partitions.get(
        "adjudicated_reconciliation_actions", {}
    )  # type: ignore[assignment]
    primer_masks: dict[str, dict[str, object]] = partitions.get("primer_masks", {})  # type: ignore[assignment]

    canonical_by_acc: dict[str, dict[str, str]] = {}
    with gzip.open(
        repo_root / "final/canonical/sequence_metadata.tsv.gz", "rt", encoding="utf-8", newline=""
    ) as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            canonical_by_acc[row["accession"]] = row

    coords = load_region_coords(repo_root)
    vp1_nt: dict[str, int] = {}
    p1_nt: dict[str, int] = {}
    vp1_seqs: dict[str, str] = {}
    aln_hashes: dict[str, str] = {}
    for st in ("PV1", "PV2", "PV3"):
        aln_path = repo_root / f"final/alignments/{st}_unified_aln.fasta.gz"
        aln_hashes[st] = sha256_file(aln_path)
        ref_acc = SABIN_OUTGROUP[st]
        st_accs = {r["accession"] for r in rec_rows if r["serotype"] == st}
        seqs = load_unified_alignment(aln_path, st_accs | {ref_acc})
        cmap = reference_column_map(seqs[ref_acc])
        vp1_s, vp1_e = coords[(st, "VP1")]
        p1_s = coords[(st, "VP4")][0]
        for acc in st_accs:
            if acc in seqs:
                vseq = extract_span(seqs[acc], cmap, vp1_s, vp1_e)
                if acc in primer_masks:
                    vseq = apply_primer_end_mask(vseq, int(primer_masks[acc]["trim_ends_nt"]))
                pseq = extract_span(seqs[acc], cmap, p1_s, vp1_e)
                vp1_seqs[acc] = vseq
                vp1_nt[acc] = count_unambiguous_nt(vseq)
                p1_nt[acc] = count_unambiguous_nt(pseq)
            else:
                vp1_nt[acc] = 0
                p1_nt[acc] = 0

    mismatches: list[str] = []
    for row in rec_rows:
        acc = row["accession"]
        if int(row["vp1_unambiguous_nt"]) != vp1_nt[acc]:
            mismatches.append(f"{acc}: vp1_nt {row['vp1_unambiguous_nt']} != {vp1_nt[acc]}")
        if int(row["p1_unambiguous_nt"]) != p1_nt[acc]:
            mismatches.append(f"{acc}: p1_nt {row['p1_unambiguous_nt']} != {p1_nt[acc]}")

    # Independently verify exact-VP1 clustering (>=250 nt)
    by_exact: dict[tuple[str, str], list[str]] = defaultdict(list)
    for row in rec_rows:
        acc = row["accession"]
        if vp1_nt[acc] >= MIN_VP1_NT:
            by_exact[(row["serotype"], vp1_seqs[acc])].append(acc)
    expected_cid: dict[str, str] = {}
    for (st, seq), accs in by_exact.items():
        if len(accs) > 1:
            cid = f"{st}-VP1-{hashlib.sha256(seq.encode('utf-8')).hexdigest()[:8]}"
            for acc in accs:
                expected_cid[acc] = cid
    for row in rec_rows:
        acc = row["accession"]
        if row["exact_vp1_cluster_id"] != expected_cid.get(acc, ""):
            mismatches.append(
                f"{acc}: exact_vp1_cluster_id {row['exact_vp1_cluster_id']!r} != "
                f"{expected_cid.get(acc, '')!r}"
            )

    # Independently verify specimen_replicate_group across all reconciliation rows
    expected_spec_rep = compute_specimen_replicate_groups(
        rec_rows, canonical_by_acc, partitions, vp1_seqs=vp1_seqs
    )
    for row in rec_rows:
        acc = row["accession"]
        if row["specimen_replicate_group"] != expected_spec_rep.get(acc, ""):
            mismatches.append(
                f"{acc}: specimen_replicate_group {row['specimen_replicate_group']!r} != "
                f"{expected_spec_rep.get(acc, '')!r}"
            )

    # Independently verify all 12 trees' tip populations (no missing, unexpected, or duplicate
    # tips, and required Sabin outgroup present) before computing clade statistics.
    trees: dict[tuple[str, str], dict[str, TreeNode]] = {}
    for st in ("PV1", "PV2", "PV3"):
        og = SABIN_OUTGROUP[st]
        expected_vp1 = {
            r["accession"]
            for r in rec_rows
            if r["serotype"] == st and vp1_nt[r["accession"]] >= MIN_VP1_NT
        }
        expected_p1 = {
            r["accession"]
            for r in rec_rows
            if r["serotype"] == st and p1_nt[r["accession"]] >= MIN_P1_NT
        }
        for kind, suffix, expected_tips in (
            ("primary", "vp1", expected_vp1),
            ("masked", "vp1_masked", expected_vp1),
            ("pos3", "vp1_pos3", expected_vp1),
            ("p1", "p1", expected_p1),
        ):
            _, leaf_map, leaf_list = parse_newick(
                (trees_dir / f"{st}_vdpv_{suffix}.treefile").read_text(encoding="utf-8")
            )
            pop_errors = validate_tree_population(
                f"{st}_vdpv_{suffix}", leaf_list, expected_tips, og
            )
            mismatches.extend(pop_errors)
            trees[(st, kind)] = leaf_map

    if mismatches:
        raise SystemExit(
            f"Reconciliation verification failed with {len(mismatches)} mismatch(es):\n"
            + "\n".join(mismatches[:20])
        )

    members_by_group: dict[str, set[str]] = defaultdict(set)
    deposit_anomaly_accs: set[str] = set()
    for row in rec_rows:
        gid = row["vdpv_lineage_group"]
        if gid:
            members_by_group[gid].add(row["accession"])
        else:
            if row["vdpv_lineage_group_status"] != "unresolved":
                mismatches.append(
                    f"{row['accession']}: blank group must have status 'unresolved', "
                    f"got {row['vdpv_lineage_group_status']!r}"
                )
            if (
                vp1_nt[row["accession"]] >= MIN_VP1_NT
                and row["reconciliation_action"] != "unresolved_deposit_anomaly"
            ):
                mismatches.append(
                    f"{row['accession']}: unresolved row has {vp1_nt[row['accession']]} VP1 nt"
                )
            if row["reconciliation_action"] not in UNRESOLVED_ACTIONS:
                mismatches.append(
                    f"{row['accession']}: unresolved row has invalid action "
                    f"{row['reconciliation_action']!r}"
                )
            if row["reconciliation_action"] == "unresolved_deposit_anomaly":
                deposit_anomaly_accs.add(row["accession"])

    for row in rec_rows:
        gid = row["vdpv_lineage_group"]
        if gid:
            exp_status = "grouped" if len(members_by_group[gid]) >= 2 else "singleton"
            if row["vdpv_lineage_group_status"] != exp_status:
                mismatches.append(
                    f"{row['accession']}: status {row['vdpv_lineage_group_status']!r}"
                    f" != {exp_status!r}"
                )

    action_counts: Counter[str] = Counter()
    for gid, gmeta in sorted(groups.items()):
        if gmeta["status"] != "active":
            continue
        st = gmeta["serotype"]
        og = SABIN_OUTGROUP[st]
        mems = members_by_group[gid]
        vp1_mems = {a for a in mems if vp1_nt[a] >= MIN_VP1_NT}
        p1_mems = {a for a in mems if p1_nt[a] >= MIN_P1_NT}

        prim_n, prim_ex, prim_sup = tree_mrca_stats(
            trees[(st, "primary")], og, vp1_mems, ignored_tips=deposit_anomaly_accs
        )
        mask_n, mask_ex, mask_sup = tree_mrca_stats(
            trees[(st, "masked")], og, vp1_mems, ignored_tips=deposit_anomaly_accs
        )
        pos3_n, pos3_ex, pos3_sup = tree_mrca_stats(
            trees[(st, "pos3")], og, vp1_mems, ignored_tips=deposit_anomaly_accs
        )
        p1_n, p1_ex, p1_sup = tree_mrca_stats(
            trees[(st, "p1")], og, p1_mems, ignored_tips=deposit_anomaly_accs
        )
        assert (prim_n, mask_n, pos3_n, p1_n) == (
            len(vp1_mems),
            len(vp1_mems),
            len(vp1_mems),
            len(p1_mems),
        )

        prim_hi = is_high_support(prim_sup)
        mask_hi = is_high_support(mask_sup)
        pos3_hi = is_high_support(pos3_sup)
        p1_mono = p1_n >= 2 and p1_ex == 0 and is_high_support(p1_sup)
        predicates = {
            "vp1_non_monophyletic": prim_ex > 0 and mask_ex > 0,
            "p1_monophyletic": p1_mono,
            "vp1_monophyletic_high_support": (
                prim_ex == 0 and mask_ex == 0 and pos3_ex == 0 and prim_hi and mask_hi and pos3_hi
            ),
        }

        adj = adjudicated_actions.get(gid)
        if adj is not None:
            req = adj["require"]
            if req not in predicates:
                mismatches.append(f"{gid}: unknown adjudication predicate {req!r}")
                continue
            if not predicates[req]:
                mismatches.append(
                    f"{gid}: adjudicated action {adj['action']!r} failed required predicate {req!r}"
                )
                continue
            action = adj["action"]
        elif len(vp1_mems) == 0:
            action = "literature_only_non_vp1"
        elif len(vp1_mems) == 1:
            action = "singleton_vp1"
        elif predicates["vp1_monophyletic_high_support"]:
            action = "concordant_monophyletic"
        elif predicates["vp1_non_monophyletic"]:
            action = "epidemiology_overrides_vp1_topology"
        else:
            action = "concordant_low_support_or_sensitivity_caveat"
        action_counts[action] += 1

        for row in rec_rows:
            if row["vdpv_lineage_group"] != gid:
                continue
            expected_tuple = (
                str(prim_ex), prim_sup,
                str(mask_ex), mask_sup,
                str(pos3_ex), pos3_sup,
                str(p1_n), str(p1_ex), p1_sup,
                action,
            )
            observed_tuple = (
                row["primary_tree_extra_tips"], row["primary_tree_support"],
                row["masked_tree_extra_tips"], row["masked_tree_support"],
                row["pos3_tree_extra_tips"], row["pos3_tree_support"],
                row["p1_tree_n"], row["p1_tree_extra_tips"], row["p1_tree_support"],
                row["reconciliation_action"],
            )
            if observed_tuple != expected_tuple:
                mismatches.append(f"{gid}/{row['accession']}: {observed_tuple} != {expected_tuple}")
                break

    if mismatches:
        raise SystemExit(
            f"Reconciliation verification failed with {len(mismatches)} mismatch(es):\n"
            + "\n".join(mismatches[:20])
        )
    return {
        "alignment_sha256": aln_hashes,
        "gatekeeper_vp1_codons": {k: list(v) for k, v in GATEKEEPER_VP1_CODONS.items()},
        "active_groups": sum(1 for g in groups.values() if g["status"] == "active"),
        "reconciliation_rows": len(rec_rows),
        "exact_vp1_clustered_records": len(expected_cid),
        "exact_vp1_clusters": len(set(expected_cid.values())),
        "specimen_replicate_records": len(expected_spec_rep),
        "specimen_replicate_groups": len(set(expected_spec_rep.values())),
        "group_reconciliation_actions": dict(sorted(action_counts.items())),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo-root",
        type=pathlib.Path,
        default=pathlib.Path(__file__).resolve().parent.parent,
    )
    parser.add_argument(
        "--groups",
        type=pathlib.Path,
        default=None,
        help="Path to vdpv_lineage_groups.tsv (default: registry/vdpv_lineage_groups.tsv)",
    )
    parser.add_argument(
        "--reconciliation",
        type=pathlib.Path,
        default=None,
        help="Path to reconciliation TSV (default: registry/vdpv_lineage_reconciliation.tsv)",
    )
    parser.add_argument(
        "--fasta-dir", type=pathlib.Path, help="Output directory for extracted FASTAs"
    )
    parser.add_argument(
        "--trees-dir", type=pathlib.Path, help="Directory holding the 12 IQ-TREE2 treefiles"
    )
    parser.add_argument("--iqtree-bin", default="iqtree2", help="IQ-TREE2 executable")
    parser.add_argument("--threads", type=int, default=DEFAULT_THREADS)
    parser.add_argument("--prepare-fastas", action="store_true")
    parser.add_argument("--run-trees", action="store_true")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args(argv)

    repo_root = args.repo_root.resolve()
    groups_path = args.groups or (repo_root / "registry/vdpv_lineage_groups.tsv")
    rec_path = args.reconciliation or (repo_root / "registry/vdpv_lineage_reconciliation.tsv")

    report: dict[str, object] = {}
    if args.prepare_fastas:
        if not args.fasta_dir:
            parser.error("--prepare-fastas requires --fasta-dir")
        report["prepare_fastas"] = prepare_fastas(repo_root, rec_path, args.fasta_dir)
    if args.run_trees:
        if not args.fasta_dir or not args.trees_dir:
            parser.error("--run-trees requires --fasta-dir and --trees-dir")
        report["run_trees"] = run_trees(
            args.fasta_dir, args.trees_dir, args.iqtree_bin, args.threads
        )
    if args.verify:
        if not args.trees_dir:
            parser.error("--verify requires --trees-dir")
        report["verify"] = verify_reconciliation(repo_root, groups_path, rec_path, args.trees_dir)
    if not report:
        parser.error("Specify at least one of --prepare-fastas, --run-trees, or --verify")

    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
