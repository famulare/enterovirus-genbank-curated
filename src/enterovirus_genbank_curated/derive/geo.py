"""Geography derived from one GenBank `/geo_loc_name` string.

`country` and `admin1` are transported directly from `/geo_loc_name`. `locality` is projected
under `R-GEO-LOCALITY-2`, distinguishing parsed sub-admin1 detail from three distinct blank bases:

* `duplicate_of_admin1_suppressed`: non-blank `admin1` with no finer locality detail;
* `no_admin1_deposited`: non-blank `country` and blank `admin1`;
* `no_geography_deposited`: both `country` and `admin1` blank.

`validation/invariants.py` enforces these invariants against every build's output.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from enterovirus_genbank_curated.derive.outcome import (
    PREFIX_QUALIFIER,
    RecordView,
    RuleOutcome,
)
from enterovirus_genbank_curated.registry.rules import rule_implementation

GEO_QUALIFIER = "geo_loc_name"
LOCALITY_SOURCE_FIELD = f"{PREFIX_QUALIFIER}{GEO_QUALIFIER}"
BASIS_PARSED = "geo_parse"
BASIS_SUPPRESSED = "duplicate_of_admin1_suppressed"
# The rewrite's own two bases, for the blanks that are not suppressions.
BASIS_NO_ADMIN1 = "no_admin1_deposited"
BASIS_NO_GEOGRAPHY = "no_geography_deposited"


@dataclass(frozen=True)
class GeoParse:
    country: str
    admin1: str
    locality: str


def parse_geo_loc_name(value: str) -> GeoParse:
    """Split one GenBank `/geo_loc_name` into country, admin1 and sub-admin1 locality.

    The qualifier's grammar is `country[: region[, finer detail]]`:

    * `locality` holds the *whole* remainder after the colon, not just the part past the comma, so
      it always starts with `admin1`;
    * a remainder with no comma carries no sub-admin1 information, so `R-GEO-LOCALITY-2` blanks
      `locality` whenever it would merely repeat `admin1`. A non-blank `locality` therefore means
      genuine sub-admin1 detail rather than a duplicated region name.
    """
    if not value:
        return GeoParse("", "", "")
    country, separator, remainder = value.partition(":")
    country = country.strip()
    remainder = remainder.strip()
    if not separator or not remainder:
        return GeoParse(country, "", "")
    admin1 = remainder.partition(",")[0].strip()
    locality = "" if remainder == admin1 else remainder
    return GeoParse(country, admin1, locality)


def unsuppressed_locality(value: str) -> str:
    """The locality before R-GEO-LOCALITY-2 blanks it: the whole remainder after the first colon.

    This is what the release records as `source_value`, not the raw qualifier — verified against all
    24,301 shipped provenance rows. Recording the raw string would lose the distinction between "no
    geography was deposited" and "geography was deposited with no sub-admin1 detail".
    """
    if not value:
        return ""
    _, separator, remainder = value.partition(":")
    return remainder.strip() if separator else ""


@rule_implementation(
    "derive.geo.locality",
    parameters=("no_admin1_basis", "no_geography_basis"),
    evidence_bases=(BASIS_PARSED, BASIS_SUPPRESSED, BASIS_NO_ADMIN1, BASIS_NO_GEOGRAPHY),
)
def locality(parameters: Mapping[str, Any], view: RecordView) -> RuleOutcome:
    raw = view.qualifier(GEO_QUALIFIER)
    parsed = parse_geo_loc_name(raw)
    if parsed.locality:
        basis = BASIS_PARSED
    elif parsed.admin1:
        basis = BASIS_SUPPRESSED
    elif parsed.country:
        # A country with no region: nothing a locality could have duplicated, but geography was
        # deposited, so this is not "no geography" either.
        basis = parameters["no_admin1_basis"]
    else:
        basis = parameters["no_geography_basis"]
    return RuleOutcome(
        value=parsed.locality,
        evidence_basis=basis,
        source_field=LOCALITY_SOURCE_FIELD if raw else "",
        source_value=unsuppressed_locality(raw),
    )
