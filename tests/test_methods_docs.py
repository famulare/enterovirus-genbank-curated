"""Comprehensive tests for the two-scale methods documentation packet and bibliography."""

from __future__ import annotations

import copy
import csv
import gzip
import importlib.util
import json
import re
import shutil
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location(
    "build_methods_docs", REPO_ROOT / "scripts/build_methods_docs.py"
)
assert _SPEC is not None and _SPEC.loader is not None
bmd = importlib.util.module_from_spec(_SPEC)
sys.modules["build_methods_docs"] = bmd
_SPEC.loader.exec_module(bmd)
METHODS_DIR = REPO_ROOT / "docs/methods"
SOURCES_DIR = METHODS_DIR / "sources"
TEMPLATES_DIR = SOURCES_DIR / "templates"


# --- Independent minimal BibTeX parser (for verification, not sharing builder code) ---


def parse_bibtex(text: str) -> list[dict[str, object]]:
    """Parse BibTeX entries independently, enforcing balanced braces and unique keys."""
    entries: list[dict[str, object]] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "%":
            nl = text.find("\n", i)
            i = n if nl == -1 else nl + 1
            continue
        if ch != "@":
            i += 1
            continue
        m = re.match(r"@([A-Za-z]+)\s*\{\s*([^,\s]+)\s*,", text[i:])
        assert m is not None, f"Malformed BibTeX header near offset {i}: {text[i : i + 60]!r}"
        entry_type = m.group(1).lower()
        citekey = m.group(2)
        i += m.end()
        fields: dict[str, str] = {}
        while i < n:
            while i < n and text[i] in " \t\r\n,":
                i += 1
            if i < n and text[i] == "}":
                i += 1
                break
            fm = re.match(r"([A-Za-z0-9_-]+)\s*=\s*", text[i:])
            assert fm is not None, f"Malformed field in {citekey} near: {text[i : i + 40]!r}"
            fname = fm.group(1).lower()
            i += fm.end()
            assert i < n and text[i] == "{", f"Expected '{{' for {citekey}.{fname}"
            depth = 0
            start = i + 1
            while i < n:
                if text[i] == "{" and (i == 0 or text[i - 1] != "\\"):
                    depth += 1
                elif text[i] == "}" and (i == 0 or text[i - 1] != "\\"):
                    depth -= 1
                    if depth == 0:
                        val = text[start:i]
                        i += 1
                        break
                i += 1
            assert depth == 0, f"Unbalanced braces in {citekey}.{fname}"
            fields[fname] = val
        entries.append({"entry_type": entry_type, "citekey": citekey, "fields": fields})
    return entries


# --- 1. DAG structure and 5 paper-slice closure fixtures ---


def test_graph_valid_and_acyclic() -> None:
    graph = bmd.load_json(SOURCES_DIR / "graph.json")
    topo = bmd.validate_graph(graph, TEMPLATES_DIR)
    assert len(topo) == 21
    assert set(topo) == set(graph["scale2_nodes"])


