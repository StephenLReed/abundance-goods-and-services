"""Replay E-101 commissioned power, availability and ten-year plant finance."""

import argparse
import json
from math import ceil, exp, isclose, lgamma, log, log1p
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows


def lower_tail(n, threshold, p):
    """Probability of strictly fewer available units under an independent illustration."""
    return sum(
        exp(lgamma(n + 1) - lgamma(k + 1) - lgamma(n - k + 1) + k * log(p) + (n - k) * log1p(-p))
        for k in range(min(threshold, n + 1))
    )


def finance(cfg, offer_name, variant, o, case):
    term = cfg["term"]
    extra = cfg["overheads"]
    years = list(range(term["first_year"], term["first_year"] + term["years"]))
    shape = "depicted_units" if variant.startswith("depicted") else "central_units"
    delayed = [variant.endswith("robotics_delay") and (
        extra["robotics_delay_start"] <= y < extra["robotics_delay_start"] + extra["robotics_delay_years"]
    ) for y in years]
    weights = o["capex_shares_by_lead_year"]
    if not isclose(sum(weights), 1):
        raise ValueError("Capital disbursements must sum to the total plant cost.")
    unit_size = o["unit_mwe"]
    additions = [
        round(n * case["volume_scale"] * (
            1 - o["delay_exposed_fraction"] * (1 - extra["delayed_throughput_fraction"]) if limited else 1
        )) for n, limited in zip(o[shape], delayed, strict=True)
    ]
    build_cost = [
        n * unit_size * 1000 * o["capital_per_net_kw"] * case["capital_factor"] * (
            1 + extra["delayed_additional_cost_fraction"] if limited else 1
        ) for n, limited in zip(additions, delayed, strict=True)
    ]
    payments = [0.0] * len(years)
    setup = o["setup"] * case["capital_factor"]
    for i, completed_cost in enumerate(build_cost):
        for lead, share in enumerate(weights):
            if i < lead:
                setup += completed_cost * share
            else:
                payments[i - lead] += completed_cost * share
    cash = npv = -setup
    peak = cumulative_investment = setup
    built_units = 0
    prior_working_capital = 0
    for i, (year, added, capex) in enumerate(zip(years, additions, payments, strict=True)):
        qualifies_high = variant == "depicted_high" and year == cfg["target_year"]
        accepted_by_q4 = added if qualifies_high else int(added * 0.75)
        q4_gw = (built_units + accepted_by_q4) * unit_size / 1000
        average_kw = (built_units + added * (0.625 if qualifies_high else 0.5)) * unit_size * 1000
        built_units += added
        mwh = average_kw / 1000 * term["annual_hours"] * o["availability_factor_for_sales"]
        revenue = mwh * o["billing_price_per_mwh"] * case["price_factor"]
        fixed = o["fixed_overhead"] + average_kw * o["fixed_unit_opex_per_kw"]
        variable = mwh * o["variable_opex_per_mwh"]
        capacity_contract = average_kw * o["power_reservation_per_kw_year"]
        energy_contract = mwh * o["procured_mwh_cost"]
        costs = case["cost_factor"] * (fixed + variable + capacity_contract + energy_contract)
        work = extra["working_capital_fraction"] * revenue
        cash_flow = revenue - costs - capex - (work - prior_working_capital)
        prior_working_capital = work
        cumulative_investment += capex
        cash += cash_flow
        npv += cash_flow / (1 + term["discount_rate"]) ** (i + 1)
        peak = max(peak, -cash)
        yield {
            "offer": offer_name, "case": variant, "calendar_year": year, "new_accepted_units_or_blocks": added,
            "q4_entry_net_gw": round(q4_gw, 4), "year_end_net_gw": round(built_units * unit_size / 1000, 4),
            "delivered_scenario_twh": round(mwh / 1e6, 4), "revenue": round(revenue), "cash_operating_and_supply_cost": round(costs),
            "in_year_capex": round(capex), "cumulative_capex_incl_setup": round(cumulative_investment),
            "cash_flow": round(cash_flow), "npv_including_setup": round(npv), "peak_cash_deficit": round(peak),
        }


