"""Replay guaranteed basket coverage distinct from redeemed quantities and fiscal cost."""

from csv import DictReader
from math import ceil
from pathlib import Path
import sys

from acceptance import DIVISIONS, Region, verdict

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows

RAMP = (.05, .10, .19, .29, .41, .55, .70, .86, 1, 1.04)


def load(name):
    with (HERE / name).open(newline="") as source:
        return [{k: v if k in {"case", "geography", "offer", "target_column"} else float(v) for k, v in row.items()}
                for row in DictReader(source)]


def coverage_fixture(data, loss_key=None):
    for r in data:
        center = r["high_point"] - (r[loss_key] if loss_key else 0)
        width = r["verification_width"]
        yield Region(r["geography"], int(r["original_citizens"]), center - width, min(1, center + width), True, True)


def proof(cases, data):
    end = list(coverage_fixture(data))
    choice = list(coverage_fixture(data, "high_choice_loss"))
    population = sum(raw.original_weight for raw in end)
    national = sum(r["original_citizens"] * r["high_point"] for r in data) / population
    national_lower = sum(r.original_weight * r.continuously_eligible_and_covered_lower for r in end) / population
    for p in cases:
        high = p["case"] == "high"
        practical = round(national * population) if high else int(p["targeted_people"])
        yield dict(case=p["case"], frame_citizens=population, modeled_access_citizens=practical,
                   continuous_full_coverage_point=round(national, 6) if high else round(p["subnational_full_basket_people"] / population, 6),
                   continuous_full_lower=round(national_lower, 6) if high else "",
                   minimum_division_lower=round(min(r.continuously_eligible_and_covered_lower for r in end if r.geography in DIVISIONS), 6) if high else "",
                   authorized_national_main=verdict(end, high),
                   national_95=verdict(end, high, coverage=.95),
                   every_territory_50=verdict(end, high, every_territory=True),
                   with_two_choice_sets=verdict(choice, high))


def delivery(cases, data, *, delay=False, utilization_shock=False):
    for p, profile in zip(cases, proof(cases, data)):
        high = p["case"] == "high"
        cumulative_gap = npv_gap = 0
        last_nodes = last_reach = 0
        for year, ramp in enumerate(RAMP, 2028):
            reached = min(profile["frame_citizens"], round(profile["modeled_access_citizens"] * ramp))
            uptake = min(1, p["take_up"] + .16 * utilization_shock)
            unit = p["ordinary_basket_2026"]
            if high and year < 2034 + 3 * delay:
                unit += p["physical_delay_add_unit"]
            if utilization_shock:
                unit *= 1.14
            baskets = round(reached * 12 * uptake)
            equivalent = baskets / 12
            daily = equivalent * 1.5 / 1000
            dedicated = daily * (.14 if high else .1)
            nodes = ceil(dedicated / 155)
            food = baskets * unit
            prepared = baskets * p["prepared_service_fraction"] * p["extra_prepared_cost"]
            administration = .05 * food + reached * p["extra_ordinary_support"]
            node_capex = max(0, nodes - round(.95 * last_nodes)) * 4_800_000
            reimbursement_system = .014 * administration + max(0, reached - last_reach) * 7
            cost = food + prepared + administration + node_capex + reimbursement_system
            overlap = p["existing_eligible_program_offset"] * ramp * (.5 if utilization_shock else 1)
            net = cost - overlap
            new_funding = p["funding_2036"] * ramp * (.9 if utilization_shock else 1)
            gap = net - new_funding
            cumulative_gap += gap
            npv_gap += gap / 1.04 ** (year - 2027)
            last_nodes, last_reach = nodes, reached
            yield dict(case=p["case"], year=year, robotics_delay=delay, stress=utilization_shock,
                       practical_access_or_targeted_people=reached, redeemed_person_months=baskets, equivalent_users=round(equivalent),
                       supply_at_1p5kg_tonnes_a_day=round(daily), dedicated_tonnes_a_day=round(dedicated), dedicated_nodes=nodes,
                       basket_cost_2026=round(unit, 2), groceries=round(food), non_kitchen_meals_supplement=round(prepared),
                       offline_last_mile_and_administration=round(administration), dedicated_network_capex=round(node_capex),
                       payments_implementation=round(reimbursement_system), gross_fiscal_cost=round(cost),
                       reconciled_overlap_hypothesis=round(overlap), incremental_budget=round(net),
                       modeled_new_funding=round(new_funding), signed_funding_gap=round(gap),
                       cumulative_gap=round(cumulative_gap), pv_signed_gap=round(npv_gap))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases, regions = load("cases.csv"), load("regions.csv")
    write_rows(out / "qualification.csv", list(proof(cases, regions)))
    rows = list(delivery(cases, regions)) + list(delivery(cases, regions, delay=True))
    rows += list(delivery([cases[-1]], regions, delay=True, utilization_shock=True))
    write_rows(out / "public_annual.csv", rows)
    replay_annual_service_offers(load("offers.csv"), cases, out)
