"""Screen the approved FAA airport snapshot without publishing facility identities."""

from collections import Counter
from csv import DictReader
from io import TextIOWrapper
from pathlib import Path
from zipfile import ZipFile

DEFAULT_ARCHIVE = Path(
    "/home/reed/docs/designs/technical-reports/empire-of-abundance/"
    "sources/rooftop-air-taxi-access/RP01-NASR-2026-10-29-APT.zip"
)
STATES = frozenset(
    "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT "
    "NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
)


def airport_rows(archive, table):
    with TextIOWrapper(archive.open(table), encoding="utf-8-sig") as stream:
        yield from DictReader(stream)


def inventory(path=DEFAULT_ARCHIVE):
    with ZipFile(path) as data:
        base = {
            r["SITE_NO"]: r for r in airport_rows(data, "APT_BASE.csv")
            if r["STATE_CODE"] in STATES and r["SITE_TYPE_CODE"] == "A" and r["ARPT_STATUS"] == "O"
        }
        runways = [
            (r["SITE_NO"], int(r["RWY_LEN"])) for r in airport_rows(data, "APT_RWY.csv")
            if r["SITE_NO"] in base and r["RWY_LEN"].isdigit()
            and r["SURFACE_TYPE_CODE"].startswith(("ASPH", "CONC"))
        ]
    for feet in (0, 3500, 4000, 4500, 5000, 6000):
        ids = {i for i, length in runways if length >= feet} if feet else base.keys()
        owners = Counter((base[i]["OWNERSHIP_TYPE_CODE"], base[i]["FACILITY_USE_CODE"]) for i in ids)
        private_tower = sum(base[i]["OWNERSHIP_TYPE_CODE"] == "PR" and base[i]["TWR_TYPE_CODE"].startswith("ATCT")
                            for i in ids)
        yield {
            "cycle": "2026-10-29", "min_asphalt_or_concrete_family_runway_ft_zero_is_unfiltered": feet,
            "active_fixed_wing_airport_sites": len(ids),
            "privately_owned_private_use": owners["PR", "PR"], "privately_owned_public_use": owners["PR", "PU"],
            "privately_owned_any_use": owners["PR", "PR"] + owners["PR", "PU"],
            "privately_owned_with_atct_type_and_this_runway_screen": private_tower,
            "public_ownership_and_public_use": owners["PU", "PU"],
            "public_ownership_and_private_use": owners["PU", "PR"],
            "other_ownership_codes": sum(n for (owner, _), n in owners.items() if owner not in ("PR", "PU")),
        }
