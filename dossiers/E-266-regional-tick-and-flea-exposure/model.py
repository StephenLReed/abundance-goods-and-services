"""Audit distinct person-days, companion-days and active pet-household incidence."""

from itertools import product
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows
from pest_contract import ACTIVITY_YEARS, PROPERTY_YEARS, District, RarityYear, load, public_cash, same_area_years


def panels(c, district, label, years):
    controls = {
        "human_tick": (c["human_tick_upper"], c["tick_reduction_lower"]),
        "pet_tick": (c["pet_tick_upper"], c["tick_reduction_lower"]),
        "flea_home_peak": (c["flea_home_upper"], c["flea_reduction_lower"]),
        "flea_home_shoulder": (c["flea_home_upper"] * .98, c["flea_reduction_lower"]),
        "human_flea": (c["human_flea_upper"], c["human_flea_reduction_lower"]),
    }
    upper, reduction = controls[label]
    return tuple(RarityYear(y, label, district.key, upper * (1.02 if y == 2034 else 1), reduction, True)
                 for y in years)


def qualify(district, c, label, years=PROPERTY_YEARS):
    ceiling = .01 if label.startswith("flea_home") else .005
    return same_area_years(district, panels(c, district, label, years), years, lambda row: row.qualifies(ceiling))


def proof(cases):
    for c in cases:
        district = District("TX-candidate", 2830, int(c["regional_population"]), True)
        tick_labels = ("human_tick", "pet_tick")
        flea_labels = ("flea_home_peak", "flea_home_shoulder")
        tick = all(qualify(district, c, label) for label in tick_labels)
        fleas = all(qualify(district, c, label) for label in flea_labels)
        both = tick and fleas
        yield dict(case=c["case"], human_tick=qualify(district, c, "human_tick"),
                   outdoor_companion_tick=qualify(district, c, "pet_tick"), joint_tick=tick,
                   household_fleas_both_windows=fleas, simultaneous_regional_tick_and_flea=both,
                   also_rare_human_flea=both and qualify(district, c, "human_flea"),
                   three_year_extension=all(qualify(district, c, label, ACTIVITY_YEARS)
                                            for label in (*tick_labels, *flea_labels)),
                   ordered_protected_sites_and_homes=not both and c["protected_service_access"] >= .80
                   and bool(c["protected_confirmed"]))


def coverage():
    for baseline, in_program_effect, access, renewal in product((.013, .022, .035), (.67, .85, .96), (.75, .9, .98), (.7, .88, .98)):
        remaining = baseline * (1 - in_program_effect * access * renewal)
        yield dict(baseline_household_prevalence=baseline, scope_matched_household_effect=in_program_effect,
                   program_access_share=access, effective_renewal_share=renewal,
                   remaining_household_prevalence=round(remaining, 5))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load(HERE, "cases.csv")
    write_rows(out / "qualification.csv", list(proof(cases)))
    write_rows(out / "coverage_and_renewal.csv", list(coverage()))
    write_rows(out / "district_funding.csv", list(public_cash(cases)))
    replay_annual_service_offers(load(HERE, "offers.csv"), cases, out)
