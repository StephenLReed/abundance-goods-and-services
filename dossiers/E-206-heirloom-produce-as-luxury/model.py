"""Replay matching acceptance, grower surpluses and the supplier's cash."""

from csv import DictReader
from itertools import product
from pathlib import Path
import sys

from acceptance import CROPS, YEARS, CropPanel, MarketYear

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows

GROWTH = (.025, .055, .115, .19, .315, .45, .63, .82, 1, 1.17)


def load(name):
    with (HERE / name).open(newline="") as stream:
        return [{key: value if key in {"case", "crop", "offer", "target_column"} else float(value)
                 for key, value in row.items()} for row in DictReader(stream)]


def panel(case, *, modern=False):
    count = 16 if modern else int(case["qualifying_same_metros"])
    premiums = 13 if modern else int(case["matched_same_premium_metros"])
    median = 1.37 if modern else case["clustered_lower_ratio"]
    data = tuple(MarketYear(year, f"metro-{i}", str(i % 3), {"seller-a": 7, "seller-b": 6},
                           48, 251, 17, max(1.29, median) if i < premiums else 1.13, True)
                 for year, i in product(YEARS, range(count)))
    share = case["national_sold_lb"] / case["assumed_class_paid_lb"]
    return CropPanel(case["crop"], True, 2002 if modern else 1982, data,
                     {2035: median, 2036: median + .01},
                     {2035: share * .72, 2036: share * .81})


def qualification(cases):
    for label in ("base", "central", "high"):
        group = [case for case in cases if case["case"] == label]
        decisions = {case["crop"]: panel(case) for case in group}
        complete = all(decisions[crop].qualifies() for crop in CROPS)
        modern = all(panel(case, modern=True).qualifies(heirloom=False) for case in group)
        for case in group:
            docket = decisions[case["crop"]]
            yield dict(case=label, crop=case["crop"], recurring_heritage_premium=docket.qualifies(),
                       lower_national_share_2035=round(docket.national_share_lower_bound[2035], 5),
                       lower_national_share_2036=round(docket.national_share_lower_bound[2036], 5),
                       heritage_one_percent=docket.qualifies_at_scale(), all_crops_premium=complete,
                       all_crops_one_percent=all(p.qualifies_at_scale() for p in decisions.values()),
                       ordered_modern_replacement=not complete and modern)


def portfolio_cash(cases):
    for label, timing in product(("base", "central", "high"), ("planned", "staffed", "downside")):
        group = [case for case in cases if case["case"] == label]
        initial = 2_850_000 * (1.22 if timing == "downside" else 1)
        cash = npv = -initial
        peak = -cash
        stock = 0
        for year, fraction in enumerate(GROWTH, 2028):
            revenue = direct = sold = ordered_at_grower = 0
            robotics = label == "high" and timing == "planned" and year >= 2034
            for case in group:
                demand = fraction * case["portfolio_sold_lb"] * (.69 if timing == "downside" else 1)
                saleability = 1 - case["pre_yield_loss"] - (.07 if timing == "downside" else 0)
                intake = demand / saleability
                price = case["price_per_lb"] * (.90 if timing == "downside" else 1)
                direct += intake * case["direct_cost_per_lb"] * (.91 if robotics else 1)
                revenue += demand * price
                sold += demand
                ordered_at_grower += intake
            fixed = 730_000 * 1.02 ** (year - 2028)
            final_stock = .13 * revenue
            flow = revenue - direct - fixed - (final_stock - stock) - .04 * revenue
            npv += flow / 1.12 ** (year - 2027)
            cash += flow
            peak = max(peak, -cash)
            stock = final_stock
            yield dict(case=label, timing=timing, year=year, intake_lb=round(ordered_at_grower), sold_lb=round(sold),
                       receipt=round(revenue), direct_cost=round(direct), fixed=round(fixed),
                       flow=round(flow), cumulative_npv=round(npv), peak_cash=round(peak))


def grower_sensitivity():
    for yield_lb, accepted, costs in product((12000, 16000, 20000), (.72, .8, .91), (24000, 27000, 30000)):
        breakeven = costs / (yield_lb * accepted)
        yield dict(harvest_lb=yield_lb, accepted_share=accepted, total_cost=costs,
                   breakeven_usable_lb=round(breakeven, 2), uplift_vs_baseline=round(breakeven / (24000 / 18000) - 1, 3))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load("cases.csv")
    write_rows(out / "qualification.csv", list(qualification(cases)))
    write_rows(out / "produce_cash.csv", list(portfolio_cash(cases)))
    write_rows(out / "grower_sensitivity.csv", list(grower_sensitivity()))
    replay_annual_service_offers(load("offers.csv"), [case for case in cases if case["crop"] == "rice"], out)
