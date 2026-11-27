"""Join the two child activity programs on their original scope and direct joint contacts."""

from itertools import product
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows
from pest_contract import ACTIVITY_YEARS, AbundanceYear, District, load, public_cash, same_area_years


def children():
    branches = {"mosquito": "E-264-regional-mosquito-suppression", "housefly": "E-265-regional-housefly-suppression"}
    return {taxon: {c["case"]: c for c in load(HERE.parent / name, "cases.csv")} for taxon, name in branches.items()}


def outcome(cases):
    sources = children()
    for case in cases:
        region = District("TX-candidate", 2830, int(case["regional_population"]), True)
        panels = {}
        for taxon, child in sources.items():
            c = child[case["case"]]
            same_region = c["regional_population"] == region.residents
            subgroup = (c["max_subgroup_ratio"], .87) if taxon == "mosquito" else ()
            panels[taxon] = tuple(AbundanceYear(year, taxon, region.key if same_region else "different-area",
                                      c["regional_upper"], c["area_coverage"], c["resident_coverage"], True, 41,
                                      subgroup, c["ordinary_zero_contact_lower"]) for year in ACTIVITY_YEARS)
        deep = {taxon: same_area_years(region, rows, ACTIVITY_YEARS, lambda row: row.activity(.05))
                for taxon, rows in panels.items()}
        broad = all(same_area_years(region, rows, ACTIVITY_YEARS, lambda row: row.activity(.10))
                    for rows in panels.values())
        rare = .90 < case["joint_ordinary_zero_lower"] <= 1
        full = all(deep.values()) and rare
        protected = (not full and .90 < case["joint_protected_zero_lower"] <= 1
                     and case["protected_access_share"] >= .80)
        yield dict(case=case["case"], approved_funded_region=region.qualifies(), both_90_same_region=broad,
                   mosquito_95=deep["mosquito"], housefly_95=deep["housefly"], both_95_same_region=all(deep.values()),
                   joint_verified_zero_encounters=rare, full_region=full, ordered_joint_protected_venue=protected,
                   independently_attributed_inherited_mechanism=False, second_region_full=False)


def shared_work():
    for budget_a, budget_b, already_joint, outreach in product((12, 24, 40), (10, 20, 32), (.10, .25, .40), (.8, .92)):
        merged = budget_a + budget_b - min(budget_a, budget_b) * already_joint
        yield dict(activity_mosquito_cost_per_person=budget_a, activity_housefly_cost_per_person=budget_b,
                   shared_fraction_of_smaller_service_cost=already_joint, sustained_partner_reach=outreach,
                   combined_cost_per_person=round(merged, 2), funded_cost_at_100k=round(100000 * merged),
                   fees_per_actively_served_resident=round(merged / outreach, 2))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load(HERE, "cases.csv")
    write_rows(out / "qualification.csv", list(outcome(cases)))
    write_rows(out / "combined_cost_sensitivity.csv", list(shared_work()))
    write_rows(out / "district_funding.csv", list(public_cash(cases)))
    replay_annual_service_offers(load(HERE, "offers.csv"), cases, out)
