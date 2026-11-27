"""Replay consumer gates, national capacity constraints and producer cash."""

from csv import DictReader
from itertools import product
from math import ceil
from pathlib import Path
import sys

from acceptance import (YEARS, CultivatedYear, Market, PastureMarket, lower_proportion, pasture,
                        qualifying_pasture, same_scored_category)

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows

CHICKEN_KG = 16_331_400_000
RAMP = (.016, .044, .084, .164, .28, .45, .64, .89, 1, 1.16)


def load(name):
    with (HERE / name).open(newline="") as stream:
        return [{key: value if key in {"case", "offer", "target_column"} else float(value)
                 for key, value in row.items()} for row in DictReader(stream)]


def panel(c, year, *, hybrid=False):
    count = int(c["market_count"])
    if hybrid:
        count = max(6, count)
    markets = tuple(Market(f"metro-{i}", ("independent-a", "independent-b"), (11, 10, 11, 10),
                           c["price_ratio"] if i < count - 4 else c["price_ratio"] + .18)
                    for i in range(count))
    sold = c["hybrid_kg" if hybrid else "category_sold_kg_2036"] * (.89 if year == 2035 else 1)
    return CultivatedYear(year, "chicken", "retail", .09 if hybrid else c["cell_dry_share"],
                         .02 if hybrid else c["cell_protein_share"], sold, frozenset(m.metro for m in markets),
                         markets, ("producer-a", "producer-b"), .88 * sold / CHICKEN_KG, c["price_ratio"],
                         int(c["repeat_n"]), int(c["repeat_x"]), True)


def pasture_panel(c):
    return tuple(PastureMarket(f"metro-{i}", str(i % 4), (f"seller-{i}a", f"seller-{i}b"), 1250,
                               1.41 if i < c["pasture_at_premium"] else 1.08, True)
                 for i in range(int(c["pasture_markets"])))


def qualify(cases):
    for c in cases:
        series = tuple(panel(c, year) for year in YEARS)
        ordinary = same_scored_category(series, CultivatedYear.ordinary)
        hybrid = not ordinary and same_scored_category(tuple(panel(c, y, hybrid=True) for y in YEARS),
                                                      CultivatedYear.hybrid)
        niche = not (ordinary or hybrid) and same_scored_category(series, CultivatedYear.specialty)
        pasture_by_year = {year: pasture_panel(c) for year in YEARS}
        ongoing_pasture = all(pasture(markets) for markets in pasture_by_year.values())
        overlap = [len(set(o.covered()) & {m.metro for m in qualifying_pasture(pasture_by_year[o.year]).values()
                                          if m.matched_ratio >= 1.25}
                       & {m.metro for m in o.covered().values() if 0 < m.paid_matched_ratio <= 1.25}) for o in series]
        yield dict(case=c["case"], same_species_legal_specialty=same_scored_category(series, CultivatedYear.legal_sales),
                   lower_share_2035=round(series[0].national_share_lower_bound, 6),
                   lower_share_2036=round(series[1].national_share_lower_bound, 6),
                   repeat_lower_bound=round(lower_proportion(int(c["repeat_x"]), int(c["repeat_n"])), 5),
                   ordinary=ordinary, ordinary_parity=same_scored_category(series, lambda o: o.ordinary(ratio=1)),
                   ordinary_at_ten_percent=same_scored_category(series, lambda o: o.ordinary(share=.10)),
                   premium_pasture=ongoing_pasture, joint=ordinary and ongoing_pasture,
                   joint_local_overlap=ordinary and ongoing_pasture and min(overlap) >= 20,
                   ordered_hybrid=hybrid, ordered_genuine_niche=niche)


def costs(cases):
    for case, timing in product(cases, ("planned", "staffed", "downside")):
        base_capex = case["venture_investment"]
        applied_capex = base_capex * (1.20 if timing == "downside" else 1)
        deployed = 0
        cash = npv = peak = stock = 0
        for year, factor in enumerate(RAMP, 2028):
            sold = case["venture_sold_kg"] * factor * (.63 if timing == "downside" else 1)
            price = case["venture_price_kg"] * (.92 if timing == "downside" else 1)
            cost_factor = .92 if case["case"] == "high" and timing == "planned" and year >= 2034 else 1
            direct = sold * case["venture_cost_kg"] * cost_factor * (1.22 if timing == "downside" else 1)
            revenue = price * sold
            capex_to_date = applied_capex * min(1, .08 + factor)
            incremental_build = capex_to_date - deployed
            fixed = 310_000 + capex_to_date * .025
            final_stock = .14 * revenue
            flow = revenue - direct - fixed - (final_stock - stock) - incremental_build
            cash += flow
            npv += flow / 1.12 ** (year - 2027)
            peak = max(peak, -cash)
            stock = final_stock
            deployed = capex_to_date
            yield dict(case=case["case"], timing=timing, year=year, paid_kg=round(sold), sale=round(revenue),
                       direct=round(direct), fixed=round(fixed), incremental_capex=round(incremental_build),
                       operating_cash_before_build=round(flow + incremental_build),
                       cash=round(flow), npv=round(npv), peak_cash=round(peak))


def retail_capacity():
    for annual_paid, allowance, net_factory in product((250000, 6000000, 10000000), (1, 1.25), (.72, .89)):
        threshold = .01 * CHICKEN_KG
        benchmark_lb = 4.10
        maximum_plant_price = (benchmark_lb * allowance * .70 - .70) / .45359237
        yield dict(annual_nameplate_kg=annual_paid, paid_net_share=net_factory,
                   q25_price_multiplier=allowance, max_plant_dollars_per_kg=round(maximum_plant_price, 2),
                   network_sites_for_one_percent=ceil(threshold / (annual_paid * net_factory)))


def pasture_costs():
    for conventional, premium, accepted in product((15, 20), (1.10, 1.25, 1.46), (.74, .84, .92)):
        original_usable_cut_lb = 480
        retail = conventional * premium
        recognized = original_usable_cut_lb * accepted
        realization = .75 * retail
        operating_cost = 3550 + 2.10 * recognized
        yield dict(matched_price_per_lb=conventional, realized_premium_ratio=premium,
                   food_grade_accepted_share=accepted, yielded_paid_lb=round(recognized, 2),
                   producer_receipt=round(realization * recognized), producer_cost=round(operating_cost),
                   producer_contribution=round(realization * recognized - operating_cost))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load("cases.csv")
    write_rows(out / "qualification.csv", list(qualify(cases)))
    write_rows(out / "cultivated_cash.csv", list(costs(cases)))
    write_rows(out / "capacity_and_retail_price.csv", list(retail_capacity()))
    write_rows(out / "pasture_unit_economics.csv", list(pasture_costs()))
    replay_annual_service_offers(load("offers.csv"), cases, out)
