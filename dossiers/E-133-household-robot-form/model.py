"""Model ten operating years for four alternative domestic robot businesses."""

import argparse
import csv
from dataclasses import dataclass, field
import json
from math import ceil, log2
from pathlib import Path


HERE = Path(__file__).resolve().parent


@dataclass
class Region:
    sam: int
    first_buyers: int = 0
    active: float = 0.0
    sales_history: list[int] = field(default_factory=list)

    def demand(self, first_buyers, service_life, replacement_fraction):
        new = min(round(first_buyers), self.sam - self.first_buyers)
        replacing = 0
        if len(self.sales_history) >= service_life:
            replacing = round(self.sales_history[-service_life] * replacement_fraction)
        return new, replacing

    def place(self, first, replacements, qualification, retention):
        prior_active = self.active
        self.active = prior_active * retention + first * qualification
        self.first_buyers += first
        self.sales_history.append(first + replacements)
        return (prior_active + self.active) / 2


def market_size(config, product):
    tam = round(config["us_households_2036"] * product["us_tam_fraction"])
    compatible = round(tam * product["us_compatible_fraction"])
    sam = round(compatible * product["us_willing_and_reachable_fraction_of_compatible"])
    export_sam = product["non_us_sam_homes_hypothesis"]
    price = product["price_floor"]
    export_price = price * product["export_price_fraction_of_us"]
    return {
        "us_tam_homes": tam,
        "us_compatible_homes": compatible,
        "us_sam_homes": sam,
        "non_us_sam_homes": export_sam,
        "us_tam_mature_hardware_stock_value": tam * price,
        "us_tam_annualized_hardware": tam * price / config["reference_service_life_years"],
        "us_sam_mature_hardware_stock_value": sam * price,
        "non_us_sam_mature_hardware_stock_value": export_sam * export_price,
    }


def sales_plan(config, product, scenario):
    us = [
        round(count * product["demand_relative_to_exact_hand"] * scenario["demand_multiplier"])
        for count in config["annual_us_first_buyers_exact_hand"]
    ]
    abroad = [
        round(count * product["export_first_buyers_ratio_to_us"])
        if year >= product["export_open_year"] else 0
        for year, count in enumerate(us, 1)
    ]
    return us, abroad


def cost_of_components(config, product, scenario, prior_shipments):
    effective_units = max(config["minimum_effective_learning_units"], prior_shipments)
    doublings = log2(effective_units / product["factory_component_anchor_units"])
    rate = product["learning_rate_per_doubling"] * scenario["learning_rate_multiplier"]
    floor = product["factory_component_floor_cost"]
    learnable = product["factory_component_anchor_cost"] - floor
    return floor + learnable * (1 - rate) ** doublings


def contract_capacity(product, year):
    return min(
        product["full_rate_contract_capacity"],
        product["initial_contract_capacity"]
        * product["annual_contract_capacity_multiple"] ** (year - 1),
    )


def gate_has_passed(year, gate):
    return gate is not None and year >= gate


def year_end_orders(product, year, owners, next_demand, factory_qualified):
    if not factory_qualified or next_demand is None:
        return 0
    plant_capacity = owners * product["owned_block_good_units_per_year"]
    gap = next_demand - plant_capacity - contract_capacity(product, year + 1)
    return max(0, ceil(gap / product["owned_block_good_units_per_year"]))


def allocate_orders(capacity, demand):
    # Protect replacements first, then fill new cohorts proportionally across markets.
    by_region = [[0, 0] for orders in demand]
    for col in (1, 0):
        total = sum(orders[col] for orders in demand)
        fill = min(1, capacity / total) if total else 0
        for i, orders in enumerate(demand):
            by_region[i][col] = int(orders[col] * fill)
        used = sum(orders[col] for orders in by_region)
        remainder = min(capacity, total) - used
        for i, orders in enumerate(demand):
            available = orders[col] - by_region[i][col]
            add = min(remainder, available)
            by_region[i][col] += add
            remainder -= add
        capacity -= sum(orders[col] for orders in by_region)
    return by_region


