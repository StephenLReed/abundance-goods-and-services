"""Model occupied building limits, material risk and outdoor independent trends."""

from itertools import product
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows
from pest_contract import ACTIVITY_YEARS, PROPERTY_YEARS, District, RarityYear, load, public_cash, same_area_years


def panel(c, region, kind, years):
    upper = c["pooled_upper"] if kind == "pooled" else c["max_risk_upper"]
    reduction = c["pooled_reduction_lower"] if kind == "pooled" else c["min_risk_reduction_lower"]
    return tuple(RarityYear(y, kind, region.key, upper * (1.11 if y == 2034 else 1), reduction, True)
                 for y in years)


def score(cases):
    for c in cases:
        area = District("TX-candidate", 2830, int(c["regional_population"]), True)
        eligible = lambda row: row.qualifies(.01)
        main = same_area_years(area, panel(c, area, "pooled", PROPERTY_YEARS), PROPERTY_YEARS, eligible)
        risk = same_area_years(area, panel(c, area, "older-moisture-high-risk", PROPERTY_YEARS), PROPERTY_YEARS, eligible)
        long = same_area_years(area, panel(c, area, "pooled", ACTIVITY_YEARS), ACTIVITY_YEARS, eligible)
        yield dict(case=c["case"], whole_structure_active_rarity=main, all_material_risk_strata=main and risk,
                   three_year_regional_rarity=long, biological_wild_extent=main and c["measured_wild_reduction_lower"] >= .90,
                   ordered_protected_building_service=not main and c["protected_access_share"] >= .8
                   and c["protected_upper"] <= .01 and c["protected_reduction_lower"] >= .5,
                   observed_whole_building_frame=int(c["building_count_2036"]))


def aging_stock():
    for baseline, protection, effect, nonreport in product((.015, .025, .03), (.75, .83, .90, .97), (.70, .80, .93), (.002, .006)):
        prevalence = baseline * (1 - protection * effect)
        adverse_gap = prevalence * (1 - nonreport) + nonreport
        yield dict(baseline_active_prevalence=baseline, protected_stock_share=protection, protection_effect=effect,
                   original_building_unresolved_fraction=nonreport, estimated_endline=round(prevalence, 5),
                   adverse_frame_estimate=round(adverse_gap, 5),
                   naive_frame_at_or_below_one_percent=prevalence <= .01,
                   adverse_at_or_below_one_percent=adverse_gap <= .01)


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load(HERE, "cases.csv")
    write_rows(out / "qualification.csv", list(score(cases)))
    write_rows(out / "risk_and_missing_structures.csv", list(aging_stock()))
    write_rows(out / "district_funding.csv", list(public_cash(cases)))
    replay_annual_service_offers(load(HERE, "offers.csv"), cases, out)
