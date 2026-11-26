"""Backsolve the depicted ownership outcome and replay a conditional seller case."""

import argparse
import csv
from dataclasses import dataclass, field
import json
from math import ceil, isclose
from pathlib import Path

HERE = Path(__file__).resolve().parent


@dataclass
class InstalledCohorts:
    target: float
    retention: float
    new_per_year: float
    active_end: float = 0.0
    activations: list[float] = field(default_factory=list)

    def step(self, year, first_sales_year, target_year, eligible, config):
        if year < first_sales_year:
            self.activations.append(0)
            return 0, 0, 0
        retained = self.active_end * self.retention
        additional = self.new_per_year if year <= target_year else self.target - retained
        if additional > eligible + 1e-6:
            raise ValueError("Household eligibility or first-unit availability binds before the target.")
        life = config["reference_service_life_years"]
        renewal = 0.0
        if len(self.activations) >= life:
            living_cohort = self.activations[-life] * self.retention ** life
            renewal = living_cohort * config["paid_replacement_fraction"]
        prior_active = self.active_end
        self.active_end = retained + additional
        self.activations.append(additional)
        return additional, renewal, (prior_active + self.active_end) / 2


def moving_target(config, case):
    target_year = case["target_year"] - config["illustrative_launch_year"] + 1
    if not (1 <= target_year <= config["horizon_years"]):
        raise ValueError("The target year must be inside the ten operating years.")
    products = case["first"], case["second"]
    first_sales_year, second_sales_year = (product["first_sales_year"] for product in products)
    if not (1 <= first_sales_year < second_sales_year <= target_year):
        raise ValueError("The second system must enter after the first and by the target year.")
    households = config["us_households_2036"]
    first_target = households * case["active_first_household_fraction"]
    pair_target = first_target * case["active_second_fraction_of_first_households"]
    cohorts = []
    for product, target in zip(products, (first_target, pair_target)):
        count = target_year - product["first_sales_year"] + 1
        retained_cohorts = sum(product["retention"] ** age for age in range(count))
        cohorts.append(InstalledCohorts(target, product["retention"], target / retained_cohorts))
    first, paired = cohorts
    for year in range(1, config["horizon_years"] + 1):
        retained_first = first.active_end * first.retention
        pair_eligible = retained_first - paired.active_end * paired.retention
        first_flow = first.step(year, first_sales_year, target_year, households - retained_first, config)
        # A second unit enters an established household, after the first unit's first operating year.
        second_flow = paired.step(year, second_sales_year, target_year, pair_eligible, config)
        if year == target_year:
            assert isclose(first.active_end, first_target)
            assert isclose(paired.active_end, pair_target)
        yield year, first_flow, second_flow, first.active_end, paired.active_end


def financials(config, lower_prices):
    case = config["depicted_high_adoption"]
    products = case["first"], case["second"]
    allocation = case["us_share_of_global_shipments"]
    seller_share = case["seller_market_share"]
    block_units = case["capacity_block_annual_units"]
    installed_blocks = [0, 0]
    cumulative_cash = -sum(
        config["embodiments"][which]["year_zero_design_and_tooling"]
        for which in ("wheel_leg", "outdoor")
    )
    npv = cumulative_cash
    peak_deficit = -cumulative_cash
    working_capital = 0
    for year, first, second, first_active, paired_active in moving_target(config, case):
        global_shipments = []
        growth_capex = fixed_plant_cost = revenue = variable_cost = 0
        for i, (product, (activated, renewal, average_active)) in enumerate(zip(products, (first, second))):
            global_output = (activated / product["qualification"] + renewal) / allocation
            global_shipments.append(global_output)
            sold_units = global_output * seller_share
            required_blocks = ceil(sold_units / block_units)
            added_blocks = max(0, required_blocks - installed_blocks[i])
            installed_blocks[i] += added_blocks
            growth_capex += added_blocks * product["capital_per_capacity_block"]
            fixed_plant_cost += installed_blocks[i] * product["annual_fixed_cost_per_capacity_block"]

            us_price = product["lower_us_hardware_price" if lower_prices else "us_hardware_price"]
            hardware_revenue = sold_units * us_price * (
                allocation + (1 - allocation) * product["export_price_fraction"]
            )
            supported_owners = average_active * seller_share / allocation
            subscribers = supported_owners * product["annual_service_attach"]
            revenue += hardware_revenue + subscribers * product["annual_service_price"]
            variable_cost += (
                sold_units * product["factory_and_fulfillment_cost_per_unit"]
                + hardware_revenue * product["sales_channel_fraction"]
                + supported_owners * product["annual_connected_cost"]
                + subscribers * product["annual_service_cost"]
            )
        fixed_cash_opex = fixed_plant_cost + case["seller_annual_fixed_launch_opex"] * (
            1 + case["seller_annual_fixed_opex_growth"]
        ) ** (year - 1)
        year_start_cash = cumulative_cash - growth_capex
        peak_deficit = max(peak_deficit, -year_start_cash)
        next_working_capital = revenue * config["net_working_capital_fraction_of_revenue"]
        operations_cash = revenue - variable_cost - fixed_cash_opex - (next_working_capital - working_capital)
        cumulative_cash = year_start_cash + operations_cash
        peak_deficit = max(peak_deficit, -cumulative_cash)
        npv += operations_cash / (1 + config["discount_rate"]) ** year
        npv -= growth_capex / (1 + config["discount_rate"]) ** (year - 1)
        working_capital = next_working_capital
        yield {
            "prices": "affordability_stress" if lower_prices else "reference",
            "year_from_launch": year,
            "calendar_year": config["illustrative_launch_year"] + year - 1,
            "us_active_households": round(first_active),
            "us_households_with_two_active_units": round(paired_active),
            "global_first_system_shipments": round(global_shipments[0]),
            "global_second_system_shipments": round(global_shipments[1]),
            "seller_first_capacity_blocks": installed_blocks[0],
            "seller_second_capacity_blocks": installed_blocks[1],
            "seller_revenue": round(revenue),
            "seller_variable_cost": round(variable_cost),
            "seller_fixed_cash_opex": round(fixed_cash_opex),
            "seller_factory_cash_capex_at_open": round(growth_capex),
            "seller_working_capital_end": round(working_capital),
            "seller_cumulative_cash_before_tax_debt": round(cumulative_cash),
            "seller_peak_cash_deficit": round(peak_deficit),
            "seller_npv": round(npv),
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE/"projections"/"depicted-high.csv")
    args = parser.parse_args()
    config = json.loads((HERE/"assumptions.json").read_text())
    rows = [*financials(config, lower_prices=False), *financials(config, lower_prices=True)]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
