"""Replay Texas dry ingredient, measured outdoor survival and protected growing cash."""

from csv import DictReader
from itertools import product
from pathlib import Path
import sys

from acceptance import CROPS, YEARS, FieldCohort, Shipment, freeze_repeat, qualified_lots, repeat

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows

VOLUME_COLUMNS = {"coffee": "coffee_green_kg", "cacao": "cacao_dry_kg"}
SUPPLY = (0, 0, 0, .03, .10, .38, .7, None, 1, 1.12)


def read_csv(name):
    with (HERE / name).open(newline="") as stream:
        return [{k: v if k in {"case", "offer", "target_column"} else float(v) for k, v in row.items()}
                for row in DictReader(stream)]


def finance(cases):
    for case, crop, path in product(cases, CROPS, ("planned", "staffed", "downside")):
        annual_output = case[VOLUME_COLUMNS[crop]]
        realized_yield = case[f"{crop}_reference_yield_kg_ha"]
        area = max(.2, 1.10 * annual_output / realized_yield)
        capex = area * case["build_per_ha"] * (1.22 if path == "downside" else 1)
        cash = npv = -capex
        peak = -cash
        prior_stock = 0
        for year, factor in enumerate(SUPPLY, 2028):
            ramp = case["year35_local_ratio"] if factor is None else factor
            sold = annual_output * ramp * (.70 if path == "downside" else 1)
            price = case[f"{crop}_price"] * (.91 if path == "downside" else 1)
            revenue = sold * price
            robot_share = .17 if case["case"] == "high" and path == "planned" and year >= 2034 else 0
            cost = sold * case[f"{crop}_variable_cost"] * (1 - robot_share) + area * case["grower_fixed_per_ha"]
            stock = revenue * .18
            flow = revenue - cost - (stock - prior_stock) - .025 * capex
            full = revenue - cost - capex * .11746
            cash += flow
            npv += flow / 1.12 ** (year - 2027)
            peak = max(peak, -cash)
            prior_stock = stock
            yield dict(case=case["case"], crop=crop, path=path, year=year, planted_ha=round(area, 3),
                       delivered_kg=round(sold, 2), price_per_kg=round(price, 2), revenue=round(revenue),
                       crop_opex=round(cost), capex=round(capex), full_economic_contribution=round(full),
                       cash=round(flow), ten_year_to_date_npv=round(npv), peak_cash=round(peak))


def proof(cases, financial_rows):
    for c in cases:
        lots = []
        cohorts = []
        for crop in CROPS:
            field = f"{crop}-field"
            cohorts.append(FieldCohort(field, crop, 2031, 2033, (7, 8), 22, 100,
                                       int(c[f"freeze_{crop}_survival"] * 100), True))
            for year, buyer in product(YEARS, ("independent-a", "independent-b")):
                dry = c[VOLUME_COLUMNS[crop]] * (c["year35_local_ratio"] if year == 2035 else 1)
                field_dry = c[f"{crop}_field_kg"] * (c["year35_local_ratio"] if year == 2035 else 1)
                lots.append(Shipment(crop, year, "texas-site-a", "Texas", buyer, (dry - field_dry) / 2, True))
                lots.append(Shipment(crop, year, "texas-site-a", "Texas", buyer, field_dry / 2, True, field))
                lots.append(Shipment(crop, year, "texas-processor", "Documented external origin", buyer, 325, True))
        joint = all(repeat(lots, crop) for crop in CROPS)
        joint_mass = all(repeat(lots, crop, 5000) for crop in CROPS)
        results = [row for row in financial_rows if row["case"] == c["case"] and row["path"] == "planned"
                   and row["year"] in YEARS]
        viable = len(results) == 4 and all(row["full_economic_contribution"] > 0 for row in results)
        yield dict(case=c["case"], coffee_verified_food_grade=sum(r.accepted_paid_kg for r in qualified_lots(lots, "coffee", 2036)) >= 1,
                   cacao_verified_food_grade=sum(r.accepted_paid_kg for r in qualified_lots(lots, "cacao", 2036)) >= 1,
                   coffee_repeat=repeat(lots, "coffee"), cacao_repeat=repeat(lots, "cacao"), both_repeat=joint,
                   both_colocated=all(repeat(lots, crop, single_grower="texas-site-a") for crop in CROPS),
                   coffee_repeat_after_freeze=freeze_repeat(lots, "coffee", cohorts),
                   cacao_repeat_after_freeze=freeze_repeat(lots, "cacao", cohorts),
                   both_repeat_after_qualifying_freeze=all(freeze_repeat(lots, crop, cohorts) for crop in CROPS),
                   both_5000kg_each_year=joint_mass, both_full_cost_positive_at_scale=joint_mass and viable,
                   ordered_sourced_processing=not joint and all(repeat(lots, crop, texas=False) for crop in CROPS))


def thermal():
    for inside, outside, cop, tariffs in product((18, 20), (-6, -11), (1.8, 2.5), (.09, .15)):
        load = .003 * 750 * (inside - outside) * 1.3
        energy = 750 * .003 * 8000 * 1.3 / cop
        yield dict(inside_c=inside, outside_c=outside, cop=cop, usd_kwh=tariffs, peak_kw_th=round(load, 2),
                   forty_eight_hour_kwh_thermal=round(load * 48), annual_heating_kwh=round(energy),
                   annual_heating_dollars=round(energy * tariffs))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = read_csv("cases.csv")
    financial_rows = list(finance(cases))
    write_rows(out / "crop_cash.csv", financial_rows)
    write_rows(out / "qualification.csv", list(proof(cases, financial_rows)))
    write_rows(out / "thermal_sensitivity.csv", list(thermal()))
    replay_annual_service_offers(read_csv("offers.csv"), cases, out)
