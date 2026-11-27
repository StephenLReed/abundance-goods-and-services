"""Audit deep region-wide mosquito activity separately from supervised alternatives."""

from itertools import product
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows
from pest_contract import ACTIVITY_YEARS, AbundanceYear, District, load, public_cash, same_area_years


def qualification(cases):
    for c in cases:
        district = District("TX-candidate", 2830, int(c["regional_population"]), True)
        counts = tuple(AbundanceYear(y, "mosquito", district.key, c["regional_upper"], c["area_coverage"],
                                     c["resident_coverage"], True, 41, (c["max_subgroup_ratio"], .87),
                                     c["ordinary_zero_contact_lower"]) for y in ACTIVITY_YEARS)
        broad = same_area_years(district, counts, ACTIVITY_YEARS, lambda row: row.activity(.10))
        strict = same_area_years(district, counts, ACTIVITY_YEARS, lambda row: row.activity(.05))
        good_encounters = all(row.exposure() for row in counts)
        yield dict(case=c["case"], female_90_reduction=broad, female_95_reduction=strict,
                   female_90_and_ordinary_contact=broad and good_encounters,
                   female_95_and_ordinary_contact=strict and good_encounters,
                   three_named_groups=broad and c["subgroups_individually_suppressed"] >= 3,
                   another_independent_district=strict and c["second_region_upper"] <= .05,
                   season_2037_after_lapse=strict and c["lapse_2037_ratio"] <= .05,
                   paid_named_vector_5_km2_two_years=c["focused_ratio"] <= .10,
                   ordered_protected_space=not (broad and good_encounters) and c["protected_zero_lower"] > .90
                   and c["protected_access_share"] >= .80)


def spatial_sensitivity():
    for enrolled, trait, effect, reentry in product((.8, .9, .96, .99), (.70, .9, .98), (.88, .96, .995), (.01, .04, .10)):
        retained_activity = 1 - enrolled * trait * effect + reentry
        yield dict(funded_site_enrollment=enrolled, effective_target_source_share=trait,
                   intervention_conditional_relative_reduction=effect, rebound_added_ratio=reentry,
                   simplified_residual_ratio=round(retained_activity, 5), qualifies_ratio_90=retained_activity <= .10,
                   qualifies_ratio_95=retained_activity <= .05)


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load(HERE, "cases.csv")
    write_rows(out / "qualification.csv", list(qualification(cases)))
    write_rows(out / "coverage_and_rebound.csv", list(spatial_sensitivity()))
    write_rows(out / "district_funding.csv", list(public_cash(cases)))
    replay_annual_service_offers(load(HERE, "offers.csv"), cases, out)