def summarize(cfg, groups):
    high = cfg["compact_production"]
    compact = cfg["offers"]["compact"]
    n = round(cfg["literal_net_gw"] * 1000 / compact["unit_mwe"])
    threshold = round(cfg["tolerant_net_gw"] * 1000 / compact["unit_mwe"])
    cluster_units = round(high["capacity_lost_cm_gw"] * 1000 / compact["unit_mwe"])
    slots = ceil(high["mature_acceptances_per_year"] * high["factory_acceptance_workdays"] / high["workdays"])
    lines = [
        "# E-101 capacity, availability and ten-year projections", "",
        f"The depicted compact route needs {n:,} accepted units and at least {slots} parallel acceptance slots at the stated occupancy.",
        f"At independent 90% hourly availability the modeled chance of less than 13.5 GW is {lower_tail(n, threshold, 0.90):.2%}.",
        f"With 95% independent availability among remaining units after a common 1 GW block loss, "
        f"the conditional one-hour risk rises to {lower_tail(n - cluster_units, threshold, 0.95):.2%}.",
        "",
        "| Offer | Case | Q4 2036 / final net GW | Y10 TWh | Y10 revenue / cost, $bn | Capex / peak shortfall / NPV, $bn |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for (offer, case), rows in groups.items():
        target = next(r for r in rows if r["calendar_year"] == cfg["target_year"])
        last = rows[-1]
        lines.append(
            f"| {offer} | {case} | {target['q4_entry_net_gw']:.3f} / {last['year_end_net_gw']:.3f} | "
            f"{last['delivered_scenario_twh']:.1f} | {last['revenue']/1e9:.2f} / {last['cash_operating_and_supply_cost']/1e9:.2f} | "
            f"{last['cumulative_capex_incl_setup']/1e9:.2f} / {last['peak_cash_deficit']/1e9:.2f} / {last['npv_including_setup']/1e9:.2f} |"
        )
    term = cfg["term"]
    crf = term["discount_rate"] / (1 - (1 + term["discount_rate"]) ** -term["owned_plant_years"])
    lines.extend(["", "Depicted simple operating plus capital recovery floors at full modeled Q4 scope:"])
    for label, spec in cfg["offers"].items():
        case = cfg["cases"]["depicted_high"]
        kw = cfg["literal_net_gw"] * 1e6
        capex = (kw * spec["capital_per_net_kw"] + spec["setup"]) * case["capital_factor"]
        mwh = kw / 1000 * term["annual_hours"] * spec["availability_factor_for_sales"]
        opex = (spec["fixed_overhead"] + kw * (spec["fixed_unit_opex_per_kw"] + spec["power_reservation_per_kw_year"])
                + mwh * (spec["variable_opex_per_mwh"] + spec["procured_mwh_cost"])) * case["cost_factor"]
        lines.append(f"- {label} at a flat {term['owned_plant_years']}-year recovery is about ${(capex * crf + opex) / mwh:.0f}/MWh.")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "projections")
    args = parser.parse_args()
    cfg = json.loads((HERE / "assumptions.json").read_text())
    year = cfg["target_year"] - cfg["term"]["first_year"]
    groups = {
        (label, variant): list(finance(cfg, label, variant, offer, case))
        for label, offer in cfg["offers"].items()
        for variant, case in cfg["cases"].items()
    }
    if any(groups[label, "depicted_high"][year]["q4_entry_net_gw"] < cfg["literal_net_gw"] for label in cfg["offers"]):
        raise ValueError("A depicted 2036 option lacks the literal nameplate or reserve target.")
    production = cfg["compact_production"]
    if production["high_factory_robotic_share"] <= 0.5 or production["high_automatic_transport_share"] <= 0.5:
        raise ValueError("The high automation targets miss the independent D121 exercise.")
    before_q4 = production["mature_acceptances_per_year"] * 0.75
    if cfg["offers"]["compact"]["depicted_units"][year] > before_q4:
        raise ValueError("Throughput does not leave a full delivery quarter.")
    write_rows(args.output / "annual.csv", [row for rows in groups.values() for row in rows])
    (args.output / "summary.md").write_text(summarize(cfg, groups))


if __name__ == "__main__":
    main()