def run(config, embodiment, case):
    product = config["embodiments"][embodiment]
    scenario = config["scenarios"][case]
    profile = config["market_profiles"][product["profile"]]
    markets = market_size(config, product)
    regions = Region(markets["us_sam_homes"]), Region(markets["non_us_sam_homes"])
    planned = sales_plan(config, product, scenario)
    life = config["reference_service_life_years"]
    replacement = config["paid_replacement_fraction"]
    qualification = profile["qualification"] * scenario["qualification_multiplier"]
    retention = profile["retention"] * scenario["retention_multiplier"]
    cumulative_units = 0
    cumulative_cash = -product["year_zero_design_and_tooling"]
    npv = cumulative_cash
    prior_working_capital = 0
    blocks = 0
    for year in range(1, config["horizon_years"] + 1):
        factory_ready = gate_has_passed(year, scenario["factory_gate_year"])
        field_ready = gate_has_passed(year, scenario["field_gate_year"])
        cm_capacity = contract_capacity(product, year)
        plant_capacity = blocks * product["owned_block_good_units_per_year"]
        demand = [
            region.demand(plan[year - 1], life, replacement)
            for region, plan in zip(regions, planned)
        ]
        placements = allocate_orders(cm_capacity + plant_capacity, demand)
        us_units, export_units = (sum(p) for p in placements)
        units = us_units + export_units
        average_active = sum(
            region.place(*placement, qualification, retention)
            for region, placement in zip(regions, placements)
        )

        price = max(
            product["price_floor"],
            product["price_at_launch"] * (1 - product["annual_real_price_reduction"]) ** (year - 1),
        ) * scenario["price_multiplier"]
        hardware_revenue = price * (us_units + export_units * product["export_price_fraction_of_us"])
        subscribers = average_active * product["subscription_attach"]
        subscription_revenue = subscribers * product["subscription_annual_price"]
        revenue = hardware_revenue + subscription_revenue

        components = cost_of_components(config, product, scenario, cumulative_units)
        conversion = product["automated_conversion_cost" if factory_ready else "supervised_conversion_cost"]
        field_service = product["automated_field_cost_per_unit" if field_ready else "supervised_field_cost_per_unit"]
        in_house = min(plant_capacity, units)
        contract = units - in_house
        hardware_cost = units * (components + conversion + field_service + product["shipping_warranty_reserve_per_unit"])
        hardware_cost += (
            contract * product["contract_manufacturer_cost_premium"]
            + in_house * product["owned_factory_maintenance_variable_cost"]
            + export_units * product["extra_export_cost_per_unit"]
            + hardware_revenue * product["sales_channel_cost_fraction"]
        )
        connected_cost = average_active * product["connected_service_cost_per_active_home"]
        subscription_cost = subscribers * product["subscription_annual_variable_cost"]
        cost_multiplier = scenario["cost_multiplier"]
        hardware_cost *= cost_multiplier
        recurring_cost = (connected_cost + subscription_cost) * cost_multiplier
        variable_cost = hardware_cost + recurring_cost
        gross_contribution = revenue - variable_cost
        fixed_opex = (
            product["annual_fixed_launch_opex"] * (1 + product["annual_fixed_opex_growth"]) ** (year - 1)
            + blocks * product["annual_fixed_opex_per_owned_block"]
        ) * cost_multiplier

        next_demand = None
        if year < config["horizon_years"]:
            next_demand = sum(
                sum(region.demand(plan[year], life, replacement))
                for region, plan in zip(regions, planned)
            )
        orders = year_end_orders(product, year, blocks, next_demand, factory_ready)
        growth_capex = orders * product["cash_capex_per_owned_block"] * cost_multiplier
        working_capital = revenue * config["net_working_capital_fraction_of_revenue"]
        cash_flow = gross_contribution - fixed_opex - growth_capex - (working_capital - prior_working_capital)
        cumulative_cash += cash_flow
        npv += cash_flow / (1 + config["discount_rate"]) ** year
        yield {
            "embodiment": embodiment,
            "scenario": case,
            "year_from_launch": year,
            "illustrative_calendar_year": year + config["illustrative_launch_year"] - 1,
            "factory_gate": factory_ready,
            "field_gate": field_ready,
            "us_first": placements[0][0],
            "us_replacements": placements[0][1],
            "export_first": placements[1][0],
            "export_replacements": placements[1][1],
            "unfilled_purchase_intent": sum(map(sum, demand)) - units,
            "us_active_end": round(regions[0].active),
            "non_us_active_end": round(regions[1].active),
            "us_unit_price": round(price, 2),
            "component_cost_per_unit": round(components * cost_multiplier, 2),
            "hardware_variable_cost_per_unit": round(hardware_cost / units, 2) if units else 0,
            "us_serviceable_cohort": regions[0].sam,
            "own_blocks_active": blocks,
            "outsourced_units": contract,
            "qualified_factory_units": units if factory_ready else 0,
            "qualified_field_units": units if field_ready else 0,
            "hardware_revenue": round(hardware_revenue),
            "subscription_revenue": round(subscription_revenue),
            "total_revenue": round(revenue),
            "total_variable_expense": round(variable_cost),
            "gross_contribution": round(gross_contribution),
            "fixed_cash_opex": round(fixed_opex),
            "factory_growth_capex": round(growth_capex),
            "working_capital_end": round(working_capital),
            "cash_flow_before_tax_debt": round(cash_flow),
            "cumulative_cash_including_year_zero": round(cumulative_cash),
            "npv_including_year_zero": round(npv),
        }
        blocks += orders
        prior_working_capital = working_capital
        cumulative_units += units


