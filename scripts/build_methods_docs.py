#!/usr/bin/env python3
"""Deterministic two-scale consortium methods packet and BibTeX builder.

Offline by default (`--build`, `--check`, `--assemble`, `--subset-bib`).
Network access occurs only when `--fetch-literature` is invoked explicitly.
Uses Python standard library only; never modifies `src/` or `final/`.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import os
import re
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
METHODS_DIR = ROOT / "docs/methods"
SOURCES_DIR = METHODS_DIR / "sources"
TEMPLATES_DIR = SOURCES_DIR / "templates"

CITATION_RE = re.compile(
    r"\bPMIDs?\s*[:#]?\s*(?P<pmid>\d+(?:,\s*\d{5,9}\b)*)"
    r"|\bPMC(?:ID\s*:?\s*(?:PMC)?)?\s*(?P<pmc>\d+)"
    r"|\b(?P<doi>10\.\d{4,9}/[-._;()/:A-Z0-9]+)",
    re.I,
)
CITEKEY_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")
TOKEN_RE = re.compile(r"\{\{([A-Za-z0-9_]+)\}\}")

PROTECTED_TERMS = (
    "cVDPV2-n",
    "cVDPV2",
    "cVDPV1",
    "cVDPV3",
    "cVDPV-n",
    "cVDPV",
    "iVDPV2",
    "iVDPV1",
    "iVDPV3",
    "iVDPV",
    "aVDPV2",
    "aVDPV",
    "VDPV2-n",
    "VDPV2",
    "VDPV1",
    "VDPV3",
    "VDPV-n",
    "VDPV",
    "WPV1",
    "WPV2",
    "WPV3",
    "WPV",
    "nOPV2",
    "nOPV",
    "mOPV2",
    "mOPV1",
    "mOPV3",
    "bOPV",
    "tOPV",
    "OPV",
    "IPV",
    "VP1",
    "VP2",
    "VP3",
    "VP4",
    "EV-C",
    "EV-A",
    "EV-B",
    "EV-D",
    "EV-D68",
    "EV-A71",
    "GPLN",
    "GPEI",
    "WHO",
    "AFP",
    "RNA",
    "DNA",
    "PCR",
    "Sabin",
    "Mahoney",
    "CODEHOP",
    "IHR",
)

MANUAL_WORKS: dict[str, dict[str, Any]] = {
    "dissertation:Vollnberg2008_Charite": {
        "canonical_id": "dissertation:Vollnberg2008_Charite",
        "citekey": "Vollnberg2008_Charite",
        "entry_type": "phdthesis",
        "identifier_aliases": ["dissertation:Vollnberg2008_Charite"],
        "retired_citekeys": ["Vollnberg2008_RKI"],
        "merged_into": None,
        "pmid": "",
        "pmcid": "",
        "doi": "",
        "authors": [{"family": "Vollnberg", "given": "Bernd Olaf", "corporate": False}],
        "title": (
            "Phänotypische und molekulargenetische Untersuchungen an Poliovirus "
            "Serotyp 1-Isolaten eines Poliovirus-Dauerausscheiders"
        ),
        "type": "Dr. med. dissertation",
        "school": "Charité–Universitätsmedizin Berlin",
        "year": "2008",
        "url": "https://refubium.fu-berlin.de/bitstream/handle/fub188/11823/DissVollnberg-online-1.pdf",
        "note": (
            "Promoted 21 November 2008; work performed at the Robert Koch Institute; "
            "associated with GenBank accessions DQ411554-DQ411569."
        ),
    },
    "report:WHO2025_IHR43": {
        "canonical_id": "report:WHO2025_IHR43",
        "citekey": "WHO2025_IHR43",
        "entry_type": "techreport",
        "identifier_aliases": ["report:WHO2025_IHR43"],
        "retired_citekeys": [],
        "merged_into": None,
        "pmid": "",
        "pmcid": "",
        "doi": "",
        "authors": [{"family": "World Health Organization", "given": "", "corporate": True}],
        "title": "Statement of the Forty-Third Meeting of the Polio IHR Emergency Committee",
        "institution": "World Health Organization",
        "year": "2025",
        "url": (
            "https://www.who.int/news/item/"
            "11-11-2025-statement-of-the-forty-third-meeting-of-the-polio-ihr-emergency-committee"
        ),
        "note": "11 November 2025.",
    },
}

LATEX_ACCENTS = {
    "\u00e0": r"\`{a}",
    "\u00e1": r"\'{a}",
    "\u00e2": r"\^{a}",
    "\u00e3": r"\~{a}",
    "\u00e4": r"\"{a}",
    "\u00e5": r"\aa{}",
    "\u00e7": r"\c{c}",
    "\u00e8": r"\`{e}",
    "\u00e9": r"\'{e}",
    "\u00ea": r"\^{e}",
    "\u00eb": r"\"{e}",
    "\u00ec": r"\`{i}",
    "\u00ed": r"\'{i}",
    "\u00ee": r"\^{i}",
    "\u00ef": r"\"{i}",
    "\u00f1": r"\~{n}",
    "\u00f2": r"\`{o}",
    "\u00f3": r"\'{o}",
    "\u00f4": r"\^{o}",
    "\u00f5": r"\~{o}",
    "\u00f6": r"\"{o}",
    "\u00f8": r"\o{}",
    "\u00f9": r"\`{u}",
    "\u00fa": r"\'{u}",
    "\u00fb": r"\^{u}",
    "\u00fc": r"\"{u}",
    "\u00fd": r"\'{y}",
    "\u00ff": r"\"{y}",
    "\u00df": r"\ss{}",
    "\u00c0": r"\`{A}",
    "\u00c1": r"\'{A}",
    "\u00c2": r"\^{A}",
    "\u00c3": r"\~{A}",
    "\u00c4": r"\"{A}",
    "\u00c5": r"\AA{}",
    "\u00c7": r"\c{C}",
    "\u00c8": r"\`{E}",
    "\u00c9": r"\'{E}",
    "\u00ca": r"\^{E}",
    "\u00cb": r"\"{E}",
    "\u00cd": r"\'{I}",
    "\u00d1": r"\~{N}",
    "\u00d3": r"\'{O}",
    "\u00d6": r"\"{O}",
    "\u00d8": r"\O{}",
    "\u00da": r"\'{U}",
    "\u00dc": r"\"{U}",
    "\u0107": r"\'{c}",
    "\u010d": r"\v{c}",
    "\u011f": r"\u{g}",
    "\u0131": r"\i{}",
    "\u0142": r"\l{}",
    "\u0144": r"\'{n}",
    "\u0159": r"\v{r}",
    "\u015f": r"\c{s}",
    "\u0161": r"\v{s}",
    "\u017e": r"\v{z}",
    "\u2013": "--",
    "\u2014": "---",
    "\u2018": "`",
    "\u2019": "'",
    "\u201c": "``",
    "\u201d": "''",
    "\u00a0": " ",
}


class BuildError(RuntimeError):
    """Fail-closed error for methods packet and bibliography builds."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def read_tsv(path: Path) -> list[dict[str, str]]:
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle, delimiter="\t"))
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def parse_citation_cff(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if ":" not in line or line.startswith(" ") or line.startswith("-"):
            continue
        key, val = line.split(":", 1)
        val = val.strip().strip('"').strip("'")
        if key.strip() in {"title", "version", "date-released", "commit", "license"}:
            out[key.strip()] = val
    for required in ("title", "version", "date-released", "commit", "license"):
        if not out.get(required):
            raise BuildError(f"CITATION.cff missing required key: {required}")
    return out


def parse_query_date(path: Path) -> str:
    matches = re.findall(r"^Date run:\s*(.+)$", path.read_text(encoding="utf-8"), re.M)
    if len(matches) != 1:
        raise BuildError(f"Expected unique 'Date run:' line in {path}, found {len(matches)}")
    raw = matches[0].strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        return raw
    months = {
        "january": "01",
        "february": "02",
        "march": "03",
        "april": "04",
        "may": "05",
        "june": "06",
        "july": "07",
        "august": "08",
        "september": "09",
        "october": "10",
        "november": "11",
        "december": "12",
    }
    m = re.fullmatch(r"([A-Za-z]+)\s+(\d{1,2}),\s*(\d{4})", raw)
    if not m:
        raise BuildError(f"Unparseable Date run in {path}: {raw!r}")
    mon = months.get(m.group(1).lower())
    if not mon:
        raise BuildError(f"Unknown month in Date run: {raw!r}")
    return f"{m.group(3)}-{mon}-{int(m.group(2)):02d}"


def extract_regex_identifiers(text: str) -> list[str]:
    """Extract normalized pmid/pmc/doi identifiers using list-aware matching."""
    found: list[str] = []
    for match in CITATION_RE.finditer(text or ""):
        kind = match.lastgroup
        if kind == "pmid":
            for num in match.group("pmid").split(","):
                cleaned = num.strip()
                if cleaned:
                    found.append(f"pmid:{cleaned}")
        elif kind == "pmc":
            found.append(f"pmc:{match.group('pmc').strip()}")
        elif kind == "doi":
            val = match.group("doi").lower().rstrip(".,;")
            if val.endswith(")") and val.count("(") < val.count(")"):
                val = val[:-1]
            found.append(f"doi:{val}")
    return sorted(set(found))


def load_citation_aliases(sources_dir: Path) -> list[dict[str, str]]:
    path = sources_dir / "citation_aliases.tsv"
    if not path.is_file():
        raise BuildError(f"Missing citation alias table: {path}")
    return read_tsv(path)


def load_decision_citation_links(sources_dir: Path) -> dict[tuple[str, str, str], dict[str, str]]:
    path = sources_dir / "decision_citation_links.tsv"
    if not path.is_file():
        raise BuildError(f"Missing decision citation links table: {path}")
    links: dict[tuple[str, str, str], dict[str, str]] = {}
    for row in read_tsv(path):
        role = row["role"].strip()
        if role not in {"supporting", "contextual", "rejected"}:
            raise BuildError(f"Invalid role {role!r} in {path}")
        key = (row["decision_id"].strip(), row["ledger_field"].strip(), row["identifier"].strip())
        if key in links:
            raise BuildError(f"Duplicate key in {path}: {key}")
        links[key] = row
    return links


def classify_reference_string(
    text: str, aliases: Sequence[Mapping[str, str]]
) -> tuple[str, list[str]]:
    """Classify a non-empty reference string into (category, [identifiers])."""
    s = (text or "").strip()
    if not s:
        return "empty", []
    # Check exact scholarly aliases first
    for rule in aliases:
        if rule["match_type"] == "exact" and s == rule["pattern"]:
            cid = rule["canonical_id"].strip()
            return rule["category"], ([cid] if cid else [])
    ids = extract_regex_identifiers(s)
    if ids:
        return "scholarly", ids
    for rule in aliases:
        if rule["match_type"] == "regex" and re.search(rule["pattern"], s):
            cid = rule["canonical_id"].strip()
            return rule["category"], ([cid] if cid else [])
    raise BuildError(f"Unclassified reference string: {s!r}")


def collect_active_citations(
    repo_root: Path,
    sources_dir: Path,
) -> tuple[
    dict[str, set[str]],
    dict[str, set[str]],
    dict[str, list[dict[str, str]]],
    set[str],
]:
    """Scan active decisions, lineage groups, and decision_sources fail-closed.

    Returns:
      decision_supporting: {decision_id: set(raw_identifiers)}
      group_supporting: {lineage_group_id: set(raw_identifiers)}
      active_decisions_by_acc: {accession: [decision_row, ...]}
      all_supporting_ids: set(raw_identifiers)
    """
    aliases = load_citation_aliases(sources_dir)
    link_overrides = load_decision_citation_links(sources_dir)

    decisions = read_tsv(repo_root / "registry/decisions.tsv")
    active_by_id = {d["decision_id"]: d for d in decisions if d["status"] == "active"}
    active_by_acc: dict[str, list[dict[str, str]]] = defaultdict(list)
    for d in active_by_id.values():
        if d["accession"].strip():
            active_by_acc[d["accession"].strip()].append(d)

    decision_supporting: dict[str, set[str]] = defaultdict(set)
    ev_ref_ids_by_decision: dict[str, set[str]] = defaultdict(set)

    for did, d in sorted(active_by_id.items()):
        ev = (d.get("evidence_reference") or "").strip()
        if ev:
            cat, ids = classify_reference_string(ev, aliases)
            if cat == "scholarly":
                for ident in ids:
                    ev_ref_ids_by_decision[did].add(ident)
                    override = link_overrides.get((did, "evidence_reference", ident))
                    role = override["role"] if override else "supporting"
                    if role == "supporting":
                        decision_supporting[did].add(ident)
        # Scan reason and notes for citations; require explicit review if not already in ev_ref
        for fld in ("reason", "notes"):
            for ident in extract_regex_identifiers(d.get(fld) or ""):
                if ident in ev_ref_ids_by_decision[did]:
                    continue
                override = link_overrides.get((did, fld, ident))
                if override is None:
                    raise BuildError(
                        f"Unreviewed non-evidence_reference citation ({did}, {fld}, {ident}). "
                        "Add an explicit row to docs/methods/sources/decision_citation_links.tsv."
                    )
                if override["role"] == "supporting":
                    decision_supporting[did].add(ident)

    # Cross-check against final/audit/decision_sources.tsv.gz if present
    ds_path = repo_root / "final/audit/decision_sources.tsv.gz"
    if ds_path.is_file():
        for row in read_tsv(ds_path):
            did = row["decision_id"]
            if did not in active_by_id or row["kind"] != "citation":
                continue
            fld = row["ledger_field"]
            ident = row["reference"]
            if fld == "evidence_reference":
                if ident not in ev_ref_ids_by_decision[did]:
                    raise BuildError(
                        f"decision_sources.tsv.gz cites ({did}, {fld}, {ident}) missed by extractor"
                    )
            elif (
                ident not in ev_ref_ids_by_decision[did] and (did, fld, ident) not in link_overrides
            ):
                raise BuildError(
                    f"decision_sources.tsv.gz non-evidence citation ({did}, {fld}, "
                    f"{ident}) missing from decision_citation_links.tsv"
                )

    group_supporting: dict[str, set[str]] = defaultdict(set)
    for g in read_tsv(repo_root / "registry/vdpv_lineage_groups.tsv"):
        if g.get("status") != "active":
            continue
        gid = g["lineage_group_id"].strip()
        ref_str = (g.get("key_evidence_references") or "").strip()
        if ref_str:
            cat, ids = classify_reference_string(ref_str, aliases)
            if cat == "scholarly":
                group_supporting[gid].update(ids)

    all_supporting: set[str] = set()
    for s in decision_supporting.values():
        all_supporting.update(s)
    for s in group_supporting.values():
        all_supporting.update(s)

    return decision_supporting, group_supporting, active_by_acc, all_supporting


# --- Literature fetching & citekey assignment --------------------------------


def _http_get_json(url: str, *, retries: int = 3) -> Any:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "enterovirus-genbank-curated/6.0.0 (methods-builder)"},
    )
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError):
            if attempt == retries - 1:
                raise
            time.sleep(1.0 * (attempt + 1))
    raise BuildError(f"Failed HTTP JSON fetch: {url}")