@pytest.mark.parametrize(
    ("slice_ids", "expected_must_have_std", "expected_only_in_full", "expected_with_curation"),
    [
        (
            ["M0", "M1", "M2", "M3"],
            {
                "T01",
                "T02",
                "T03",
                "T04",
                "T05",
                "T06",
                "T11",
                "T12",
                "C01",
                "C02",
                "C03",
                "C04",
                "C05",
                "C06",
            },
            {"T09"},
            set(),
        ),
        (
            ["M0", "M1", "M4a"],
            {
                "T01",
                "T02",
                "T03",
                "T04",
                "T07",
                "T08",
                "T09",
                "T11",
                "T12",
                "C01",
                "C02",
                "C03",
                "C04",
            },
            set(),
            set(),
        ),
        (
            ["M0", "M4b", "M5"],
            {
                "T01",
                "T02",
                "T03",
                "T04",
                "T05",
                "T07",
                "T08",
                "T10",
                "T11",
                "T12",
                "C01",
                "C02",
                "C03",
                "C05",
            },
            set(),
            {"C04"},
        ),
        (
            ["M0", "M6"],
            {"T01", "T02", "T03", "T11", "T12", "T13", "C01", "C02", "C03"},
            {"T09", "T10"},
            set(),
        ),
        (["M7"], {"C01", "C02", "C07", "C08"}, {"T12"}, set()),
    ],
)
def test_five_paper_slice_closures(
    slice_ids: list[str],
    expected_must_have_std: set[str],
    expected_only_in_full: set[str],
    expected_with_curation: set[str],
) -> None:
    graph = bmd.load_json(SOURCES_DIR / "graph.json")
    std = bmd.compute_closure(graph, slice_ids, closure="standard", with_curation=False)
    full = bmd.compute_closure(graph, slice_ids, closure="full", with_curation=False)
    cur = bmd.compute_closure(graph, slice_ids, closure="standard", with_curation=True)

    assert expected_must_have_std.issubset(set(std))
    for nid in expected_only_in_full:
        assert nid not in std
        assert nid in full
    for nid in expected_with_curation:
        assert nid not in std
        assert nid in cur
    # Canonical order preserved
    order = graph["canonical_order"]
    assert std == sorted(std, key=order.index)
    assert full == sorted(full, key=order.index)


# --- 2. Dual rendering (standalone vs. assembled) ---


def test_dual_rendering_main_and_supplement(tmp_path: Path) -> None:
    # Standalone main files carry snapshot pin + Telescopes to footer
    m1_standalone = (METHODS_DIR / "main/M1-polio-classification.md").read_text(encoding="utf-8")
    assert "> *Snapshot:* `enterovirus-genbank-curated` v6.0.0" in m1_standalone
    assert "**Telescopes to (Scale 2 roots):**" in m1_standalone

    # --assemble --tier main auto-prepends M0, deduplicates pins, appends clean handoff (no heading)
    out_main = tmp_path / "main.md"
    rc = bmd.main(["--assemble", "--tier", "main", "M1", "M3", "-o", str(out_main)])
    assert rc == 0
    txt = out_main.read_text(encoding="utf-8")
    assert "> *Snapshot:*" not in txt
    assert "# Study-Specific Handoff Template" not in txt
    assert "Telescopes to" not in txt
    assert "25,727 records retrieved" in txt  # M0 auto-prepended
    assert "unrefined `VDPV` label" in txt  # M1
    assert "12-tree `IQ-TREE2`" in txt  # M3
    assert "we defined eligibility using" in txt  # handoff paragraph

    # --no-auto-anchor omits M0
    out_m7 = tmp_path / "m7.md"
    rc = bmd.main(["--assemble", "--tier", "main", "--no-auto-anchor", "M7", "-o", str(out_m7)])
    assert rc == 0
    assert "25,727 records retrieved" not in out_m7.read_text(encoding="utf-8")

    # --tier main rejects Scale 2 IDs
    rc = bmd.main(["--assemble", "--tier", "main", "T01"])
    assert rc != 0

    # --tier supplement accepts mixed M*/T*/C* IDs, attaches tables, emits omitted-ref pointers
    out_sup = tmp_path / "sup.md"
    rc = bmd.main(
        ["--assemble", "--tier", "supplement", "--with-tables", "M3", "T13", "-o", str(out_sup)]
    )
    assert rc == 0
    stxt = out_sup.read_text(encoding="utf-8")
    assert "## T06." in stxt
    assert "## T13." in stxt
    assert "*Omitted soft references (expand with `--closure full`):*" in stxt
    assert "### Table S3." in stxt
    assert "### Table S4." in stxt


# --- 3. Independent BibTeX parser and escaping ---


