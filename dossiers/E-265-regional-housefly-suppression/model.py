"""Regional and bounded commercial facility outcomes for Musca domestica."""

from itertools import product
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows
from pest_contract import ACTIVITY_YEARS, AbundanceYear, District, load, public_cash, same_area_years


def facility_network(records):
    proven = {site for site, passing in records.items() if passing[0] <= .1 and passing[1] <= .1}
    return len(records) == 20 and len(proven) >= 18 and all(
        sum(site.startswith(operator) for site in proven) >= 5 for operator in ("a", "b")
    )


def qualification(cases):
    for c in cases:
        district = District("TX-candidate", 2830, int(c["regional_population"]), True)
        counts = tuple(AbundanceYear(y, "housefly", district.key, c["regional_upper"], c["area_coverage"],
                                     c["resident_coverage"], True, 43, (),
                                     c["ordinary_zero_contact_lower"]) for y in ACTIVITY_YEARS)
        broad = same_area_years(district, counts, ACTIVITY_YEARS, lambda row: row.activity(.10))
        strict = same_area_years(district, counts, ACTIVITY_YEARS, lambda row: row.activity(.05))
        ordinary = all(row.exposure() for row in counts)
        protected = not (broad and ordinary) and c["protected_zero_lower"] > .90 and c["protected_access_share"] >= .80
        original_sites = {("a" if i % 2 else "b") + str(i): (.065, .07) if i < c["min_same_original_facility_count"]
                          else (.16, .15) for i in range(20)}
        sites = facility_network(original_sites)
        yield dict(case=c["case"], housefly_90_reduction=broad, housefly_95_reduction=strict,
                   housefly_90_and_ordinary_contact=broad and ordinary,
                   housefly_95_and_ordinary_contact=strict and ordinary,
                   low_contacts_and_no_substitution=broad and ordinary and c["nuisance_upper"] < 1.10
                   and c["all_nuisance_zero_lower"] > .90,
                   another_independent_district=strict and c["second_region_upper"] <= .05,
                   season_2037_after_lapse=strict and c["lapse_2037_ratio"] <= .05,
                   facility_network=sites, ordered_protected_space=protected,
                   ordered_facility_only=not (broad and ordinary) and not protected and sites)


def source_sensitivity():
    for known_source, enrolled, conditional, replacement in product((.64, .75, .94), (.80, .92, .99), (.82, .93, .995), (0, .02, .05)):
        ratio = 1 - known_source * enrolled * conditional + replacement
        yield dict(share_generated_in_addressed_habitats=known_source, adoption=enrolled,
                   conditional_site_reduction=conditional, recolonization_added_activity=replacement,
                   modeled_remaining_activity=round(ratio, 5), qualifies_ratio_90=ratio <= .10,
                   qualifies_ratio_95=ratio <= .05)


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load(HERE, "cases.csv")
    write_rows(out / "qualification.csv", list(qualification(cases)))
    write_rows(out / "facility_to_region.csv", list(source_sensitivity()))
    write_rows(out / "district_funding.csv", list(public_cash(cases)))
    replay_annual_service_offers(load(HERE, "offers.csv"), cases, out)