def _http_get_text(url: str, *, retries: int = 3) -> str:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "enterovirus-genbank-curated/6.0.0 (methods-builder)"},
    )
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read().decode("utf-8")
        except (urllib.error.URLError, TimeoutError):
            if attempt == retries - 1:
                raise
            time.sleep(1.0 * (attempt + 1))
    raise BuildError(f"Failed HTTP text fetch: {url}")


def ascii_surname(name: str) -> str:
    norm = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^A-Za-z0-9]+", "", norm)
    if not cleaned:
        return "Anonymous"
    if not cleaned[0].isalpha():
        cleaned = "A" + cleaned
    return cleaned[0].upper() + cleaned[1:]


def assign_citekey(
    work: Mapping[str, Any],
    reserved: set[str],
) -> str:
    authors = work.get("authors") or []
    first = authors[0]["family"] if authors else "Anonymous"
    if authors and authors[0].get("corporate"):
        surname = ascii_surname(first.split()[0])
    else:
        surname = ascii_surname(first)
    year = str(work.get("year") or "nd")
    pmid = (work.get("pmid") or "").strip()
    doi = (work.get("doi") or "").strip().lower()

    if pmid:
        candidate = f"{surname}{year}_PMID{pmid}"
        if candidate not in reserved and CITEKEY_RE.match(candidate):
            return candidate
    elif doi:
        suffix = doi.split("/", 1)[1] if "/" in doi else doi
        abbrev = re.sub(r"[^A-Za-z0-9]+", "", suffix)
        if abbrev and len(abbrev) <= 20 and not abbrev.isdigit():
            candidate = f"{surname}{year}_{abbrev}"
            if candidate not in reserved and CITEKEY_RE.match(candidate):
                return candidate
        for letter in "abcdefghijklmnopqrstuvwxyz":
            candidate = f"{surname}{year}{letter}"
            if candidate not in reserved and CITEKEY_RE.match(candidate):
                return candidate
    else:
        slug = re.sub(r"[^A-Za-z0-9]+", "", work["canonical_id"].split(":", 1)[-1])[:16]
        candidate = f"{surname}{year}_{slug}" if slug else f"{surname}{year}"
        if candidate not in reserved and CITEKEY_RE.match(candidate):
            return candidate
        for letter in "abcdefghijklmnopqrstuvwxyz":
            cand = f"{candidate}{letter}"
            if cand not in reserved and CITEKEY_RE.match(cand):
                return cand
    raise BuildError(f"Could not assign unique citekey for {work['canonical_id']}")


def _parse_pubmed_xml(xml_text: str) -> dict[str, dict[str, Any]]:
    root = ET.fromstring(xml_text)
    out: dict[str, dict[str, Any]] = {}
    for article in root.findall(".//PubmedArticle"):
        pmid_el = article.find(".//MedlineCitation/PMID")
        if pmid_el is None or not pmid_el.text:
            continue
        pmid = pmid_el.text.strip()
        art = article.find(".//Article")
        if art is None:
            continue
        title = (
            "".join(art.find("ArticleTitle").itertext()).strip().rstrip(".")
            if art.find("ArticleTitle") is not None
            else ""
        )
        journal_el = art.find("Journal")
        journal = ""
        volume = ""
        issue = ""
        year = ""
        if journal_el is not None:
            j_iso = journal_el.find("ISOAbbreviation")
            j_title = journal_el.find("Title")
            journal = (
                (j_iso.text if j_iso is not None and j_iso.text else "")
                or (j_title.text if j_title is not None and j_title.text else "")
            ).strip()
            ji = journal_el.find("JournalIssue")
            if ji is not None:
                v_el = ji.find("Volume")
                i_el = ji.find("Issue")
                volume = (v_el.text or "").strip() if v_el is not None else ""
                issue = (i_el.text or "").strip() if i_el is not None else ""
                pd = ji.find("PubDate")
                if pd is not None:
                    y_el = pd.find("Year")
                    md_el = pd.find("MedlineDate")
                    if y_el is not None and y_el.text:
                        year = y_el.text.strip()
                    elif md_el is not None and md_el.text:
                        ym = re.search(r"(19|20)\d{2}", md_el.text)
                        year = ym.group(0) if ym else ""
        pages = ""
        pg_el = art.find("Pagination/MedlinePgn")
        if pg_el is not None and pg_el.text:
            pages = pg_el.text.strip()
        else:
            eloc = art.find("ELocationID[@EIdType='pii']")
            if eloc is not None and eloc.text:
                pages = eloc.text.strip()

        authors: list[dict[str, Any]] = []
        for au in art.findall("AuthorList/Author"):
            coll = au.find("CollectiveName")
            if coll is not None and coll.text:
                authors.append({"family": coll.text.strip(), "given": "", "corporate": True})
                continue
            last = au.find("LastName")
            fore = au.find("ForeName")
            init = au.find("Initials")
            if last is not None and last.text:
                given = (
                    (fore.text or "").strip()
                    if fore is not None and fore.text
                    else (init.text or "").strip()
                    if init is not None and init.text
                    else ""
                )
                authors.append({"family": last.text.strip(), "given": given, "corporate": False})

        doi = ""
        pmcid = ""
        for aid in article.findall(".//PubmedData/ArticleIdList/ArticleId"):
            t = aid.attrib.get("IdType", "")
            val = (aid.text or "").strip()
            if t == "doi" and val:
                doi = val.lower()
            elif t == "pmc" and val:
                pmcid = val.upper() if val.upper().startswith("PMC") else f"PMC{val}"

        aliases = [f"pmid:{pmid}"]
        if pmcid:
            aliases.append(f"pmc:{pmcid.removeprefix('PMC')}")
        if doi:
            aliases.append(f"doi:{doi}")

        out[f"pmid:{pmid}"] = {
            "canonical_id": f"pmid:{pmid}",
            "entry_type": "article",
            "identifier_aliases": sorted(set(aliases)),
            "retired_citekeys": [],
            "merged_into": None,
            "pmid": pmid,
            "pmcid": pmcid,
            "doi": doi,
            "authors": authors,
            "title": title,
            "journal": journal,
            "year": year,
            "volume": volume,
            "number": issue,
            "pages": pages,
            "url": "",
            "note": "",
        }
    return out