def test_references_bib_valid_and_complete() -> None:
    bib_text = (METHODS_DIR / "references.bib").read_text(encoding="utf-8")
    entries = parse_bibtex(bib_text)
    assert len(entries) == 152
    keys = [e["citekey"] for e in entries]
    assert len(set(keys)) == len(keys)
    assert keys == sorted(keys)

    by_key = {e["citekey"]: e for e in entries}
    assert by_key["Vollnberg2008_Charite"]["entry_type"] == "phdthesis"
    assert "Charit" in by_key["Vollnberg2008_Charite"]["fields"]["school"]
    assert by_key["Vollnberg2008_Charite"]["fields"]["type"] == "Dr. med. dissertation"
    assert "Bernd Olaf" in by_key["Vollnberg2008_Charite"]["fields"]["author"]
    assert by_key["WHO2025_IHR43"]["entry_type"] == "techreport"
    assert by_key["WHO2025_IHR43"]["fields"]["author"] == "{World Health Organization}"
    assert "11-11-2025-statement" in by_key["WHO2025_IHR43"]["fields"]["url"]
    assert "\xa0" not in bib_text
    for e in entries:
        f = e["fields"]
        assert f.get("author"), f"Missing author in {e['citekey']}"
        assert f.get("title"), f"Missing title in {e['citekey']}"
        assert f.get("year"), f"Missing year in {e['citekey']}"
        if e["entry_type"] == "article":
            assert f.get("journal"), f"Missing journal in {e['citekey']}"


def test_bibtex_escaping_and_author_formatting() -> None:
    escaped = bmd.escape_bibtex(r"A & B 50% #1 $x$ _y_ {z} ~ ^ \test")
    assert r"\&" in escaped
    assert r"\%" in escaped
    assert r"\#" in escaped
    assert r"\$" in escaped
    assert r"\_" in escaped
    assert r"\{" in escaped and r"\}" in escaped
    assert r"\textasciitilde{}" in escaped
    assert r"\textasciicircum{}" in escaped
    assert r"\textbackslash{}" in escaped

    # Corporate author protection + name particles
    authors = [
        {"family": "World Health Organization", "given": "", "corporate": True},
        {"family": "van der Avoort", "given": "H G", "corporate": False},
    ]
    formatted = bmd.format_bibtex_authors(authors)
    assert formatted == "{World Health Organization} and van der Avoort, H G"


# --- 4. Citation-support & --subset-bib fixtures ---


def test_subset_bib_semantic_fixtures(tmp_path: Path) -> None:
    # AJ783722.1 -> inherited PV1-ZAF-2001-2 -> PMID:15996707
    # S65446.1 -> reason-only supporting -> PMID:8396686
    # AB180070.1 -> Shimizu2004_PMID15564462 (both direct & inherited);
    # must NOT emit rejected PMID:12404204
    # DQ411554.1 -> Vollnberg2008_RKI (@phdthesis)
    # Duplicate accession AJ783722.1 must be single-counted
    in_file = tmp_path / "cohort.txt"
    in_file.write_text(
        "AJ783722.1\nAJ783722.1\nS65446.1\nAB180070.1\nDQ411554.1\n", encoding="utf-8"
    )
    bib_text, rows = bmd.extract_subset_bib(in_file, REPO_ROOT, SOURCES_DIR)
    parsed = parse_bibtex(bib_text)
    keys = {e["citekey"] for e in parsed}
    assert keys == {
        "Pavlov2005_PMID15996707",
        "Gmyl1993_PMID8396686",
        "Shimizu2004_PMID15564462",
        "Vollnberg2008_Charite",
    }
    assert "12404204" not in bib_text

    by_ck = {r["citekey"]: r for r in rows}
    assert by_ck["Pavlov2005_PMID15996707"]["n_accessions"] == "1"
    assert by_ck["Pavlov2005_PMID15996707"]["n_inherited_only"] == "1"
    assert by_ck["Gmyl1993_PMID8396686"]["n_direct_only"] == "1"
    assert by_ck["Shimizu2004_PMID15564462"]["n_both"] == "1"
    assert by_ck["Vollnberg2008_Charite"]["entry_type"] == "phdthesis"

    # Zero-citation canonical accession -> empty .bib
    with gzip.open(
        REPO_ROOT / "final/canonical/sequence_metadata.tsv.gz", "rt", encoding="utf-8"
    ) as fh:
        can_rows = list(csv.DictReader(fh, delimiter="\t"))
    active_accs = {
        r["accession"]
        for r in bmd.read_tsv(REPO_ROOT / "registry/decisions.tsv")
        if r["status"] == "active"
    }
    zero_acc = next(
        r["version"]
        for r in can_rows
        if r["accession"] not in active_accs and not r["vdpv_lineage_group"]
    )
    z_file = tmp_path / "zero.txt"
    z_file.write_text(f"{zero_acc}\n", encoding="utf-8")
    z_bib, z_rows = bmd.extract_subset_bib(z_file, REPO_ROOT, SOURCES_DIR)
    assert z_bib == ""
    assert z_rows == []

    # Multi-PMID comma list in decisions.tsv (4 PMIDs on one row)
    lit = bmd.load_json(SOURCES_DIR / "literature_metadata.json")["works"]
    multi_rows = [
        r
        for r in bmd.read_tsv(REPO_ROOT / "registry/decisions.tsv")
        if r["status"] == "active" and r["evidence_reference"].count("PMID:") >= 4
    ]
    assert multi_rows, "Expected active 4-PMID comma-list row in decisions.tsv"
    for pmid in re.findall(r"PMID:(\d+)", multi_rows[0]["evidence_reference"]):
        assert f"pmid:{pmid}" in lit