def summary(config, all_cases):
    lines = [
        "# Financial model results",
        "",
        "Illustrative scenarios in constant 2026 U.S. dollars. The annual CSV gives both geographies for each",
        "of the ten operating years. Financial columns in the summary use millions of dollars.",
        "",
        "## Addressable markets at mature U.S. prices",
        "",
        "| Embodiment | U.S. TAM homes, millions | U.S. TAM lifetime hardware stock, $bn | U.S. TAM annualized hardware, $bn | U.S. SAM homes, millions | Non-U.S. SAM homes, millions | U.S. SAM + non-U.S. SAM hardware stock, $bn |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for product in config["embodiments"].values():
        m = market_size(config, product)
        merged_sam = m["us_sam_mature_hardware_stock_value"] + m["non_us_sam_mature_hardware_stock_value"]
        lines.append(
            f"| {product['label']} | {m['us_tam_homes']/1e6:,.1f} | "
            f"{m['us_tam_mature_hardware_stock_value']/1e9:,.1f} | "
            f"{m['us_tam_annualized_hardware']/1e9:,.1f} | {m['us_sam_homes']/1e6:,.1f} | "
            f"{m['non_us_sam_homes']/1e6:,.1f} | {merged_sam/1e9:,.1f} |"
        )
    lines.extend([
        "",
        "Each embodiment is a separate company scenario. Buyers overlap across rows and the market values cannot",
        "be added. Non-U.S. serviceable markets are explicit planning hypotheses. TAM stock value is a one-unit",
        "per eligible home ceiling. Annualization divides that ceiling by six and is neither revenue nor demand.",
        "",
        "## Operating and financial outcomes",
        "",
        "| Embodiment | Scenario | Active U.S. homes in Y6 | U.S. / non-U.S. Y10 shipments | Y10 revenue | Y10 variable costs | Y10 fixed cash opex | 10-year factory capex | Peak cash deficit | Cash break-even year | 10-year NPV |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for (embodiment, case), rows in all_cases.items():
        y6, last = rows[5], rows[-1]
        end_us = last["us_first"] + last["us_replacements"]
        end_export = last["export_first"] + last["export_replacements"]
        capex = sum(row["factory_growth_capex"] for row in rows)
        initial_cash = -config["embodiments"][embodiment]["year_zero_design_and_tooling"]
        trough = min(initial_cash, *(row["cumulative_cash_including_year_zero"] for row in rows))
        # Use the first year the model reaches nonnegative cash and stays there.
        breakeven = next(
            (
                row["year_from_launch"]
                for index, row in enumerate(rows)
                if all(r["cumulative_cash_including_year_zero"] >= 0 for r in rows[index:])
            ),
            "—",
        )
        lines.append(
            f"| {embodiment} | {case} | {y6['us_active_end']:,} | {end_us:,} / {end_export:,} | "
            f"{last['total_revenue']/1e6:,.0f} | {last['total_variable_expense']/1e6:,.0f} | "
            f"{last['fixed_cash_opex']/1e6:,.0f} | {capex/1e6:,.0f} | {-trough/1e6:,.0f} | "
            f"{breakeven} | {last['npv_including_year_zero']/1e6:,.0f} |"
        )
    return "\n".join(lines + mass_adoption_cases(config)) + "\n"


def mass_adoption_cases(config):
    households = config["us_households_2036"]
    lines = [
        "",
        "## Industry throughput sensitivities",
        "",
        "These sensitivities cover repeated industry placements. The operating projections above represent",
        "one company. The cases assume 50% U.S. allocation unless the stated volume is U.S. only, with",
        "distinct newly qualified homes, with replacement and second units reported separately. A previously",
        "unsuccessful placement can be retried. Each home can newly qualify only once across the shown cohorts.",
        "",
        "| Annual completed volume and placement | Cohorts ending in 2036 | Base active homes | Improved skill case |",
        "|---|---:|---:|---:|",
    ]

    def active_homes(units, share, years, activation, retention):
        ever_qualified = 0
        active = 0
        for _ in range(years):
            new = min(households - ever_qualified, units * share * activation)
            active = active * retention + new
            ever_qualified += new
        return active

    reference = [
        "",
        "## U.S. category adoption in 2036",
        "",
        "Planning hypotheses for the exact hand across suppliers, separate from the firm's own sales.",
        "",
        "| Case | Worldwide units per year | Material cohorts | Active U.S. first-system homes | U.S. homes with two active systems |",
        "|---|---:|---:|---:|---:|",
    ]
    for label, inputs in config["industry_reference_adoption"].items():
        active = active_homes(
            inputs["annual_global_units"], inputs["us_allocation"], inputs["cohorts"],
            inputs["qualification"], inputs["retention"],
        )
        pairs = active * inputs["active_second_fraction"]
        reference.append(
            f"| {label} | {inputs['annual_global_units']:,} | {inputs['cohorts']} | "
            f"{active:,.0f} ({active/households:.2%}) | {pairs:,.0f} |"
        )

    for volume, share, years in ((20, 0.50, 6), (20, 1.0, 6), (50, 0.50, 3), (100, 0.50, 3), (50, 0.50, 6)):
        region = "U.S. placements" if share == 1.0 else "global units"
        base = active_homes(volume*1e6, share, years, 0.8, 0.9) / households
        better = active_homes(volume*1e6, share, years, 0.9, 0.95) / households
        lines.append(f"| {volume}m {region} | {years} | {base:.1%} | {better:.1%} |")

    lines.extend(["", "| Target by 2036 | U.S. allocation | Base global good units/year | Improved skill case |",
                  "|---|---:|---:|---:|"])
    for years in (3, 4, 6, 8):
        target = households * 0.7
        base = target / active_homes(1, 0.5, years, 0.8, 0.9)
        better = target / active_homes(1, 0.5, years, 0.9, 0.95)
        assert abs(active_homes(base, 0.5, years, 0.8, 0.9) - target) < 1
        assert abs(active_homes(better, 0.5, years, 0.9, 0.95) - target) < 1
        lines.append(f"| 70% active homes, {years} cohorts | 50% | {base/1e6:.1f}m | {better/1e6:.1f}m |")
    base_six = households * 0.7 / active_homes(1, 0.5, 6, 0.8, 0.9)
    lines.extend([
        "",
        f"If half of those active homes also keep a second active system, the equal-efficiency six-cohort",
        f"benchmark is {1.5*base_six/1e6:.1f}m global systems per year. Outdoor activation, return rates,",
        "useful life and seasonality can change that multiplier. The second system adds volume within a home.",
    ])
    return reference + lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE/"projections")
    args = parser.parse_args()
    config = json.loads((HERE/"assumptions.json").read_text())
    all_cases = {
        (embodiment, case): list(run(config, embodiment, case))
        for embodiment in config["embodiments"]
        for case in config["scenarios"]
    }
    rows = [row for cases in all_cases.values() for row in cases]
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output/"annual.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (args.output/"summary.md").write_text(summary(config, all_cases))


if __name__ == "__main__":
    main()
