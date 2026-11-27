"""Evaluate repeated comparable lawns and household conversion sensitivities."""

from csv import DictReader
from itertools import product
from pathlib import Path
import sys

from acceptance import SCORED_YEARS, LawnYear, Region, two_regions

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows

ELIGIBLE_LAWNS = {"cool": 1_650_000, "warm": 2_400_000}


def load(name):
    with (HERE / name).open(newline="") as stream:
        return [{k: v if k in {"case", "offer", "target_column"} else float(v) for k, v in row.items()}
                for row in DictReader(stream)]


def landscape(case, climate, *, alternative=False):
    annual_cuts = 5 if alternative else case[f"{climate}_cuts"]
    lawns = tuple(LawnYear(f"{climate}-{i}", year, True, annual_cuts, 24, .924, 8, 13, .026)
                  for i, year in product(range(38), (2034, *SCORED_YEARS)))
    alternative_reach = .062 if case["case"] in {"central", "high"} else .015
    reduced = .63 if alternative else case[f"{climate}_reduction_lower"]
    adoption = alternative_reach if alternative else case[f"{climate}_reach_lower"]
    return Region(climate, climate, lawns, {year: reduced for year in SCORED_YEARS},
                  {year: adoption for year in SCORED_YEARS},
                  {year: case[f"{climate}_labor_lower"] for year in SCORED_YEARS}, True)


def qualification(cases):
    for c in cases:
        regions = tuple(landscape(c, climate) for climate in ELIGIBLE_LAWNS)
        adjacent = tuple(landscape(c, climate, alternative=True) for climate in ELIGIBLE_LAWNS)
        broad = two_regions(regions, Region.reach)
        yield dict(case=c["case"], one_region=any(r.half_fewer() for r in regions),
                   half_mowing_both=two_regions(regions, Region.half_fewer),
                   at_most_two=any(r.at_most(2, SCORED_YEARS) for r in regions),
                   strict_no_cuts=any(r.at_most(0, (2034, *SCORED_YEARS)) for r in regions),
                   two_regions_five_percent=broad, two_regions_half_labor=two_regions(regions, Region.half_labor),
                   ordered_redesign=not broad and two_regions(adjacent, Region.reach),
                   conventional_turf_robot_half_labor=all(.5 <= c[f"robot_{zone}_human_hours_lower"] <= 1
                                                         for zone in ELIGIBLE_LAWNS),
                   modeled_eligible_cool_properties=round(ELIGIBLE_LAWNS["cool"] * c["qualified_cool_share"]),
                   modeled_eligible_warm_properties=round(ELIGIBLE_LAWNS["warm"] * c["qualified_warm_share"]))


def yard_cash():
    for cuts, extra_labor, added_cash, price in product((0, 2, 10, 14, 24), (3, 6, 9), (90, 180), (28, 35, 49)):
        opening_labor = 24 * .65 + 4
        ongoing_labor = cuts * .65 + 4 + extra_labor
        annual_cash_savings = (24 - cuts) * price - added_cash
        yield dict(full_area_cuts=cuts, other_labor_hours=extra_labor + 4, annual_total_labor=round(ongoing_labor, 2),
                   fewer_labor_share=round(1 - ongoing_labor / opening_labor, 4), cut_contract_price=price,
                   conversion_1200_cash_saving=annual_cash_savings,
                   simple_payback=round(1200 / annual_cash_savings, 3) if annual_cash_savings > 0 else "",
                   diy_time_value_30_hour=round((opening_labor - ongoing_labor) * 30 - added_cash))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    methods = load("cases.csv")
    write_rows(out / "qualification.csv", list(qualification(methods)))
    write_rows(out / "household_cash.csv", list(yard_cash()))
    replay_annual_service_offers(load("offers.csv"), methods, out)