def test_subset_bib_rejects_unknown_and_stale_version(tmp_path: Path) -> None:
    bad_acc = tmp_path / "bad_acc.txt"
    bad_acc.write_text("ZZZZ999999\n", encoding="utf-8")
    with pytest.raises(bmd.BuildError, match="unknown accession"):
        bmd.extract_subset_bib(bad_acc, REPO_ROOT, SOURCES_DIR)

    stale_ver = tmp_path / "stale.txt"
    stale_ver.write_text("AJ783722.99\n", encoding="utf-8")
    with pytest.raises(bmd.BuildError, match="stale/mismatched version"):
        bmd.extract_subset_bib(stale_ver, REPO_ROOT, SOURCES_DIR)


# --- 5. Stack-specific alignment provenance validation ---


def test_stack_specific_alignment_provenance_validation() -> None:
    pv1_path = REPO_ROOT / "final/alignments/PV1_unified.provenance.json"
    ev_path = REPO_ROOT / "final/alignments/EV_unified.provenance.json"
    pv1 = bmd.load_json(pv1_path)
    ev = bmd.load_json(ev_path)

    # Anchored passes without flung_clusters_gapped
    assert "flung_clusters_gapped" not in pv1
    bmd.validate_alignment_provenance(pv1, pv1_path)
    bmd.validate_alignment_provenance(ev, ev_path)

    # Deleting stack-required key fails
    pv1_bad = copy.deepcopy(pv1)
    del pv1_bad["segmentation"]["unsequenced_nt_dropped"]
    with pytest.raises(bmd.BuildError, match="unsequenced_nt_dropped"):
        bmd.validate_alignment_provenance(pv1_bad, pv1_path)

    ev_bad = copy.deepcopy(ev)
    del ev_bad["flung_clusters_gapped"]
    with pytest.raises(bmd.BuildError, match="flung_clusters_gapped"):
        bmd.validate_alignment_provenance(ev_bad, ev_path)


# --- 6. Byte-for-byte parity, manifest closure, template hygiene ---