def fetch_literature(repo_root: Path, sources_dir: Path, email: str = "") -> Path:
    """Resolve all supporting scholarly identifiers and write literature_metadata.json."""
    _, _, _, all_ids = collect_active_citations(repo_root, sources_dir)
    lock_path = sources_dir / "literature_metadata.json"
    existing = (
        load_json(lock_path)
        if lock_path.is_file()
        else {"schema": 1, "reserved_citekeys": [], "works": {}}
    )
    existing_works: dict[str, dict[str, Any]] = existing.get("works", {})
    reserved: set[str] = set(existing.get("reserved_citekeys", []))
    for w in existing_works.values():
        if w.get("citekey"):
            reserved.add(w["citekey"])
        reserved.update(w.get("retired_citekeys", []))

    # Map existing aliases to existing canonical_ids to preserve citekeys
    alias_to_existing: dict[str, str] = {}
    for cid, w in existing_works.items():
        for a in w.get("identifier_aliases", [cid]):
            alias_to_existing[a] = cid

    pmids: set[str] = {i.split(":", 1)[1] for i in all_ids if i.startswith("pmid:")}
    pmcs: set[str] = {i.split(":", 1)[1] for i in all_ids if i.startswith("pmc:")}
    dois: set[str] = {i.split(":", 1)[1] for i in all_ids if i.startswith("doi:")}

    # 1. Convert PMCIDs to PMIDs via NCBI ID Converter
    pmc_to_pmid: dict[str, str] = {}
    pmc_list = sorted(pmcs)
    for start in range(0, len(pmc_list), 50):
        batch = [f"PMC{p}" for p in pmc_list[start : start + 50]]
        params = {"ids": ",".join(batch), "format": "json"}
        if email:
            params["email"] = email
        url = "https://www.ncbi.nlm.nih.gov/pmc/utils/idconv/v1.0/?" + urllib.parse.urlencode(
            params
        )
        data = _http_get_json(url)
        for rec in data.get("records", []):
            pmcid = (rec.get("pmcid") or "").upper().removeprefix("PMC")
            pmid = str(rec.get("pmid") or "").strip()
            if pmcid and pmid:
                pmc_to_pmid[pmcid] = pmid
                pmids.add(pmid)
        time.sleep(0.35)

    # 2. Check if DOIs have PMIDs in PubMed
    doi_to_pmid: dict[str, str] = {}
    for doi in sorted(dois):
        params = {"db": "pubmed", "term": f'"{doi}"[AID]', "retmode": "json"}
        if email:
            params["email"] = email
        url = (
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?"
            + urllib.parse.urlencode(params)
        )
        data = _http_get_json(url)
        ids = data.get("esearchresult", {}).get("idlist", [])
        if len(ids) == 1:
            doi_to_pmid[doi] = ids[0]
            pmids.add(ids[0])
        time.sleep(0.35)

    # 3. Batch efetch all PMIDs
    works: dict[str, dict[str, Any]] = {}
    pmid_list = sorted(pmids, key=int)
    for start in range(0, len(pmid_list), 50):
        batch = pmid_list[start : start + 50]
        params = {"db": "pubmed", "id": ",".join(batch), "retmode": "xml"}
        if email:
            params["email"] = email
        url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?" + urllib.parse.urlencode(
            params
        )
        xml_text = _http_get_text(url)
        fetched = _parse_pubmed_xml(xml_text)
        works.update(fetched)
        time.sleep(0.4)

    # Attach PMC and DOI aliases onto fetched PMID works
    for pmc, pmid in pmc_to_pmid.items():
        cid = f"pmid:{pmid}"
        if cid in works:
            aliases = set(works[cid]["identifier_aliases"])
            aliases.add(f"pmc:{pmc}")
            works[cid]["identifier_aliases"] = sorted(aliases)
            if not works[cid]["pmcid"]:
                works[cid]["pmcid"] = f"PMC{pmc}"
    for doi, pmid in doi_to_pmid.items():
        cid = f"pmid:{pmid}"
        if cid in works:
            aliases = set(works[cid]["identifier_aliases"])
            aliases.add(f"doi:{doi}")
            works[cid]["identifier_aliases"] = sorted(aliases)
            if not works[cid]["doi"]:
                works[cid]["doi"] = doi

    # 4. Fetch remaining DOI-only works via Crossref
    unresolved_dois = sorted(d for d in dois if d not in doi_to_pmid)
    for doi in unresolved_dois:
        url = f"https://api.crossref.org/works/{urllib.parse.quote(doi, safe='')}"
        msg = _http_get_json(url).get("message", {})
        authors: list[dict[str, Any]] = []
        for au in msg.get("author", []):
            if au.get("name"):
                authors.append({"family": au["name"].strip(), "given": "", "corporate": True})
            elif au.get("family"):
                authors.append(
                    {
                        "family": au["family"].strip(),
                        "given": (au.get("given") or "").strip(),
                        "corporate": False,
                    }
                )
        title = (msg.get("title") or [""])[0].strip().rstrip(".")
        journal = (msg.get("short-container-title") or msg.get("container-title") or [""])[
            0
        ].strip()
        year = ""
        for date_key in ("published-print", "published-online", "issued", "created"):
            parts = (msg.get(date_key) or {}).get("date-parts") or []
            if parts and parts[0]:
                year = str(parts[0][0])
                break
        works[f"doi:{doi}"] = {
            "canonical_id": f"doi:{doi}",
            "entry_type": "article",
            "identifier_aliases": [f"doi:{doi}"],
            "retired_citekeys": [],
            "merged_into": None,
            "pmid": "",
            "pmcid": "",
            "doi": doi,
            "authors": authors,
            "title": title,
            "journal": journal,
            "year": year,
            "volume": str(msg.get("volume") or "").strip(),
            "number": str(msg.get("issue") or "").strip(),
            "pages": str(msg.get("page") or msg.get("article-number") or "").strip(),
            "url": f"https://doi.org/{doi}",
            "note": "",
        }
        time.sleep(0.35)

    # 5. Add manual dissertations & institutional reports
    for cid, spec in MANUAL_WORKS.items():
        if cid in all_ids:
            works[cid] = json.loads(json.dumps(spec))

    # 6. Assign or preserve persistent citekeys
    for cid in sorted(works):
        w = works[cid]
        prior_cid = None
        for a in w["identifier_aliases"]:
            if a in alias_to_existing:
                prior_cid = alias_to_existing[a]
                break
        if prior_cid and prior_cid in existing_works:
            w["citekey"] = existing_works[prior_cid]["citekey"]
            w["retired_citekeys"] = sorted(
                set(existing_works[prior_cid].get("retired_citekeys", []))
            )
        elif w.get("citekey"):
            reserved.add(w["citekey"])
        else:
            key = assign_citekey(w, reserved)
            w["citekey"] = key
            reserved.add(key)

    # Verify 100% of supporting identifiers resolve
    resolved_aliases = {a for w in works.values() for a in w["identifier_aliases"]}
    missing = sorted(all_ids - resolved_aliases)
    if missing:
        raise BuildError(f"Unresolved supporting identifiers after fetch: {missing}")

    payload = {
        "schema": 1,
        "reserved_citekeys": sorted(reserved),
        "works": {k: works[k] for k in sorted(works)},
    }
    lock_path.write_text(
        json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return lock_path


# --- BibTeX escaping & rendering ---------------------------------------------


def escape_bibtex(text: str, *, protect_terms: bool = False) -> str:
    s = re.sub(r"\s+", " ", unicodedata.normalize("NFC", text or "")).strip()
    out: list[str] = []
    for ch in s:
        if ch in LATEX_ACCENTS:
            out.append(LATEX_ACCENTS[ch])
        elif ch == "\\":
            out.append(r"\textbackslash{}")
        elif ch == "{":
            out.append(r"\{")
        elif ch == "}":
            out.append(r"\}")
        elif ch in "&%_$#":
            out.append("\\" + ch)
        elif ch == "~":
            out.append(r"\textasciitilde{}")
        elif ch == "^":
            out.append(r"\textasciicircum{}")
        else:
            out.append(ch)
    res = "".join(out)
    if protect_terms:
        for term in PROTECTED_TERMS:
            res = re.sub(rf"(?<!\{{)\b({re.escape(term)})\b(?!\}})", r"{\1}", res)
    return res


def format_bibtex_authors(authors: Sequence[Mapping[str, Any]]) -> str:
    formatted: list[str] = []
    for au in authors:
        family = escape_bibtex(str(au.get("family") or "").strip())
        given = escape_bibtex(str(au.get("given") or "").strip())
        if au.get("corporate"):
            formatted.append("{" + family + "}")
        elif given:
            formatted.append(f"{family}, {given}")
        else:
            formatted.append(family)
    return " and ".join(formatted)


def render_bibtex_entry(work: Mapping[str, Any]) -> str:
    etype = work["entry_type"]
    citekey = work["citekey"]
    if not CITEKEY_RE.match(citekey):
        raise BuildError(f"Invalid BibTeX citekey: {citekey!r}")
    fields: list[tuple[str, str]] = []
    if work.get("authors"):
        fields.append(("author", format_bibtex_authors(work["authors"])))
    if work.get("title"):
        fields.append(("title", escape_bibtex(work["title"], protect_terms=True)))
    if etype == "article" and work.get("journal"):
        fields.append(("journal", escape_bibtex(work["journal"])))
    elif etype == "phdthesis":
        if work.get("type"):
            fields.append(("type", escape_bibtex(work["type"])))
        if work.get("school"):
            fields.append(("school", escape_bibtex(work["school"])))
    elif etype in {"techreport", "misc"} and work.get("institution"):
        fields.append(("institution", escape_bibtex(work["institution"])))
    if work.get("year"):
        fields.append(("year", str(work["year"]).strip()))
    for fld in ("volume", "number", "pages"):
        if work.get(fld):
            fields.append((fld, escape_bibtex(str(work[fld]).strip())))
    if work.get("doi"):
        fields.append(("doi", str(work["doi"]).strip()))
    if work.get("pmid"):
        fields.append(("pmid", str(work["pmid"]).strip()))
    if work.get("pmcid"):
        fields.append(("pmcid", str(work["pmcid"]).strip()))
    if work.get("url"):
        fields.append(("url", str(work["url"]).strip()))
    if work.get("note"):
        fields.append(("note", escape_bibtex(str(work["note"]).strip())))
    lines = [f"@{etype}{{{citekey},"]
    for idx, (k, v) in enumerate(fields):
        comma = "," if idx < len(fields) - 1 else ""
        lines.append(f"  {k:<11} = {{{v}}}{comma}")
    lines.append("}")
    return "\n".join(lines)


def validate_literature_lock(
    lock: Mapping[str, Any],
) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    """Validate uniqueness of citekeys, PMIDs, PMCIDs, and DOIs in lockfile."""
    works: dict[str, dict[str, Any]] = lock.get("works", {})
    seen_keys: set[str] = set()
    seen_aliases: dict[str, str] = {}
    for cid, w in works.items():
        if w.get("merged_into"):
            continue
        key = w.get("citekey", "")
        if not CITEKEY_RE.match(key):
            raise BuildError(f"Invalid citekey {key!r} on {cid}")
        if key in seen_keys:
            raise BuildError(f"Duplicate citekey {key!r} in literature_metadata.json")
        seen_keys.add(key)
        for alias in w.get("identifier_aliases", [cid]):
            norm = alias.strip().lower() if alias.startswith("doi:") else alias.strip()
            if norm in seen_aliases and seen_aliases[norm] != cid:
                raise BuildError(
                    f"Duplicate identifier {norm!r} across works {seen_aliases[norm]} and {cid}"
                )
            seen_aliases[norm] = cid
    return works, seen_aliases


# --- DAG validation & topological closure ------------------------------------


def validate_graph(graph: Mapping[str, Any], templates_dir: Path) -> list[str]:
    """Validate DAG acyclicity over requires U references, zero orphans, and templates."""
    nodes: dict[str, dict[str, Any]] = graph["scale2_nodes"]
    blocks: dict[str, dict[str, Any]] = graph["scale1_blocks"]
    order: list[str] = graph["canonical_order"]
    valid_tables = set(graph["tables"])

    if set(order) != set(nodes):
        raise BuildError("graph.json canonical_order does not match scale2_nodes keys")

    indeg = dict.fromkeys(nodes, 0)
    adj: dict[str, list[str]] = {n: [] for n in nodes}
    for n, spec in nodes.items():
        for t in spec.get("tables", []):
            if t not in valid_tables:
                raise BuildError(f"Node {n} references unknown table {t}")
        comp = spec.get("companion_curation")
        if comp and comp not in nodes:
            raise BuildError(f"Node {n} has unknown companion_curation {comp}")
        for dep in list(spec.get("requires", [])) + list(spec.get("references", [])):
            if dep not in nodes:
                raise BuildError(f"Node {n} depends on unknown node {dep}")
            adj[dep].append(n)
            indeg[n] += 1

    queue = sorted([n for n, d in indeg.items() if d == 0], key=order.index)
    topo: list[str] = []
    while queue:
        u = queue.pop(0)
        topo.append(u)
        for v in adj[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                queue.append(v)
                queue.sort(key=order.index)
    if len(topo) != len(nodes):
        cycle_nodes = sorted(set(nodes) - set(topo))
        raise BuildError(f"Cycle detected in graph.json involving: {cycle_nodes}")

    # Verify every Scale 2 node is reachable from at least one Scale 1 block
    reached = compute_closure(graph, list(blocks.keys()), closure="standard", with_curation=False)
    orphans = sorted(set(nodes) - set(reached))
    if orphans:
        raise BuildError(f"Orphan Scale 2 nodes unreachable from Scale 1: {orphans}")

    # Verify template registration if templates directory exists
    if templates_dir.is_dir():
        registered: set[str] = set()
        for spec in blocks.values():
            registered.add(spec["template"])
        for spec in nodes.values():
            registered.add(spec["template"])
        for spec in graph["presets"].values():
            if spec.get("main_template"):
                registered.add(spec["main_template"])
        for spec in graph["aux_templates"].values():
            registered.add(spec["template"])
        on_disk = {
            p.relative_to(templates_dir).as_posix()
            for p in templates_dir.rglob("*.tmpl")
            if p.is_file()
        }
        unreg = sorted(on_disk - registered)
        if unreg:
            raise BuildError(f"Unregistered template files under {templates_dir}: {unreg}")
        missing = sorted(registered - on_disk)
        if missing:
            raise BuildError(f"Registered template files missing on disk: {missing}")

    return topo


def compute_closure(
    graph: Mapping[str, Any],
    items: Sequence[str],
    *,
    closure: str = "standard",
    with_curation: bool = False,
) -> list[str]:
    """Compute canonical topological closure of Scale 2 nodes for given M*/T*/C* IDs."""
    blocks: dict[str, dict[str, Any]] = graph["scale1_blocks"]
    nodes: dict[str, dict[str, Any]] = graph["scale2_nodes"]
    if closure not in {"standard", "full"}:
        raise BuildError(f"Invalid closure mode: {closure!r}")

    stack: list[str] = []
    for item in items:
        if item in blocks:
            stack.extend(blocks[item]["telescopes_to"])
        elif item in nodes:
            stack.append(item)
        else:
            raise BuildError(f"Unknown block or node ID: {item!r}")

    seen: set[str] = set()
    while stack:
        u = stack.pop()
        if u in seen:
            continue
        seen.add(u)
        for dep in nodes[u].get("requires", []):
            stack.append(dep)
        if closure == "full":
            for dep in nodes[u].get("references", []):
                stack.append(dep)
        if with_curation and nodes[u].get("companion_curation"):
            stack.append(nodes[u]["companion_curation"])

    # Sort deterministically respecting both topological edges and canonical_order
    # Since graph is acyclic over requires U references, topological order is valid for any subset.
    topo = _topological_order(graph)
    return [n for n in topo if n in seen]


def _topological_order(graph: Mapping[str, Any]) -> list[str]:
    nodes = graph["scale2_nodes"]
    order = graph["canonical_order"]
    indeg = dict.fromkeys(nodes, 0)
    adj: dict[str, list[str]] = {n: [] for n in nodes}
    for n, spec in nodes.items():
        for dep in list(spec.get("requires", [])) + list(spec.get("references", [])):
            adj[dep].append(n)
            indeg[n] += 1
    q = sorted([n for n, d in indeg.items() if d == 0], key=order.index)
    topo: list[str] = []
    while q:
        u = q.pop(0)
        topo.append(u)
        for v in adj[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)
                q.sort(key=order.index)
    return topo


# --- Authoritative data bindings & validation --------------------------------


def validate_alignment_provenance(prov: Mapping[str, Any], path: Path) -> None:
    """Stack-specific provenance key validation (anchored vs unified)."""
    stack = prov.get("stack")
    if stack not in {"anchored", "unified"}:
        raise BuildError(f"{path}: invalid or missing stack={stack!r}")
    for key in (
        "name",
        "rows",
        "width_nt",
        "block_widths",
        "blocks_present",
        "threads",
        "tool_identity",
        "artifact_sha256",
        "covariance_models",
        "segmentation",
    ):
        if key not in prov:
            raise BuildError(f"{path}: missing required provenance key {key!r}")
    for blk in ("5ncr", "cds", "3ncr"):
        if blk not in prov["block_widths"] or blk not in prov["blocks_present"]:
            raise BuildError(f"{path}: missing block {blk!r} in block_widths/blocks_present")
    if "unsequenced_nt_dropped" not in prov["segmentation"]:
        raise BuildError(f"{path}: missing segmentation.unsequenced_nt_dropped")
    for side in ("5p", "3p"):
        cm = prov["covariance_models"].get(side, {})
        if "pop_min_nt" not in cm or "pop_max_nt" not in cm:
            raise BuildError(f"{path}: missing covariance_models.{side}.pop_min_nt/pop_max_nt")
    if stack == "unified":
        flung = prov.get("flung_clusters_gapped")
        if not isinstance(flung, dict) or "codons" not in flung:
            raise BuildError(f"{path}: unified provenance missing flung_clusters_gapped.codons")


def collect_data_context(
    repo_root: Path,
    sources_dir: Path,
) -> dict[str, Any]:
    """Verify snapshot.json and compute all dynamic tokens and table datasets offline."""
    snapshot = load_json(sources_dir / "snapshot.json")
    benchmarks = load_json(sources_dir / "external_benchmarks.json")["benchmarks"]
    cff = parse_citation_cff(repo_root / "CITATION.cff")
    query_date = parse_query_date(repo_root / "raw/genbank_query.md")
    manifest = load_json(repo_root / "final/audit/build_manifest.json")

    # Verify pinned snapshot inputs and version coherence
    if (
        cff["version"] != manifest["release_version"]
        or cff["version"] != snapshot["release_version"]
    ):
        raise BuildError(
            f"Release version mismatch: CITATION.cff={cff['version']}, "
            f"build_manifest={manifest['release_version']}, snapshot={snapshot['release_version']}"
        )
    if manifest["schema_version"] != snapshot["schema_version"]:
        raise BuildError(
            f"Schema version mismatch: build_manifest={manifest['schema_version']}, "
            f"snapshot={snapshot['schema_version']}"
        )
    if cff["commit"] != snapshot["dataset_commit"]:
        raise BuildError(
            f"Dataset commit mismatch: CITATION.cff={cff['commit']}, "
            f"snapshot={snapshot['dataset_commit']}"
        )
    if query_date != snapshot["query_date"]:
        raise BuildError(
            f"Query date mismatch: genbank_query.md={query_date}, snapshot={snapshot['query_date']}"
        )
    for rel, expected_sha in snapshot["input_sha256"].items():
        actual = sha256_file(repo_root / rel)
        if actual != expected_sha:
            raise BuildError(
                f"Pinned snapshot input hash mismatch for {rel}: {actual} != {expected_sha}"
            )

    # Load release_file_manifest.tsv for transitive verification of final/ files
    inv_rows = read_tsv(repo_root / "final/audit/release_file_manifest.tsv")
    inv_hashes = {r["path"]: r["sha256"] for r in inv_rows if r.get("hash_scope") == "file_bytes"}

    # Canonical metadata & EV-C exact ascertainment
    evc_ids: set[str] = set()
    for row in read_tsv(repo_root / "final/source/normalized_tsv/record_taxonomy.tsv.gz"):
        if row["taxon_name"] in {"Enterovirus C", "Enterovirus coxsackiepol"}:
            evc_ids.add(row["record_id"])
    for row in read_tsv(repo_root / "final/source/normalized_tsv/records.tsv.gz"):
        if row["organism_name"] in {"Enterovirus C", "Enterovirus coxsackiepol"}:
            evc_ids.add(row["record_id"])

    canonical = read_tsv(repo_root / "final/canonical/sequence_metadata.tsv.gz")
    canonical_dict = read_tsv(repo_root / "final/dictionaries/canonical_data_dictionary.tsv")
    rules = load_json(repo_root / "registry/rules.json")
    toolchain = load_json(repo_root / "registry/toolchain.json")
    decisions = read_tsv(repo_root / "registry/decisions.tsv")
    groups = read_tsv(repo_root / "registry/vdpv_lineage_groups.tsv")
    reconciliation = read_tsv(repo_root / "final/audit/vdpv_lineage_reconciliation.tsv.gz")
    review_outcomes = read_tsv(repo_root / "final/audit/review_outcomes.tsv.gz")
    membership_rescue = read_tsv(repo_root / "final/audit/membership_rescue.tsv")
    meta_by_ver = {r["version"]: r for r in canonical}

    # Audit provenance breakdowns (membership, classification, dates, VDPV source x status, NPEV)
    vg_polio_basis: Counter[str] = Counter()
    cls_basis_counts: Counter[tuple[str, str, str]] = Counter()
    date_basis_counts: Counter[tuple[str, str, str]] = Counter()
    vdpv_src_status: Counter[tuple[str, str]] = Counter()
    npev_manual_counts: Counter[str] = Counter()
    npev_manual_type_declined = 0
    with gzip.open(
        repo_root / "final/audit/projection_provenance.tsv.gz", "rt", encoding="utf-8"
    ) as fh:
        for prow in csv.DictReader(fh, delimiter="\t"):
            fld = prow["canonical_field"]
            ver = prow["version"]
            vg = meta_by_ver[ver]["virus_group"]
            if fld == "virus_group" and prow["final_value"] == "poliovirus":
                vg_polio_basis[prow["evidence_basis"]] += 1
            elif fld == "poliovirus_classification" and vg == "poliovirus":
                cls_basis_counts[
                    (prow["final_value"], prow["evidence_basis"], prow["manual_override"])
                ] += 1
            elif fld == "collection_date":
                prec = meta_by_ver[ver]["collection_date_precision"]
                date_basis_counts[(prec, prow["evidence_basis"], prow["manual_override"])] += 1
            elif fld == "vdpv_lineage_group":
                st = meta_by_ver[ver]["vdpv_lineage_group_status"]
                if st != "not_applicable":
                    vdpv_src_status[(prow["evidence_basis"], st)] += 1
            if vg == "non_polio_enterovirus" and prow["manual_override"] == "TRUE":
                npev_manual_counts[fld] += 1
                if fld == "virus_type" and not prow["final_value"]:
                    npev_manual_type_declined += 1

    # Multi-application canonical (accession, canonical_field) pairs
    app_cell_counts: Counter[tuple[str, str]] = Counter()
    for arow in read_tsv(repo_root / "final/audit/decision_applications.tsv.gz"):
        cfld = arow.get("canonical_field", "")
        acc = arow.get("accession", "")
        if acc and cfld:
            app_cell_counts[(acc, cfld)] += 1
    multi_app_cell_count = sum(1 for c in app_cell_counts.values() if c > 1)

    # Reconciliation tree coverage eligibility & singleton_vp1 x status
    rec_elig: Counter[tuple[bool, bool]] = Counter()
    sv1_status: Counter[str] = Counter()
    sing_action: Counter[str] = Counter()
    for rrow in reconciliation:
        vp1_ok = int(rrow["vp1_unambiguous_nt"] or 0) >= 250
        p1_ok = int(rrow["p1_unambiguous_nt"] or 0) >= 1500
        rec_elig[(vp1_ok, p1_ok)] += 1
        if rrow["reconciliation_action"] == "singleton_vp1":
            sv1_status[rrow["vdpv_lineage_group_status"]] += 1
        if rrow["vdpv_lineage_group_status"] == "singleton":
            sing_action[rrow["reconciliation_action"]] += 1

    rescue_basis = Counter(r["membership_basis"] for r in membership_rescue)
    engineered_polio = sum(
        1
        for r in canonical
        if r["virus_group"] == "poliovirus" and r["engineered_or_construct"] == "TRUE"
    )
    engineered_npev = sum(
        1
        for r in canonical
        if r["virus_group"] == "non_polio_enterovirus" and r["engineered_or_construct"] == "TRUE"
    )
    polio_typed = sum(1 for r in canonical if r["virus_group"] == "poliovirus" and r["virus_type"])
    direct_vdpv_accs = {
        d["accession"]
        for d in decisions
        if d["status"] == "active" and d["field_name"] == "vdpv_lineage_group"
    }
    sibling_recs = [
        r
        for r in reconciliation
        if r["vdpv_lineage_group"] and r["accession"] not in direct_vdpv_accs
    ]
    vdpv_sibling_zero_vp1 = sum(1 for r in sibling_recs if int(r["vp1_unambiguous_nt"] or 0) == 0)
    vdpv_sibling_with_vp1 = len(sibling_recs) - vdpv_sibling_zero_vp1
    vdpv_epi_over_vp1 = sum(
        1
        for r in reconciliation
        if r["reconciliation_action"] == "epidemiology_overrides_vp1_topology"
    )
    rep_by_prefix: dict[str, list[str]] = defaultdict(list)
    for r in reconciliation:
        g = r.get("specimen_replicate_group", "")
        if g:
            pref = g.split("-", 1)[0]
            rep_by_prefix[pref].append(g)
    group_event_counts = Counter(g["event_type"] for g in groups if g["status"] == "active")

    polio_evc = sum(
        1 for r in canonical if r["virus_group"] == "poliovirus" and r["version"] in evc_ids
    )
    polio_non_evc = sum(
        1 for r in canonical if r["virus_group"] == "poliovirus" and r["version"] not in evc_ids
    )
    npev_evc = sum(
        1
        for r in canonical
        if r["virus_group"] == "non_polio_enterovirus" and r["version"] in evc_ids
    )
    npev_non_evc = sum(
        1
        for r in canonical
        if r["virus_group"] == "non_polio_enterovirus" and r["version"] not in evc_ids
    )

    engineered_true = sum(1 for r in canonical if r["engineered_or_construct"] == "TRUE")
    polio_untyped = sum(
        1 for r in canonical if r["virus_group"] == "poliovirus" and not r["virus_type"]
    )
    npev_untyped = sum(
        1 for r in canonical if r["virus_group"] == "non_polio_enterovirus" and not r["virus_type"]
    )
    npev_origin_filled = sum(
        1 for r in canonical if r["virus_group"] == "non_polio_enterovirus" and r["sample_origin"]
    )
    npev_stream_filled = sum(
        1
        for r in canonical
        if r["virus_group"] == "non_polio_enterovirus" and r["surveillance_stream"]
    )
    npev_specimen_filled = sum(
        1 for r in canonical if r["virus_group"] == "non_polio_enterovirus" and r["specimen_type"]
    )
    date_prec_counts = Counter(r["collection_date_precision"] for r in canonical)
    polio_class_counts = Counter(
        r["poliovirus_classification"] for r in canonical if r["virus_group"] == "poliovirus"
    )

    dec_status_counts = Counter(d["status"] for d in decisions)
    active_dec_type_counts = Counter(
        d["decision_type"] for d in decisions if d["status"] == "active"
    )
    active_dec_field_counts = Counter(d["field_name"] for d in decisions if d["status"] == "active")
    vdpv_direct_rows = active_dec_field_counts["vdpv_lineage_group"]

    active_groups = [g for g in groups if g["status"] == "active"]
    rec_action_counts = Counter(r["reconciliation_action"] for r in reconciliation)
    rep_vals = [
        r["specimen_replicate_group"] for r in reconciliation if r.get("specimen_replicate_group")
    ]

    # Alignment provenance (6 artifacts)
    aln_names = (
        "PV1_unified",
        "PV2_unified",
        "PV3_unified",
        "POLIO_unified",
        "NPEV_unified",
        "EV_unified",
    )
    alignments: dict[str, dict[str, Any]] = {}
    for name in aln_names:
        p = repo_root / f"final/alignments/{name}.provenance.json"
        prov = load_json(p)
        validate_alignment_provenance(prov, p)
        alignments[name] = prov

    rc = manifest["row_counts"]
    col_cov = manifest["column_coverage"]
    vdpv_resolved = rc["vdpv_lineage_grouped"] + rc["vdpv_lineage_singleton"]
    vdpv_reconciled = rc["vdpv_lineage_reconciliation_rows"]
    vdpv_sibling_rows = vdpv_resolved - vdpv_direct_rows
    vdpv_resolved_pct = f"{(100.0 * vdpv_resolved / vdpv_reconciled):.2f}"

    # Tool versions from toolchain.json (linux-64 canonical platform)
    plat_tools = toolchain["platforms"][toolchain["canonical_platform"]]["align"]
    mafft_version = plat_tools["mafft"]["version"]
    infernal_version = plat_tools["infernal"]["version"]

    # Citations & bibliography lock
    dec_sup, grp_sup, active_by_acc, all_sup = collect_active_citations(repo_root, sources_dir)
    lock_path = sources_dir / "literature_metadata.json"
    if not lock_path.is_file():
        raise BuildError(f"Missing literature lockfile {lock_path}. Run --fetch-literature first.")
    lock = load_json(lock_path)
    works, alias_to_cid = validate_literature_lock(lock)

    missing_sup = sorted(
        i for i in all_sup if (i.lower() if i.startswith("doi:") else i) not in alias_to_cid
    )
    if missing_sup:
        raise BuildError(
            f"Supporting citations missing from literature_metadata.json: {missing_sup}"
        )

    def _resolve_cid(ident: str) -> str:
        norm = ident.lower() if ident.startswith("doi:") else ident
        return alias_to_cid[norm]

    # Count active decisions, lineage groups, and canonical accessions per work
    work_decisions: dict[str, set[str]] = defaultdict(set)
    work_groups: dict[str, set[str]] = defaultdict(set)
    work_accessions: dict[str, set[str]] = defaultdict(set)
    for did, idents in dec_sup.items():
        for ident in idents:
            work_decisions[_resolve_cid(ident)].add(did)
    for gid, idents in grp_sup.items():
        for ident in idents:
            work_groups[_resolve_cid(ident)].add(gid)

    for row in canonical:
        acc = row["accession"]
        for d in active_by_acc.get(acc, ()):
            for ident in dec_sup.get(d["decision_id"], ()):
                work_accessions[_resolve_cid(ident)].add(acc)
        lg = row["vdpv_lineage_group"]
        if lg:
            for ident in grp_sup.get(lg, ()):
                work_accessions[_resolve_cid(ident)].add(acc)

    active_works = [
        w
        for cid, w in works.items()
        if not w.get("merged_into") and (work_decisions[cid] or work_groups[cid])
    ]
    active_works.sort(key=lambda w: w["citekey"])

    bib_article_count = sum(1 for w in active_works if w["entry_type"] == "article")
    bib_dissertation_count = sum(1 for w in active_works if w["entry_type"] == "phdthesis")
    bib_report_count = sum(1 for w in active_works if w["entry_type"] in {"techreport", "misc"})

    cls_text_sabin_like = cls_basis_counts[
        ("Sabin-like", "text_classification_no_sequence_signal", "FALSE")
    ]
    cls_text_total = sum(
        v
        for (_, b, m), v in cls_basis_counts.items()
        if b == "text_classification_no_sequence_signal" and m == "FALSE"
    )
    cls_isolate_linked = sum(
        v
        for (_, b, m), v in cls_basis_counts.items()
        if b == "isolate_linked_inference" and m == "FALSE"
    )
    cls_text_refined = sum(
        v
        for (_, b, m), v in cls_basis_counts.items()
        if b == "vdpv_refinement_in_record_text" and m == "FALSE"
    )
    cls_attested_over_sabin = sum(
        v
        for (_, b, m), v in cls_basis_counts.items()
        if b == "transmission_or_host_attestation_over_sabin_like" and m == "FALSE"
    )

    tokens: dict[str, str] = {
        "release_version": snapshot["release_version"],
        "schema_version": snapshot["schema_version"],
        "release_date": snapshot["release_date"],
        "dataset_commit": snapshot["dataset_commit"],
        "dataset_commit_short": snapshot["dataset_commit"][:7],
        "tag_commit": snapshot["tag_commit"],
        "tag_name": snapshot["tag_name"],
        "inventory_sha256": snapshot["inventory_sha256"],
        "query_date": query_date,
        "code_sha256": manifest["code_sha256"],
        "schema_sha256": manifest["schema_sha256"],
        "source_records": f"{rc['source_records']:,}",
        "canonical_rows": f"{rc['canonical_rows']:,}",
        "vouched_records": f"{rc['vouched_records']:,}",
        "provisional_records": f"{rc['provisional_records']:,}",
        "excluded_non_ev": f"{rc['excluded_as_non_enterovirus']:,}",
        "excluded_ledger": f"{rc['excluded_by_ledger']:,}",
        "excluded_total": f"{rc['excluded_as_non_enterovirus'] + rc['excluded_by_ledger']:,}",
        "membership_rescue_rows": f"{rc['included_by_membership_rescue']:,}",
        "archive_evc_rows": f"{len(evc_ids):,}",
        "canonical_evc_rows": f"{polio_evc + npev_evc:,}",
        "polio_evc_rows": f"{polio_evc:,}",
        "polio_non_evc_rows": f"{polio_non_evc:,}",
        "npev_evc_rows": f"{npev_evc:,}",
        "npev_non_evc_rows": f"{npev_non_evc:,}",
        "retrospective_evc_benchmark": f"{benchmarks['retrospective_evc_benchmark']['value']:,}",
        "pv1_sabin_clipping_nt": f"{benchmarks['pv1_sabin_clipping_nt']['value']:,}",
        "pv1_sabin_clipping_rows": (
            f"{benchmarks['pv1_sabin_clipping_full_length_rows']['value']:,}"
        ),
        "pv1_sabin_placed_residues": f"{benchmarks['pv1_sabin_placed_residues']['value']:,}",
        "provenance_rows": f"{rc['provenance_rows']:,}",
        "rules_published": f"{rc['rules_published']:,}",
        "total_decisions": f"{len(decisions):,}",
        "active_decisions": f"{dec_status_counts['active']:,}",
        "retired_decisions": f"{dec_status_counts['retired']:,}",
        "superseded_decisions": f"{dec_status_counts['superseded']:,}",
        "decision_applications": f"{rc['decision_applications']:,}",
        "decision_source_links": f"{rc['decision_source_links']:,}",
        "decision_citation_pairs": f"{rc['decision_citation_pairs']:,}",
        "curation_queue_records": f"{rc['curation_queue_records']:,}",
        "curation_queue_groups": f"{rc['curation_queue_groups']:,}",
        "missing_collection_dates": f"{rc['missing_collection_dates']:,}",
        "dates_range": f"{date_prec_counts['range']:,}",
        "dates_day": f"{date_prec_counts['day']:,}",
        "dates_month": f"{date_prec_counts['month']:,}",
        "dates_year": f"{date_prec_counts['year']:,}",
        "engineered_true_rows": f"{engineered_true:,}",
        "polio_untyped_rows": f"{polio_untyped:,}",
        "npev_untyped_rows": f"{npev_untyped:,}",
        "npev_origin_filled": f"{npev_origin_filled:,}",
        "npev_stream_filled": f"{npev_stream_filled:,}",
        "npev_specimen_filled": f"{npev_specimen_filled:,}",
        "declined_classification": f"{col_cov['poliovirus_classification']['declined']:,}",
        "declined_virus_type": f"{col_cov['virus_type']['declined']:,}",
        "declined_origin": f"{col_cov['sample_origin']['declined']:,}",
        "declined_stream": f"{col_cov['surveillance_stream']['declined']:,}",
        "declined_specimen": f"{col_cov['specimen_type']['declined']:,}",
        "vdpv_groups": f"{len(active_groups):,}",
        "vdpv_reconciled_rows": f"{vdpv_reconciled:,}",
        "vdpv_resolved_rows": f"{vdpv_resolved:,}",
        "vdpv_resolved_pct": vdpv_resolved_pct,
        "vdpv_grouped_rows": f"{rc['vdpv_lineage_grouped']:,}",
        "vdpv_singleton_rows": f"{rc['vdpv_lineage_singleton']:,}",
        "vdpv_unresolved_rows": f"{rc['vdpv_lineage_unresolved']:,}",
        "vdpv_not_applicable_rows": f"{rc['vdpv_lineage_not_applicable']:,}",
        "vdpv_direct_rows": f"{vdpv_direct_rows:,}",
        "vdpv_sibling_rows": f"{vdpv_sibling_rows:,}",
        "replicate_rows": f"{len(rep_vals):,}",
        "replicate_groups": f"{len(set(rep_vals)):,}",
        "mafft_version": mafft_version,
        "infernal_version": infernal_version,
        "pv1_rows": f"{alignments['PV1_unified']['rows']:,}",
        "pv1_width": f"{alignments['PV1_unified']['width_nt']:,}",
        "pv2_rows": f"{alignments['PV2_unified']['rows']:,}",
        "pv2_width": f"{alignments['PV2_unified']['width_nt']:,}",
        "pv3_rows": f"{alignments['PV3_unified']['rows']:,}",
        "pv3_width": f"{alignments['PV3_unified']['width_nt']:,}",
        "polio_aln_rows": f"{alignments['POLIO_unified']['rows']:,}",
        "polio_aln_width": f"{alignments['POLIO_unified']['width_nt']:,}",
        "npev_aln_rows": f"{alignments['NPEV_unified']['rows']:,}",
        "npev_aln_width": f"{alignments['NPEV_unified']['width_nt']:,}",
        "ev_aln_rows": f"{alignments['EV_unified']['rows']:,}",
        "ev_aln_width": f"{alignments['EV_unified']['width_nt']:,}",
        "ev_unseq_nt": f"{alignments['EV_unified']['segmentation']['unsequenced_nt_dropped']:,}",
        "ev_flung_codons": f"{alignments['EV_unified']['flung_clusters_gapped']['codons']:,}",
        "bib_entry_count": f"{len(active_works):,}",
        "bib_article_count": f"{bib_article_count:,}",
        "bib_dissertation_count": f"{bib_dissertation_count:,}",
        "bib_report_count": f"{bib_report_count:,}",
        "active_decisions_with_supporting_bib_ref": f"{len(dec_sup):,}",
        "active_groups_with_supporting_bib_ref": f"{len(grp_sup):,}",
        "rescue_byte_identical": (
            f"{rescue_basis['byte_identical_to_a_carved_enterovirus_record']:,}"
        ),
        "rescue_distance": f"{rescue_basis['capsid_aa_distance_below_rescue_threshold']:,}",
        "excluded_membership": f"{active_dec_type_counts['membership_exclusion']:,}",
        "excluded_carve": f"{active_dec_type_counts['carve_exclusion']:,}",
        "engineered_polio_rows": f"{engineered_polio:,}",
        "engineered_npev_rows": f"{engineered_npev:,}",
        "polio_typed_rows": f"{polio_typed:,}",
        "cls_vdpv_unrefined": (
            f"{cls_basis_counts[('VDPV', 'vp1_divergence_in_vaccine_derived_band', 'FALSE')]:,}"
        ),
        "cls_wild_ref": (f"{cls_basis_counts[('wild', 'named_wild_reference_strain', 'FALSE')]:,}"),
        "cls_text_wild": (
            f"{cls_basis_counts[('wild', 'text_classification_no_sequence_signal', 'FALSE')]:,}"
        ),
        "cls_text_vdpv": (
            f"{cls_basis_counts[('VDPV', 'text_classification_no_sequence_signal', 'FALSE')]:,}"
        ),
        "cls_text_sabin_like": f"{cls_text_sabin_like:,}",
        "cls_text_total": f"{cls_text_total:,}",
        "cls_isolate_linked": f"{cls_isolate_linked:,}",
        "cls_text_refined": f"{cls_text_refined:,}",
        "cls_attested_over_sabin": f"{cls_attested_over_sabin:,}",
        "dates_year_deposited": f"{date_basis_counts[('year', 'deposited_year', 'FALSE')]:,}",
        "dates_year_identifier": (
            f"{date_basis_counts[('year', 'surveillance_identifier_year', 'FALSE')]:,}"
        ),
        "dates_year_curated": f"{date_basis_counts[('year', 'curated_year', 'TRUE')]:,}",
        "dates_day_curated": f"{date_basis_counts[('day', 'curated_date', 'TRUE')]:,}",
        "dates_month_curated": f"{date_basis_counts[('month', 'curated_date', 'TRUE')]:,}",
        "npev_manual_partition": f"{npev_manual_counts['virus_group']:,}",
        "npev_manual_type": f"{npev_manual_counts['virus_type']:,}",
        "npev_manual_type_declined": f"{npev_manual_type_declined:,}",
        "vdpv_sibling_zero_vp1": f"{vdpv_sibling_zero_vp1:,}",
        "vdpv_sibling_with_vp1": f"{vdpv_sibling_with_vp1:,}",
        "vdpv_epi_over_vp1": f"{vdpv_epi_over_vp1:,}",
        "rep_iso_rows": f"{len(rep_by_prefix['ISO']):,}",
        "rep_iso_groups": f"{len(set(rep_by_prefix['ISO'])):,}",
        "rep_tech_rep_rows": (f"{len(rep_by_prefix['TECH']) + len(rep_by_prefix['REP']):,}"),
        "rep_tech_rep_groups": (f"{len(set(rep_by_prefix['TECH']) | set(rep_by_prefix['REP'])):,}"),
        "rep_clone_rows": f"{len(rep_by_prefix['CLONE']):,}",
        "rep_clone_groups": f"{len(set(rep_by_prefix['CLONE'])):,}",
        "ev_addon_rows": f"{alignments['EV_unified']['tiers'].get('addon', 0):,}",
        "pv1_5ncr": f"{alignments['PV1_unified']['block_widths']['5ncr']:,}",
        "pv1_cds": f"{alignments['PV1_unified']['block_widths']['cds']:,}",
        "pv1_3ncr": f"{alignments['PV1_unified']['block_widths']['3ncr']:,}",
        "pv2_5ncr": f"{alignments['PV2_unified']['block_widths']['5ncr']:,}",
        "pv2_cds": f"{alignments['PV2_unified']['block_widths']['cds']:,}",
        "pv2_3ncr": f"{alignments['PV2_unified']['block_widths']['3ncr']:,}",
        "pv3_5ncr": f"{alignments['PV3_unified']['block_widths']['5ncr']:,}",
        "pv3_cds": f"{alignments['PV3_unified']['block_widths']['cds']:,}",
        "pv3_3ncr": f"{alignments['PV3_unified']['block_widths']['3ncr']:,}",
        "groups_unclassified": f"{group_event_counts['unclassified_vdpv_cluster']:,}",
        "groups_cvdpv": f"{group_event_counts['cVDPV_emergence']:,}",
        "groups_ivdpv": f"{group_event_counts['iVDPV_patient']:,}",
        "groups_cvdpv_n": f"{group_event_counts['cVDPV_n_emergence']:,}",
        "groups_mixed": f"{group_event_counts['mixed_iVDPV_cVDPV']:,}",
        "manifest_file_count": f"{len(inv_hashes):,}",
        "transported_columns_md": ", ".join(
            f"`{c}`" for c, v in col_cov.items() if v["source"] == "transported"
        ),
        "vg_polio_curated_partition": f"{vg_polio_basis['curated_partition']:,}",
        "vg_polio_entailed_cls": f"{vg_polio_basis['entailed_by_classification_decision']:,}",
        "vg_polio_organism": f"{vg_polio_basis['organism_name']:,}",
        "vg_polio_capsid_band": f"{vg_polio_basis['capsid_aa_membership_band']:,}",
        "dates_day_deposited": f"{date_basis_counts[('day', 'deposited_date', 'FALSE')]:,}",
        "dates_month_deposited": f"{date_basis_counts[('month', 'deposited_month', 'FALSE')]:,}",
        "cls_vdpv_total": f"{polio_class_counts['VDPV']:,}",
        "cls_vdpv_isolate_linked": (
            f"{cls_basis_counts[('VDPV', 'isolate_linked_inference', 'FALSE')]:,}"
        ),
        "cls_vdpv_curated": f"{cls_basis_counts[('VDPV', 'curated_classification', 'TRUE')]:,}",
        "rec_elig_both": f"{rec_elig[(True, True)]:,}",
        "rec_elig_vp1_only": f"{rec_elig[(True, False)]:,}",
        "rec_elig_p1_only": f"{rec_elig[(False, True)]:,}",
        "rec_elig_neither": f"{rec_elig[(False, False)]:,}",
        "sv1_singleton_rows": f"{sv1_status['singleton']:,}",
        "sv1_grouped_rows": f"{sv1_status['grouped']:,}",
        "sing_lit_only_rows": f"{sing_action['literature_only_non_vp1']:,}",
        "multi_app_cell_count": f"{multi_app_cell_count:,}",
        "vdpv_direct_grouped": f"{vdpv_src_status[('curated_vdpv_lineage', 'grouped')]:,}",
        "vdpv_direct_singleton": f"{vdpv_src_status[('curated_vdpv_lineage', 'singleton')]:,}",
        "vdpv_inferred_grouped": f"{vdpv_src_status[('isolate_linked_vdpv_lineage', 'grouped')]:,}",
        "vdpv_unassigned_unresolved": f"{vdpv_src_status[('unresolved', 'unresolved')]:,}",
    }

    return {
        "snapshot": snapshot,
        "manifest": manifest,
        "inv_hashes": inv_hashes,
        "tokens": tokens,
        "canonical_dict": canonical_dict,
        "rules": rules,
        "decisions": decisions,
        "dec_status_counts": dec_status_counts,
        "active_dec_type_counts": active_dec_type_counts,
        "active_dec_field_counts": active_dec_field_counts,
        "review_outcomes": review_outcomes,
        "polio_class_counts": polio_class_counts,
        "rec_action_counts": rec_action_counts,
        "alignments": alignments,
        "active_works": active_works,
        "works": works,
        "alias_to_cid": alias_to_cid,
        "work_decisions": work_decisions,
        "work_groups": work_groups,
        "work_accessions": work_accessions,
        "dec_sup": dec_sup,
        "grp_sup": grp_sup,
        "active_by_acc": active_by_acc,
        "canonical": canonical,
    }


def render_template(text: str, tokens: Mapping[str, str], label: str) -> str:
    def _sub(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in tokens:
            raise BuildError(f"Unknown template token {{{{{key}}}}} in {label}")
        return tokens[key]

    rendered = TOKEN_RE.sub(_sub, text)
    if "{{" in rendered or "}}" in rendered:
        raise BuildError(f"Unexpanded braces remaining in rendered {label}")
    return rendered


# --- Programmatic Tables S1-S4 -----------------------------------------------


def render_tables_by_id(ctx: Mapping[str, Any]) -> dict[str, str]:
    t = ctx["tokens"]
    m = ctx["manifest"]

    # Table S1
    s1_lines = [
        "### Table S1. Corpus Disposition, Enterovirus C Ascertainment, and "
        "Schema 4.0.0 Column Coverage",
        "",
        f"Snapshot: Release `{t['release_version']}` (Schema `{t['schema_version']}`, "
        f"commit `{t['dataset_commit_short']}`, NCBI GenBank query `{t['query_date']}`). "
        f"Archive records: `{t['source_records']}` (`{t['archive_evc_rows']}` explicitly "
        f"labeled EV-C vs. `{t['retrospective_evc_benchmark']}` in retrospective NCBI search; "
        "count comparison only, exact record-level overlap unverified). "
        f"Canonical records: `{t['canonical_rows']}` (`{t['vouched_records']}` `vouched` "
        f"poliovirus [`{t['polio_evc_rows']}` explicit EV-C, `{t['polio_non_evc_rows']}` "
        f"without]; `{t['provisional_records']}` `provisional` non-polio EV "
        f"[`{t['npev_evc_rows']}` explicit EV-C, `{t['npev_non_evc_rows']}` outside "
        f"EV-C/genus-only]; `{t['canonical_evc_rows']}` canonical EV-C). "
        f"Excluded: `{t['excluded_total']}` (`{t['excluded_non_ev']}` non-Enterovirus, "
        f"`{t['excluded_membership']}` `membership_exclusion`, `{t['excluded_carve']}` "
        f"`carve_exclusion`); rescued within retained set: `{t['membership_rescue_rows']}` "
        f"(`{t['rescue_byte_identical']}` byte-identical, `{t['rescue_distance']}` "
        "capsid-AA distance).",
        "",
        "| Column | Class | Filled | Blank | Declined | Measured Immediate `input_dependencies` |",
        "|---|---|---:|---:|---:|---|",
    ]
    deps_by_col = {r["column_name"]: r["input_dependencies"] for r in ctx["canonical_dict"]}
    for col, cov in m["column_coverage"].items():
        s1_lines.append(
            f"| `{col}` | `{cov['source']}` | {cov['filled']:,} | {cov['blank']:,} "
            f"| {cov['declined']:,} | `{deps_by_col[col]}` |"
        )

    # Table S2
    s2_lines = [
        "### Table S2. Active Rule Catalog, Decision Ledger, and Review Register Summary",
        "",
        f"Active deterministic rules: `{t['rules_published']}`. Decision ledger "
        f"(`registry/decisions.tsv`): `{t['total_decisions']}` rows "
        f"(`{t['active_decisions']}` active, `{t['retired_decisions']}` retired, "
        f"`{t['superseded_decisions']}` superseded; `{t['decision_applications']}` "
        f"decision applications; `{t['decision_source_links']}` source links; "
        f"`{t['decision_citation_pairs']}` citation pairs). The bibliography links "
        f"`{t['bib_entry_count']}` works to `{t['active_decisions_with_supporting_bib_ref']}` "
        f"of `{t['active_decisions']}` active decisions and "
        f"`{t['active_groups_with_supporting_bib_ref']}` of `{t['vdpv_groups']}` active "
        "lineage groups; 86 erroneous citation links were excluded from the export "
        "(GitHub #18), and a release-wide audit of the remaining links is pending. "
        f"Review register (`registry/review_register.tsv.gz`): `{t['vouched_records']}` "
        f"`vouched`, `{t['provisional_records']}` `provisional` (all `unchanged` against "
        f"the `{t['release_version']}` committed register).",
        "",
        "| Rule ID | Version | Target Field | Implementation |",
        "|---|---|---|---|",
    ]
    for rule in ctx["rules"]:
        s2_lines.append(
            f"| `{rule['rule_id']}` | `{rule['rule_version']}` "
            f"| `{rule['field_name']}` | `{rule['implementation']}` |"
        )
    s2_lines.extend(
        [
            "",
            "| Decision Application Outcome | Count |",
            "|---|---:|",
        ]
    )
    for k, v in sorted(m["decision_applications"].items()):
        s2_lines.append(f"| `{k}` | {v:,} |")

    # Table S3
    s3_lines = [
        "### Table S3. Poliovirus Classification, VDPV 12-Tree Reconciliation, and Replicate Flags",
        "",
        "Divergence thresholds vs. Sabin 1-3 (`AY184219.1`, `AY184220.1`, `AY184221.1`): "
        "Sabin-like `<1.0%` for PV1/PV3 and `<0.6%` for PV2; wild `>=15.0%`; unattested "
        f"intermediate divergence emits `VDPV` (`{t['cls_vdpv_unrefined']}` of "
        f"`{t['cls_vdpv_total']}` total `VDPV` rows). Across `{t['vdpv_reconciled_rows']}` "
        f"eligible VDPV records, `{t['vdpv_resolved_rows']}` (`{t['vdpv_resolved_pct']}%`) "
        f"resolve to `{t['vdpv_groups']}` active groups and `{t['vdpv_unresolved_rows']}` "
        "remain unresolved (tree settings and coverage eligibility in `T06`). Readers "
        "counting singletons should use `vdpv_lineage_group_status = singleton` "
        f"(`{t['vdpv_singleton_rows']}` rows: `{t['sv1_singleton_rows']}` `singleton_vp1` "
        f"+ `{t['sing_lit_only_rows']}` `literature_only_non_vp1`), whereas the "
        f"`{t['sv1_singleton_rows']}` + `{t['sv1_grouped_rows']}` = `274` `singleton_vp1` "
        "reconciliation actions also include grouped records.",
        "",
        "| Poliovirus Classification (`virus_group=poliovirus`) | Rows |",
        "|---|---:|",
    ]
    for cls, cnt in sorted(ctx["polio_class_counts"].items(), key=lambda kv: (-kv[1], kv[0])):
        label = f"`{cls}`" if cls else "`(blank / declined)`"
        s3_lines.append(f"| {label} | {cnt:,} |")
    s3_lines.extend(
        [
            "",
            "| Assignment source | Grouped | Singleton | Unresolved | Records |",
            "|---|---:|---:|---:|---:|",
            f"| Direct ledger decision | {t['vdpv_direct_grouped']} "
            f"| {t['vdpv_direct_singleton']} | 0 | {t['vdpv_direct_rows']} |",
            f"| Same-isolate inference | {t['vdpv_inferred_grouped']} "
            f"| 0 | 0 | {t['vdpv_sibling_rows']} |",
            f"| No assignment | 0 | 0 | {t['vdpv_unassigned_unresolved']} "
            f"| {t['vdpv_unresolved_rows']} |",
            f"| **Total** | **{t['vdpv_grouped_rows']}** | **{t['vdpv_singleton_rows']}** "
            f"| **{t['vdpv_unresolved_rows']}** | **{t['vdpv_reconciled_rows']}** |",
            "",
            "| VDPV Reconciliation Action | Rows |",
            "|---|---:|",
        ]
    )
    for act, cnt in sorted(ctx["rec_action_counts"].items(), key=lambda kv: (-kv[1], kv[0])):
        s3_lines.append(f"| `{act}` | {cnt:,} |")
    s3_lines.extend(
        [
            "",
            "| Replicate Flag Category (`vdpv_lineage_reconciliation.tsv.gz`) | Rows | Groups |",
            "|---|---:|---:|",
            f"| `ISO-*` (automatic same-isolate match) | {t['rep_iso_rows']} "
            f"| {t['rep_iso_groups']} |",
            f"| `TECH-*` / `REP-*` (technical replicate) | {t['rep_tech_rep_rows']} "
            f"| {t['rep_tech_rep_groups']} |",
            f"| `CLONE-*` (intrahost clone) | {t['rep_clone_rows']} | {t['rep_clone_groups']} |",
            f"| Total flagged | {t['replicate_rows']} | {t['replicate_groups']} |",
        ]
    )

    # Table S4
    s4_lines = [
        "### Table S4. Reference Multiple-Sequence Alignments, NCR Acceptance Windows, "
        "and Pinned Toolchain",
        "",
        f"Pinned native tools (`registry/toolchain.json`): `MAFFT {t['mafft_version']}` "
        f"and `Infernal {t['infernal_version']}` (`cmalign`, `--cpu` pinned to build "
        "worker count, `8` in carried provenance). Unified alignments preserve insertions "
        "in the coding block only; structural NCR `cmalign` retains model match columns "
        f"and drops inserts. Release `{t['release_version']}` carries forward the verified "
        f"`5.5.0` alignment bytes (24 files, retaining `{t['ev_addon_rows']}` historical "
        "`addon` rows in `EV_unified`); future from-scratch `evgc alignment-build` runs "
        "route all CDS rows through the unified `--add` pass.",
        "",
        "| Artifact | Stack | Rows | Width (nt) | Blocks (5'NCR / CDS / 3'NCR) "
        "| 5'NCR Window | 3'NCR Window | `unsequenced_nt` | `flung_codons` |",
        "|---|---|---:|---:|---|---|---|---:|---|",
    ]
    for name in (
        "PV1_unified",
        "PV2_unified",
        "PV3_unified",
        "POLIO_unified",
        "NPEV_unified",
        "EV_unified",
    ):
        p = ctx["alignments"][name]
        bw = p["block_widths"]
        cm5 = p["covariance_models"]["5p"]
        cm3 = p["covariance_models"]["3p"]
        w5 = (
            f"{cm5['pop_min_nt']}-{cm5['pop_max_nt']}"
            if cm5["pop_max_nt"] is not None
            else f">={cm5['pop_min_nt']} (no cap)"
        )
        w3 = (
            f"{cm3['pop_min_nt']}-{cm3['pop_max_nt']}"
            if cm3["pop_max_nt"] is not None
            else f">={cm3['pop_min_nt']} (no cap)"
        )
        unseq = f"{p['segmentation']['unsequenced_nt_dropped']:,}"
        flung = (
            f"{p['flung_clusters_gapped']['codons']:,}"
            if p["stack"] == "unified"
            else "not_applicable"
        )
        s4_lines.append(
            f"| `{name}` | `{p['stack']}` | {p['rows']:,} | {p['width_nt']:,} | "
            f"{bw['5ncr']:,} / {bw['cds']:,} / {bw['3ncr']:,} | {w5} | {w3} | {unseq} | {flung} |"
        )

    return {
        "S1": "\n".join(s1_lines) + "\n",
        "S2": "\n".join(s2_lines) + "\n",
        "S3": "\n".join(s3_lines) + "\n",
        "S4": "\n".join(s4_lines) + "\n",
    }


# --- Rendering & assembly ----------------------------------------------------


def _node_nav_header(
    graph: Mapping[str, Any],
    node_id: str,
    included_nodes: set[str] | None = None,
    link_prefix: str = "../",
) -> str:
    spec = graph["scale2_nodes"][node_id]
    supports = [
        bid for bid, bspec in graph["scale1_blocks"].items() if node_id in bspec["telescopes_to"]
    ]
    reqs = spec.get("requires", [])
    refs = spec.get("references", [])
    comp = spec.get("companion_curation")
    sup_str = ", ".join(f"`{s}`" for s in supports) if supports else "transitive prerequisite"
    parts = [
        f"**Node:** `{node_id}` (`{spec['kind']}`)",
        f"**Supports:** {sup_str}",
        f"**Requires:** {', '.join(f'`{r}`' for r in reqs) if reqs else 'none'}",
        f"**References:** {', '.join(f'`{r}`' for r in refs) if refs else 'none'}",
    ]
    if comp:
        parts.append(f"**Companion curation:** `{comp}`")
    lines = ["> " + " | ".join(parts)]
    if included_nodes is not None:
        omitted_refs = [r for r in refs if r not in included_nodes]
        if omitted_refs:
            links = ", ".join(
                f"[`{r}`]({link_prefix}{graph['scale2_nodes'][r]['output']})" for r in omitted_refs
            )
            lines.append(f"> *Omitted soft references (expand with `--closure full`):* {links}")
        if comp and comp not in included_nodes:
            lines.append(
                "> *Omitted companion curation protocol (include with `--with-curation`):* "
                f"[`{comp}`]({link_prefix}{graph['scale2_nodes'][comp]['output']})"
            )
    return "\n".join(lines)


def build_all(
    repo_root: Path = ROOT,
    output_dir: Path | None = None,
    *,
    sources_dir: Path | None = None,
) -> dict[str, bytes]:
    """Build all generated files under output_dir deterministically and return {relpath: bytes}."""
    sdir = sources_dir or (repo_root / "docs/methods/sources")
    tdir = sdir / "templates"
    graph = load_json(sdir / "graph.json")
    topo = validate_graph(graph, tdir)
    ctx = collect_data_context(repo_root, sdir)
    tokens = ctx["tokens"]
    tables = render_tables_by_id(ctx)

    generated: dict[str, bytes] = {}

    def _put(rel: str, content: str) -> None:
        if not content.endswith("\n"):
            content += "\n"
        generated[rel] = content.encode("utf-8")

    # 1. Scale 1 standalone abstracts (with 1-line snapshot pin + telescoping pointer)
    rendered_m_bodies: dict[str, str] = {}
    for bid, bspec in graph["scale1_blocks"].items():
        tmpl_path = tdir / bspec["template"]
        body = render_template(
            tmpl_path.read_text(encoding="utf-8"), tokens, bspec["template"]
        ).strip()
        rendered_m_bodies[bid] = body
        roots = ", ".join(
            f"[`{nid}`](../{graph['scale2_nodes'][nid]['output']})"
            for nid in bspec["telescopes_to"]
        )
        standalone_body = body
        if bspec.get("standalone_note"):
            standalone_body = f"{body} {bspec['standalone_note']}"
        standalone = (
            f"# {bid}. {bspec['title']}\n\n"
            f"> *Snapshot:* `enterovirus-genbank-curated` v{tokens['release_version']} "
            f"(Schema {tokens['schema_version']}, commit `{tokens['dataset_commit_short']}`, "
            f"GenBank query `{tokens['query_date']}`).\n\n"
            f"{standalone_body}\n\n"
            f"**Telescopes to (Scale 2 roots):** {roots}\n"
        )
        _put(bspec["output"], standalone)

    # 2. Auxiliary templates (README, handoff, disclosures)
    handoff_body = render_template(
        (tdir / graph["aux_templates"]["handoff"]["template"]).read_text(encoding="utf-8"),
        tokens,
        graph["aux_templates"]["handoff"]["template"],
    ).strip()
    handoff_standalone = (
        "# Study-Specific Handoff Template\n\n"
        "When assembling Scale 1 blocks manually, append this paragraph once after the "
        "selected methods block(s) and replace each bracketed placeholder "
        "(`--assemble --tier main` appends it automatically):\n\n"
        f"> {handoff_body}\n"
    )
    _put(graph["aux_templates"]["handoff"]["output"], handoff_standalone)

    for aux_key in ("readme", "disclosures"):
        spec = graph["aux_templates"][aux_key]
        rendered = render_template(
            (tdir / spec["template"]).read_text(encoding="utf-8"), tokens, spec["template"]
        )
        _put(spec["output"], rendered)

    # 3. Scale 2 standalone DAG nodes (with nav headers)
    rendered_s2_bodies: dict[str, str] = {}
    for nid in topo:
        nspec = graph["scale2_nodes"][nid]
        body = render_template(
            (tdir / nspec["template"]).read_text(encoding="utf-8"), tokens, nspec["template"]
        ).strip()
        rendered_s2_bodies[nid] = body
        nav = _node_nav_header(graph, nid, included_nodes=None)
        full_node = f"## {nid}. {nspec['title']}\n\n{nav}\n\n{body}\n"
        _put(nspec["output"], full_node)

    # 4. Programmatic Tables S1-S4
    all_tables_md = (
        "# Reference Audit Tables (`Tables S1-S4`)\n\n"
        "> Generated deterministically from `enterovirus-genbank-curated` "
        f"v{tokens['release_version']} (Schema {tokens['schema_version']}, "
        f"commit `{tokens['dataset_commit_short']}`).\n\n"
        + "\n---\n\n".join(tables[k] for k in ("S1", "S2", "S3", "S4"))
    )
    _put("supplement/tables.md", all_tables_md)

    # 5. Presets (Main presets + topologically assembled Supplemental packets)
    for _pname, pspec in graph["presets"].items():
        if pspec.get("main_template") and pspec.get("main_output"):
            m_text = render_template(
                (tdir / pspec["main_template"]).read_text(encoding="utf-8"),
                tokens,
                pspec["main_template"],
            )
            _put(pspec["main_output"], m_text)
        sup_text = assemble_supplement(
            graph=graph,
            items=pspec["blocks"],
            node_bodies=rendered_s2_bodies,
            tables=tables,
            tokens=tokens,
            closure=pspec["closure"],
            with_curation=pspec["with_curation"],
            with_tables=pspec["with_tables"],
        )
        _put(pspec["supplement_output"], sup_text)

    # 6. Formal BibTeX (references.bib) and reference_map.tsv
    bib_header = (
        "% Formal scholarly bibliography for enterovirus-genbank-curated "
        f"v{tokens['release_version']}\n"
        f"% Commit: {tokens['dataset_commit']} | Entries: {len(ctx['active_works'])}\n"
        "% Generated deterministically by scripts/build_methods_docs.py; do not edit by hand.\n\n"
    )
    bib_body = "\n\n".join(render_bibtex_entry(w) for w in ctx["active_works"])
    _put("references.bib", bib_header + bib_body + "\n")

    ref_map_lines = [
        "\t".join(
            [
                "citekey",
                "entry_type",
                "canonical_id",
                "pmid",
                "pmcid",
                "doi",
                "year",
                "first_author",
                "n_active_decisions",
                "n_lineage_groups",
                "n_canonical_accessions",
            ]
        )
    ]
    for w in ctx["active_works"]:
        cid = w["canonical_id"]
        first_au = w["authors"][0]["family"] if w.get("authors") else ""
        ref_map_lines.append(
            "\t".join(
                [
                    w["citekey"],
                    w["entry_type"],
                    cid,
                    w.get("pmid", ""),
                    w.get("pmcid", ""),
                    w.get("doi", ""),
                    str(w.get("year", "")),
                    first_au,
                    str(len(ctx["work_decisions"][cid])),
                    str(len(ctx["work_groups"][cid])),
                    str(len(ctx["work_accessions"][cid])),
                ]
            )
        )
    _put("reference_map.tsv", "\n".join(ref_map_lines) + "\n")

    # 7. Provenance stamp (methods_manifest.json)
    repo_direct_paths = [
        "CITATION.cff",
        "raw/genbank_query.md",
        "docs/history.md",
        "scripts/vdpv_study_partitions.json",
        "registry/decisions.tsv",
        "registry/rules.json",
        "registry/toolchain.json",
        "registry/review_register.tsv.gz",
        "registry/vdpv_lineage_groups.tsv",
        "registry/vdpv_lineage_reconciliation.tsv",
    ]
    source_direct_rels = [
        "snapshot.json",
        "graph.json",
        "origin.md",
        "external_benchmarks.json",
        "citation_aliases.tsv",
        "decision_citation_links.tsv",
        "literature_metadata.json",
        *(p.relative_to(sdir).as_posix() for p in sorted(tdir.rglob("*.tmpl")) if p.is_file()),
    ]
    direct_inputs_unsorted: dict[str, str] = {
        rel: sha256_file(repo_root / rel) for rel in repo_direct_paths
    }
    for srel in source_direct_rels:
        direct_inputs_unsorted[f"docs/methods/sources/{srel}"] = sha256_file(sdir / srel)
    direct_inputs = dict(sorted(direct_inputs_unsorted.items()))

    release_consulted = [
        "audit/build_manifest.json",
        "audit/decision_applications.tsv.gz",
        "audit/decision_sources.tsv.gz",
        "audit/membership_rescue.tsv",
        "audit/projection_provenance.tsv.gz",
        "audit/review_outcomes.tsv.gz",
        "audit/vdpv_lineage_reconciliation.tsv.gz",
        "canonical/sequence_metadata.tsv.gz",
        "dictionaries/canonical_data_dictionary.tsv",
        "source/normalized_tsv/records.tsv.gz",
        "source/normalized_tsv/record_taxonomy.tsv.gz",
        "alignments/PV1_unified.provenance.json",
        "alignments/PV2_unified.provenance.json",
        "alignments/PV3_unified.provenance.json",
        "alignments/POLIO_unified.provenance.json",
        "alignments/NPEV_unified.provenance.json",
        "alignments/EV_unified.provenance.json",
    ]
    release_inputs_via_inventory: dict[str, str] = {}
    for rel in release_consulted:
        actual = sha256_file(repo_root / "final" / rel)
        inv_expected = ctx["inv_hashes"].get(rel)
        if inv_expected != actual:
            raise BuildError(
                f"Release file final/{rel} hash {actual} disagrees with "
                f"release_file_manifest.tsv ({inv_expected})"
            )
        release_inputs_via_inventory[f"final/{rel}"] = actual

    manifest_obj = {
        "schema": 1,
        "release_version": tokens["release_version"],
        "release_date": tokens["release_date"],
        "schema_version": tokens["schema_version"],
        "dataset_commit": tokens["dataset_commit"],
        "inventory_sha256": tokens["inventory_sha256"],
        "query_date": tokens["query_date"],
        "builder_sha256": sha256_file(Path(__file__).resolve()),
        "graph_summary": {
            "scale1_blocks": list(graph["scale1_blocks"].keys()),
            "scale2_computational_nodes": [
                n for n in topo if graph["scale2_nodes"][n]["kind"] == "computational"
            ],
            "scale2_curation_nodes": [
                n for n in topo if graph["scale2_nodes"][n]["kind"] == "curation"
            ],
            "topological_order": topo,
        },
        "direct_inputs": direct_inputs,
        "release_inputs_via_inventory": release_inputs_via_inventory,
        "outputs": {k: sha256_bytes(v) for k, v in sorted(generated.items())},
    }
    _put("methods_manifest.json", json.dumps(manifest_obj, indent=2, sort_keys=True) + "\n")

    if output_dir is not None:
        for rel, data in sorted(generated.items()):
            dest = output_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)

    return generated


def assemble_main(
    graph: Mapping[str, Any],
    items: Sequence[str],
    m_bodies: Mapping[str, str],
    handoff_body: str,
    *,
    auto_anchor: bool = True,
) -> str:
    blocks = graph["scale1_blocks"]
    block_order = list(blocks.keys())
    selected: list[str] = []
    for item in items:
        if item not in blocks:
            raise BuildError(
                f"--assemble --tier main accepts only Scale 1 block IDs (M0-M7); got {item!r}"
            )
        if item not in selected:
            selected.append(item)
    if auto_anchor and "M0" not in selected:
        selected.insert(0, "M0")
    selected.sort(key=block_order.index)
    paragraphs: list[str] = []
    for b in selected:
        p = m_bodies[b]
        if "M0" not in selected and blocks[b].get("standalone_note"):
            p = f"{p} {blocks[b]['standalone_note']}"
        paragraphs.append(p)
    paragraphs.append(handoff_body)
    return "\n\n".join(paragraphs) + "\n"


def assemble_supplement(
    graph: Mapping[str, Any],
    items: Sequence[str],
    node_bodies: Mapping[str, str],
    tables: Mapping[str, str],
    tokens: Mapping[str, str],
    *,
    closure: str = "standard",
    with_curation: bool = False,
    with_tables: bool = False,
    link_prefix: str = "../",
) -> str:
    ordered_nodes = compute_closure(graph, items, closure=closure, with_curation=with_curation)
    included_set = set(ordered_nodes)
    header = (
        f"# Supplemental Methods (`enterovirus-genbank-curated` v{tokens['release_version']})\n\n"
        f"> Reproduced/adapted from the CC0-1.0 reference methods documentation of "
        f"`enterovirus-genbank-curated` v{tokens['release_version']} "
        f"(Schema {tokens['schema_version']}, commit `{tokens['dataset_commit']}`).\n"
        f"> *Requested:* {', '.join(f'`{i}`' for i in items)} | "
        f"*Closure:* `{closure}` | *Nodes ({len(ordered_nodes)}):* "
        + ", ".join(f"`{n}`" for n in ordered_nodes)
        + "\n"
    )
    sections = [header]
    for nid in ordered_nodes:
        nspec = graph["scale2_nodes"][nid]
        nav = _node_nav_header(graph, nid, included_nodes=included_set, link_prefix=link_prefix)
        sections.append(f"## {nid}. {nspec['title']}\n\n{nav}\n\n{node_bodies[nid]}\n")

    if with_tables:
        table_ids: list[str] = []
        for item in items:
            if item in graph["scale1_blocks"]:
                for tid in graph["scale1_blocks"][item].get("tables", []):
                    if tid not in table_ids:
                        table_ids.append(tid)
        for nid in ordered_nodes:
            for tid in graph["scale2_nodes"][nid].get("tables", []):
                if tid not in table_ids:
                    table_ids.append(tid)
        table_ids.sort()
        if table_ids:
            sections.append(
                "## Reference Tables\n\n" + "\n\n".join(tables[tid] for tid in table_ids)
            )

    return "\n".join(sections).rstrip() + "\n"


# --- Cohort-scoped --subset-bib ----------------------------------------------


def parse_accession_inputs(path: Path) -> list[tuple[int, str]]:
    """Parse newline-delimited accessions, TSV/CSV, or FASTA into [(line_no, raw_id)]."""
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines:
        return []
    first = lines[0].strip()
    if first.startswith(">"):
        out: list[tuple[int, str]] = []
        for idx, line in enumerate(lines, 1):
            if line.startswith(">"):
                tok = line[1:].strip().split()[0] if line[1:].strip() else ""
                if tok:
                    out.append((idx, tok))
        return out
    if "\t" in first or "," in first:
        delim = "\t" if "\t" in first else ","
        reader = csv.DictReader(lines, delimiter=delim)
        fields = [f.strip() for f in (reader.fieldnames or [])]
        has_acc = "accession" in fields
        has_ver = "version" in fields
        if has_acc or has_ver:
            out = []
            for idx, row in enumerate(reader, 2):
                acc = (row.get("accession") or "").strip() if has_acc else ""
                ver = (row.get("version") or "").strip() if has_ver else ""
                if acc and ver and ver.split(".", 1)[0] != acc:
                    raise BuildError(
                        f"{path}:{idx}: conflicting accession={acc!r} and version={ver!r}"
                    )
                val = ver or acc
                if val:
                    out.append((idx, val))
            return out
    return [
        (idx, ln.strip())
        for idx, ln in enumerate(lines, 1)
        if ln.strip() and not ln.strip().startswith("#")
    ]


def extract_subset_bib(
    input_path: Path,
    repo_root: Path = ROOT,
    sources_dir: Path | None = None,
) -> tuple[str, list[dict[str, str]]]:
    """Extract cohort-scoped BibTeX and summary rows for validated canonical accessions."""
    sdir = sources_dir or (repo_root / "docs/methods/sources")
    ctx = collect_data_context(repo_root, sdir)
    can_by_acc = {r["accession"]: r for r in ctx["canonical"]}
    can_by_ver = {r["version"]: r for r in ctx["canonical"]}
    active_groups = {
        g["lineage_group_id"]: g
        for g in read_tsv(repo_root / "registry/vdpv_lineage_groups.tsv")
        if g.get("status") == "active"
    }

    raw_items = parse_accession_inputs(input_path)
    resolved_accs: list[str] = []
    seen_accs: set[str] = set()
    for lineno, token in raw_items:
        if "." in token:
            if token not in can_by_ver:
                base = token.split(".", 1)[0]
                if base in can_by_acc:
                    raise BuildError(
                        f"{input_path}:{lineno}: stale/mismatched version {token!r} "
                        f"(canonical has {can_by_acc[base]['version']!r})"
                    )
                raise BuildError(f"{input_path}:{lineno}: unknown accession.version {token!r}")
            acc = can_by_ver[token]["accession"]
        else:
            if token not in can_by_acc:
                raise BuildError(f"{input_path}:{lineno}: unknown accession {token!r}")
            acc = token
        if acc not in seen_accs:
            seen_accs.add(acc)
            resolved_accs.append(acc)

    def _resolve_cid(ident: str) -> str:
        norm = ident.lower() if ident.startswith("doi:") else ident
        return ctx["alias_to_cid"][norm]

    direct_by_work: dict[str, set[str]] = defaultdict(set)
    inherited_by_work: dict[str, set[str]] = defaultdict(set)

    for acc in resolved_accs:
        row = can_by_acc[acc]
        for d in ctx["active_by_acc"].get(acc, ()):
            for ident in ctx["dec_sup"].get(d["decision_id"], ()):
                direct_by_work[_resolve_cid(ident)].add(acc)
        lg = row["vdpv_lineage_group"]
        if lg:
            if lg not in active_groups:
                raise BuildError(
                    f"Assigned vdpv_lineage_group {lg!r} for {acc} missing from active catalog"
                )
            for ident in ctx["grp_sup"].get(lg, ()):
                inherited_by_work[_resolve_cid(ident)].add(acc)

    touched_cids = set(direct_by_work) | set(inherited_by_work)
    touched_works = sorted(
        (ctx["works"][cid] for cid in touched_cids),
        key=lambda w: w["citekey"],
    )

    bib_text = "\n\n".join(render_bibtex_entry(w) for w in touched_works)
    if bib_text:
        bib_text += "\n"

    summary_rows: list[dict[str, str]] = []
    for w in touched_works:
        cid = w["canonical_id"]
        d_set = direct_by_work[cid]
        i_set = inherited_by_work[cid]
        both = d_set & i_set
        total = d_set | i_set
        summary_rows.append(
            {
                "citekey": w["citekey"],
                "entry_type": w["entry_type"],
                "canonical_id": cid,
                "pmid": w.get("pmid", ""),
                "doi": w.get("doi", ""),
                "n_accessions": str(len(total)),
                "n_direct_only": str(len(d_set - i_set)),
                "n_inherited_only": str(len(i_set - d_set)),
                "n_both": str(len(both)),
            }
        )
    return bib_text, summary_rows


# --- Check & CLI entrypoint --------------------------------------------------


def check_committed(repo_root: Path = ROOT, methods_dir: Path | None = None) -> list[str]:
    """Compare rebuilt files byte-for-byte against committed docs/methods/ (excluding sources/)."""
    mdir = methods_dir or (repo_root / "docs/methods")
    sdir = mdir / "sources"
    with tempfile.TemporaryDirectory() as tmp:
        rebuilt = build_all(repo_root, Path(tmp), sources_dir=sdir)

    committed: dict[str, bytes] = {}
    for p in sorted(mdir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(mdir).as_posix()
        if rel.startswith("sources/"):
            continue
        committed[rel] = p.read_bytes()

    diffs: list[str] = []
    for rel in sorted(set(rebuilt) - set(committed)):
        diffs.append(f"MISSING committed output: {rel}")
    for rel in sorted(set(committed) - set(rebuilt)):
        diffs.append(f"OBSOLETE extra file: {rel}")
    for rel in sorted(set(rebuilt) & set(committed)):
        if rebuilt[rel] != committed[rel]:
            diffs.append(f"MODIFIED byte mismatch: {rel}")
    return diffs


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--fetch-literature",
        action="store_true",
        help="Fetch and lock scholarly metadata (network)",
    )
    mode.add_argument(
        "--build", action="store_true", help="Build all files under docs/methods/ offline"
    )
    mode.add_argument(
        "--check", action="store_true", help="Verify committed docs/methods/ matches offline build"
    )
    mode.add_argument(
        "--assemble",
        action="store_true",
        help="Assemble custom M*/T*/C* slice (pass IDs as positional args)",
    )
    mode.add_argument(
        "--subset-bib", metavar="INPUT", help="Extract cohort-scoped BibTeX for accessions file"
    )

    parser.add_argument(
        "ids", nargs="*", metavar="ID", help="Scale 1 (M*) or Scale 2 (T*/C*) IDs for --assemble"
    )

    parser.add_argument("--email", default="", help="Optional contact email for NCBI E-utilities")
    parser.add_argument(
        "--output-dir", type=Path, default=METHODS_DIR, help="Output directory for --build"
    )
    parser.add_argument(
        "--tier", choices=("main", "supplement"), default="supplement", help="Tier for --assemble"
    )
    parser.add_argument(
        "--closure",
        choices=("standard", "full"),
        default="standard",
        help="Closure mode for --assemble",
    )
    parser.add_argument(
        "--no-auto-anchor",
        action="store_true",
        help="Do not auto-prepend M0 on --assemble --tier main",
    )
    parser.add_argument(
        "--with-curation",
        action="store_true",
        help="Pull companion_curation nodes on --assemble --tier supplement",
    )
    parser.add_argument(
        "--with-tables",
        action="store_true",
        help="Attach Tables S1-S4 on --assemble --tier supplement",
    )
    parser.add_argument(
        "-o", "--out", type=Path, help="Output file path for --assemble or --subset-bib"
    )
    parser.add_argument(
        "--summary-tsv", type=Path, help="Optional cohort summary TSV for --subset-bib"
    )

    args = parser.parse_args(argv)
    try:
        if args.fetch_literature:
            path = fetch_literature(ROOT, SOURCES_DIR, email=args.email)
            print(f"Wrote {path}")
            return 0
        if args.build:
            built = build_all(ROOT, args.output_dir)
            print(f"Built {len(built)} files into {args.output_dir}")
            return 0
        if args.check:
            diffs = check_committed(ROOT, args.output_dir)
            if diffs:
                for d in diffs:
                    print(d, file=sys.stderr)
                return 1
            print("OK: docs/methods/ matches offline deterministic build byte-for-byte.")
            return 0
        if args.assemble:
            if not args.ids:
                raise BuildError("--assemble requires one or more block/node IDs (e.g., M0 M1 M3)")
            graph = load_json(SOURCES_DIR / "graph.json")
            validate_graph(graph, TEMPLATES_DIR)
            ctx = collect_data_context(ROOT, SOURCES_DIR)
            tokens = ctx["tokens"]
            if args.tier == "main":
                m_bodies = {
                    bid: render_template(
                        (TEMPLATES_DIR / bspec["template"]).read_text(encoding="utf-8"),
                        tokens,
                        bspec["template"],
                    ).strip()
                    for bid, bspec in graph["scale1_blocks"].items()
                }
                handoff = render_template(
                    (TEMPLATES_DIR / graph["aux_templates"]["handoff"]["template"]).read_text(
                        encoding="utf-8"
                    ),
                    tokens,
                    graph["aux_templates"]["handoff"]["template"],
                ).strip()
                out_text = assemble_main(
                    graph, args.ids, m_bodies, handoff, auto_anchor=not args.no_auto_anchor
                )
            else:
                node_bodies = {
                    nid: render_template(
                        (TEMPLATES_DIR / nspec["template"]).read_text(encoding="utf-8"),
                        tokens,
                        nspec["template"],
                    ).strip()
                    for nid, nspec in graph["scale2_nodes"].items()
                }
                tables = render_tables_by_id(ctx)
                if args.out:
                    rel_prefix = os.path.relpath(
                        METHODS_DIR.resolve(), args.out.resolve().parent
                    ).replace("\\", "/")
                    link_prefix = rel_prefix if rel_prefix.endswith("/") else rel_prefix + "/"
                else:
                    link_prefix = "docs/methods/"
                out_text = assemble_supplement(
                    graph,
                    args.ids,
                    node_bodies,
                    tables,
                    tokens,
                    closure=args.closure,
                    with_curation=args.with_curation,
                    with_tables=args.with_tables,
                    link_prefix=link_prefix,
                )
            if args.out:
                args.out.parent.mkdir(parents=True, exist_ok=True)
                args.out.write_text(out_text, encoding="utf-8")
            else:
                sys.stdout.write(out_text)
            return 0
        if args.subset_bib:
            bib_text, summary_rows = extract_subset_bib(Path(args.subset_bib), ROOT, SOURCES_DIR)
            if args.out:
                args.out.parent.mkdir(parents=True, exist_ok=True)
                args.out.write_text(bib_text, encoding="utf-8")
            else:
                sys.stdout.write(bib_text)
            if args.summary_tsv:
                args.summary_tsv.parent.mkdir(parents=True, exist_ok=True)
                with args.summary_tsv.open("w", encoding="utf-8", newline="") as handle:
                    w = csv.DictWriter(
                        handle,
                        fieldnames=[
                            "citekey",
                            "entry_type",
                            "canonical_id",
                            "pmid",
                            "doi",
                            "n_accessions",
                            "n_direct_only",
                            "n_inherited_only",
                            "n_both",
                        ],
                        delimiter="\t",
                        lineterminator="\n",
                    )
                    w.writeheader()
                    w.writerows(summary_rows)
            return 0
    except BuildError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