def test_committed_byte_parity_and_manifest_closure() -> None:
    assert bmd.check_committed(REPO_ROOT, METHODS_DIR) == []
    manifest = bmd.load_json(METHODS_DIR / "methods_manifest.json")
    assert manifest["release_version"] == "6.0.0"
    assert manifest["schema_version"] == "4.0.0"
    for rel, expected_sha in manifest["outputs"].items():
        assert bmd.sha256_file(METHODS_DIR / rel) == expected_sha
    for rel, expected_sha in manifest["direct_inputs"].items():
        assert bmd.sha256_file(REPO_ROOT / rel) == expected_sha


def test_generated_hygiene() -> None:
    for p in sorted(METHODS_DIR.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(METHODS_DIR).as_posix()
        if rel.startswith("sources/") or p.suffix == ".bib":
            continue
        text = p.read_text(encoding="utf-8")
        for pat in (r"\{\{", r"\}\}", r"\bTODO\b", r"\bTBD\b"):
            assert not re.search(pat, text), f"Hygiene failure ({pat}) in {rel}"


# --- 7. Mutation tests (isolated tmp copies) ---


def test_mutation_graph_cycle_and_orphan() -> None:
    graph = bmd.load_json(SOURCES_DIR / "graph.json")
    cyc = copy.deepcopy(graph)
    cyc["scale2_nodes"]["T01"]["requires"] = ["T02"]
    with pytest.raises(bmd.BuildError, match="Cycle"):
        bmd.validate_graph(cyc, TEMPLATES_DIR)

    orp = copy.deepcopy(graph)
    orp["scale2_nodes"]["T99"] = copy.deepcopy(orp["scale2_nodes"]["T01"])
    orp["canonical_order"].append("T99")
    with pytest.raises(bmd.BuildError, match="[Oo]rphan"):
        bmd.validate_graph(orp, TEMPLATES_DIR)


def test_mutation_unknown_template_token() -> None:
    with pytest.raises(bmd.BuildError, match="Unknown template token"):
        bmd.render_template(
            "Count is {{nonexistent_token_xyz}}.", {"release_version": "6.0.0"}, "fake.tmpl"
        )


def test_mutation_check_detects_modified_deleted_extra(tmp_path: Path) -> None:
    mdir = tmp_path / "methods"
    shutil.copytree(METHODS_DIR, mdir)
    assert bmd.check_committed(REPO_ROOT, mdir) == []

    # Mutated file
    readme = mdir / "README.md"
    readme.write_text(readme.read_text(encoding="utf-8") + "\ndrift\n", encoding="utf-8")
    diffs = bmd.check_committed(REPO_ROOT, mdir)
    assert any("MODIFIED" in d and "README.md" in d for d in diffs)

    # Deleted file
    readme.unlink()
    diffs = bmd.check_committed(REPO_ROOT, mdir)
    assert any("MISSING" in d and "README.md" in d for d in diffs)

    # Extra file
    (mdir / "extra_obsolete.md").write_text("junk\n", encoding="utf-8")
    diffs = bmd.check_committed(REPO_ROOT, mdir)
    assert any("OBSOLETE" in d and "extra_obsolete.md" in d for d in diffs)


def test_mutation_snapshot_and_lockfile_errors(tmp_path: Path) -> None:
    sdir = tmp_path / "sources"
    shutil.copytree(SOURCES_DIR, sdir)

    # Altered snapshot.json
    snap_path = sdir / "snapshot.json"
    snap = bmd.load_json(snap_path)
    snap["dataset_commit"] = "0" * 40
    snap_path.write_text(json.dumps(snap), encoding="utf-8")
    with pytest.raises(bmd.BuildError, match="Dataset commit mismatch"):
        bmd.collect_data_context(REPO_ROOT, sdir)

    # Restore snapshot; test duplicate PMID/DOI in lockfile
    shutil.copy(SOURCES_DIR / "snapshot.json", snap_path)
    lit_path = sdir / "literature_metadata.json"
    lit = bmd.load_json(lit_path)
    first_cid = next(k for k in lit["works"] if k.startswith("pmid:"))
    dup = copy.deepcopy(lit["works"][first_cid])
    dup["canonical_id"] = "pmid:999999999"
    dup["citekey"] = "Dup2026_PMID999999999"
    lit["works"]["pmid:999999999"] = dup
    lit_path.write_text(json.dumps(lit), encoding="utf-8")
    with pytest.raises(bmd.BuildError, match="Duplicate"):
        bmd.collect_data_context(REPO_ROOT, sdir)

    # Unmapped supporting PMID
    lit2 = bmd.load_json(SOURCES_DIR / "literature_metadata.json")
    del lit2["works"]["pmid:15996707"]
    lit_path.write_text(json.dumps(lit2), encoding="utf-8")
    with pytest.raises(bmd.BuildError, match="15996707"):
        bmd.collect_data_context(REPO_ROOT, sdir)

    # Restore lockfile; test unclassified evidence_reference
    shutil.copy(SOURCES_DIR / "literature_metadata.json", lit_path)
    alias_path = sdir / "citation_aliases.tsv"
    alias_lines = alias_path.read_text(encoding="utf-8").splitlines()
    alias_path.write_text("\n".join(alias_lines[:1]) + "\n", encoding="utf-8")
    with pytest.raises(bmd.BuildError, match="Unclassified"):
        bmd.collect_data_context(REPO_ROOT, sdir)

    # Restore aliases; test unreviewed reason PMID missing from decision_citation_links.tsv
    shutil.copy(SOURCES_DIR / "citation_aliases.tsv", alias_path)
    links_path = sdir / "decision_citation_links.tsv"
    links_lines = links_path.read_text(encoding="utf-8").splitlines()
    links_path.write_text("\n".join(links_lines[:1]) + "\n", encoding="utf-8")
    with pytest.raises(bmd.BuildError, match="Unreviewed"):
        bmd.collect_data_context(REPO_ROOT, sdir)


# --- 8. Schema headers, evidence-basis counts, quarantined PMIDs, links & density ---


def test_schema_headers_and_no_phantom_symbols() -> None:
    forbidden = (
        "country_iso3",
        "collection_date_range",
        "lineage_class",
        "curator_date",
        "`evgc build`",
    )
    for p in sorted(METHODS_DIR.rglob("*.md")):
        if p.relative_to(METHODS_DIR).as_posix().startswith("sources/"):
            continue
        text = p.read_text(encoding="utf-8")
        for sym in forbidden:
            assert sym not in text, f"Phantom symbol {sym!r} found in {p}"

    # Verify exact 10-column projection_provenance header appears in T11
    with gzip.open(REPO_ROOT / "final/audit/projection_provenance.tsv.gz", "rt") as fh:
        prov_hdr = fh.readline().strip().split("\t")
    t11_text = (METHODS_DIR / "supplement/T11-provenance-invariants-dictionaries.md").read_text(
        encoding="utf-8"
    )
    for col in prov_hdr:
        assert f"`{col}`" in t11_text, f"Missing provenance column {col} in T11"

    # Verify exact 12 transported columns appear in T03
    bm = bmd.load_json(REPO_ROOT / "final/audit/build_manifest.json")
    t03_text = (METHODS_DIR / "supplement/T03-carve-partition-transport.md").read_text(
        encoding="utf-8"
    )
    for col, cov in bm["column_coverage"].items():
        if cov["source"] == "transported":
            assert f"`{col}`" in t03_text, f"Missing transported column {col} in T03"


def test_evidence_basis_counts_match_release() -> None:
    ctx = bmd.collect_data_context(REPO_ROOT, SOURCES_DIR)
    t = ctx["tokens"]
    assert t["cls_vdpv_unrefined"] == "395"
    assert t["cls_wild_ref"] == "20"
    assert t["cls_text_total"] == "567"
    assert t["cls_isolate_linked"] == "188"
    assert t["rescue_byte_identical"] == "14"
    assert t["rescue_distance"] == "9"
    assert t["excluded_membership"] == "172"
    assert t["excluded_carve"] == "4"
    assert t["engineered_polio_rows"] == "41"
    assert t["engineered_npev_rows"] == "5"
    assert t["rep_iso_rows"] == "461"
    assert t["rep_tech_rep_rows"] == "72"
    assert t["rep_clone_rows"] == "48"
    assert t["pv2_cds"] == "6,624" and t["pv2_3ncr"] == "68"
    assert t["pv3_cds"] == "6,621" and t["pv3_3ncr"] == "69"
    assert t["ev_addon_rows"] == "5,152"


@pytest.mark.parametrize(
    ("acc", "bad_pmid", "expected_good_pmid"),
    [
        ("AF405662.1", "11991271", "11896235"),
        ("AY928383.1", "15138183", "16188964"),
        ("AF448782.1", "18034880", "12857906"),
        ("AF083931.1", "18077726", "9738040"),
        ("KF322152.1", "26789505", "24558390"),
    ],
)
def test_quarantined_pmids_excluded_and_lineage_support_retained(
    tmp_path: Path, acc: str, bad_pmid: str, expected_good_pmid: str
) -> None:
    full_bib = (METHODS_DIR / "references.bib").read_text(encoding="utf-8")
    assert f"pmid        = {{{bad_pmid}}}" not in full_bib

    in_file = tmp_path / f"{acc}.txt"
    in_file.write_text(f"{acc}\n", encoding="utf-8")
    bib_text, _ = bmd.extract_subset_bib(in_file, REPO_ROOT, SOURCES_DIR)
    assert f"pmid        = {{{bad_pmid}}}" not in bib_text
    assert f"pmid        = {{{expected_good_pmid}}}" in bib_text


def test_packet_consistency_links_and_parenthesis_density() -> None:
    # Enterovirus supplement omits Table S3 when T06 is absent
    ev_sup = (METHODS_DIR / "presets/total-enterovirus-supplement.md").read_text(encoding="utf-8")
    assert "### Table S1." in ev_sup
    assert "### Table S2." in ev_sup
    assert "### Table S3." not in ev_sup
    assert "### Table S4." in ev_sup

    # Every relative markdown link in generated docs/methods/ resolves to an existing file
    link_re = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
    for p in sorted(METHODS_DIR.rglob("*.md")):
        if p.relative_to(METHODS_DIR).as_posix().startswith("sources/"):
            continue
        for target in link_re.findall(p.read_text(encoding="utf-8")):
            if target.startswith(("http://", "https://", "#")):
                continue
            target_path = (p.parent / target.split("#", 1)[0]).resolve()
            assert target_path.exists(), f"Broken link {target!r} in {p}"

    # Combined Scale 1 parenthetical word share < 15%
    tot_in = 0
    tot_all = 0
    for p in sorted((METHODS_DIR / "main").glob("M*.md")):
        body = [
            ln
            for ln in p.read_text(encoding="utf-8").splitlines()
            if ln.strip()
            and not ln.startswith("#")
            and not ln.startswith(">")
            and not ln.startswith("**Telescopes")
        ][0]
        tot_all += len(body.split())
        buf: list[str] = []
        depth = 0
        for ch in body:
            if ch == "(":
                depth += 1
                if depth == 1:
                    buf.append(" ")
                    continue
            elif ch == ")" and depth > 0:
                depth -= 1
                if depth == 0:
                    buf.append(" ")
                    continue
            if depth > 0:
                buf.append(ch)
        tot_in += len("".join(buf).split())
    assert (100.0 * tot_in / tot_all) < 15.0


def test_round2_counts_retired_key_and_no_verified_overclaim() -> None:
    ctx = bmd.collect_data_context(REPO_ROOT, SOURCES_DIR)
    t = ctx["tokens"]
    assert t["vg_polio_entailed_cls"] == "2,662"
    assert t["dates_day_deposited"] == "6,837"
    assert t["dates_month_deposited"] == "1,456"
    assert t["cls_vdpv_total"] == "465"
    assert t["rec_elig_neither"] == "351"
    assert t["sv1_singleton_rows"] == "219"
    assert t["sv1_grouped_rows"] == "55"
    assert t["multi_app_cell_count"] == "59"

    lit = bmd.load_json(SOURCES_DIR / "literature_metadata.json")
    assert "Vollnberg2008_RKI" in lit["reserved_citekeys"]
    assert (
        "Vollnberg2008_RKI"
        in lit["works"]["dissertation:Vollnberg2008_Charite"]["retired_citekeys"]
    )

    overclaims = ("verified scholarly support", "verified bibliography entries", "verified entries")
    for p in sorted(METHODS_DIR.rglob("*.md")):
        if p.relative_to(METHODS_DIR).as_posix().startswith("sources/"):
            continue
        low = p.read_text(encoding="utf-8").lower()
        for phrase in overclaims:
            assert phrase not in low, f"Overclaim {phrase!r} found in {p}"


@pytest.mark.parametrize(
    ("name", "ids"),
    [
        ("polio-epi", ["M0", "M1", "M2", "M3"]),
        ("polio-genomics", ["M0", "M1", "M4a"]),
        ("comparative-genomics", ["M0", "M4b", "M5"]),
        ("visual-exploration", ["M0", "M6"]),
        ("ai-curation", ["M7"]),
    ],
)
def test_external_exported_supplements_resolve_all_links_and_tables(
    tmp_path: Path, name: str, ids: list[str]
) -> None:
    out = tmp_path / f"{name}.md"
    rc = bmd.main(["--assemble", "--tier", "supplement", "--with-tables", *ids, "-o", str(out)])
    assert rc == 0
    text = out.read_text(encoding="utf-8")

    # Every relative markdown link resolves from tmp_path outside the repository
    link_re = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
    for target in link_re.findall(text):
        if target.startswith(("http://", "https://", "#")):
            continue
        resolved = (out.parent / target.split("#", 1)[0]).resolve()
        assert resolved.exists(), f"Broken exported link {target!r} in {name}"

    # Every Table S1-S4 referenced in prose is present in the exported supplement
    for tid in sorted(set(re.findall(r"Table (S[1-4])\b", text))):
        assert f"### Table {tid}." in text, f"Missing referenced Table {tid} in {name}"


def test_v3_crosstab_m5_dedup_parity_and_commit_order(tmp_path: Path) -> None:
    # Table S3 2D cross-tab counts
    tables_md = (METHODS_DIR / "supplement/tables.md").read_text(encoding="utf-8")
    assert "| Direct ledger decision | 2,274 | 220 | 0 | 2,494 |" in tables_md
    assert "| Same-isolate inference | 249 | 0 | 0 | 249 |" in tables_md
    assert "| No assignment | 0 | 0 | 9 | 9 |" in tables_md
    assert "| **Total** | **2,523** | **220** | **9** | **2,752** |" in tables_md

    # M5 carries denominator caveat standalone, but M0 M4b M5 prints it exactly once
    m5_standalone = (METHODS_DIR / "main/M5-npev-comparator.md").read_text(encoding="utf-8")
    assert "GenBank is not a surveillance denominator." in m5_standalone
    out_main = tmp_path / "m0_m4b_m5.md"
    assert bmd.main(["--assemble", "--tier", "main", "M0", "M4b", "M5", "-o", str(out_main)]) == 0
    assert (
        out_main.read_text(encoding="utf-8").count("GenBank is not a surveillance denominator.")
        == 1
    )

    # T11 states canonical_included = TRUE; C02 commits registry/ before staging
    t11 = (METHODS_DIR / "supplement/T11-provenance-invariants-dictionaries.md").read_text(
        encoding="utf-8"
    )
    assert "canonical_included = TRUE" in t11
    c02 = (METHODS_DIR / "supplement/C02-review-register-signoff.md").read_text(encoding="utf-8")
    assert c02.index("commit the updated `registry/`") < c02.index("6. **Stage, install")
