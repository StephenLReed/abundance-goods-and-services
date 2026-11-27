"""Replay a preliminary cloud-habitat program and separately assess mission economics."""

from csv import DictReader
from datetime import date, timedelta
from itertools import product
from math import ceil, radians, sin, sqrt
from pathlib import Path
import sys

from acceptance import Demonstration, Program

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows

RUN_SPEND = (.035,.05,.07,.08,.09,.11,.12,.14,.145,.16)
RECEIPTS = (.075,.075,.08,.09,.105,.115,.115,.12,.115,.11)


def load(name):
    with (HERE / name).open(newline="") as stream:
        return [{k: v if k in {"case", "offer", "target_column"} else float(v) for k, v in row.items()}
                for row in DictReader(stream)]


def evidence(cases):
    for p in cases:
        program = Program(bool(p["independent_review"]), int(p["capital_binding"]), int(p["private_binding"]),
                          int(p["actual_draw_by_2036"]), True, True, 2, 30, True,
                          frozenset(f"visit-{i}" for i in range(int(p["station_visits"]))),
                          bool(p["material_station_work"]), bool(p["qualified_dispatch"]), bool(p["exact_external_node"]))
        mission = Demonstration(bool(p["venus_free_flight"]), bool(p["full_crew_funding"]),
                                bool(p["accepted_crew_authority"]), bool(p["departed"]), 2, int(p["days_in_cloud"]),
                                bool(p["safe_return"]))
        yield dict(case=p["case"], credible_preliminary=program.preliminary(), contributing_station=program.with_station(),
                   exact_external_node=program.with_station(exact=True), compatible_dispatch=program.with_station(dispatch=True),
                   actual_robotic_precursor=mission.approved_independent_material_free_flying_test_at_venus,
                   station_plus_ready=program.with_station() and mission.ready(),
                   station_plus_departed=program.with_station() and mission.departs(),
                   station_plus_safe_return=program.with_station() and mission.completes(),
                   development_investment_hypothesis=p["capital_binding"], private_share=round(p["private_binding"]/p["capital_binding"], 4),
                   candidate_funded_provider_network=int(p["eligible_partner_programs"]))


def sizes():
    ru = 8.314462618
    for altitude, pressure, temperature in ((50, 106391.25, 348.15), (55, 50000, 303.15)):
        for gas,molar in (("air",.02897),("helium",.004003)):
            lift = pressure * (.04345-molar)/(ru*temperature)
            yield dict(altitude_km=altitude, ambient_pascal=pressure, gas=gas, net_gas_only_kg_m3=round(lift, 4),
                       tonnes_at_77521_m3=round(lift*77521/1000,2), payload_70t_minimum_m3=round(70_000/lift),
                       ideal_tangent_escape_impulse_km_s=round(sqrt(2*398600/(6378+400)+6.2)-sqrt(398600/(6378+400)), 3),
                       ideal_escape_at_800km=round(sqrt(2*398600/(6378+800)+6.2)-sqrt(398600/(6378+800)), 3),
                       pure_plane_change_at_800km_assuming_47deg=round(2*sqrt(398600/(6378+800))*sin(radians(47/2)), 3))


def mission_cost():
    stacks = (348.5, 266.3)
    for name, load_t, unit_freight, design, contingency in (
        ("favorable",120,50_000_000,3_000_000_000,.35),
        ("mid",80,110_000_000,8_000_000_000,.50),
        ("stress",50,200_000_000,15_000_000_000,.70),
    ):
        flights = sum(ceil(m/load_t) for m in stacks)
        yield dict(path=name, net_to_selected_orbit_per_flight_t=load_t, base_nonfreight_design=design,
                   launch_equivalent_flights=flights, assumed_freight_charge=unit_freight, contingency=contingency,
                   worked_mission_cost=round((flights*unit_freight+design)*(1+contingency)),
                   latest_arithmetic_earth_departure=(date(2036,9,30)-timedelta(days=440)).isoformat())


def annual(cases, delayed=False, adverse=False):
    for p in cases:
        cash = pv = maximum_deficit = 0
        for y in range(10):
            year = 2028+y
            capable = p["case"] == "high" and year >= 2034+3*delayed
            planned = p["program_actual_cost"]*RUN_SPEND[y]
            allocated_hardware_and_tests = .56*planned*(.9 if capable else 1)
            allocated_work = .44*planned
            if adverse:
                allocated_hardware_and_tests *= 1.34
                allocated_work *= 1.17
            released = p["program_sponsor_target"]*RECEIPTS[y]*(.76 if adverse else 1)
            contract_fee = released*(.10 if p["case"]=="high" else .04)
            external_capital = released-contract_fee
            flow = released-allocated_hardware_and_tests-allocated_work
            cash += flow
            pv += flow/(1.10**(y+1))
            maximum_deficit = max(maximum_deficit,-cash)
            yield dict(case=p["case"], year=year, delayed_physical=delayed, funding_and_cost_stress=adverse,
                       funded_work_fees=round(contract_fee), released_sponsor_capital_hypothesis=round(external_capital),
                       knowledge_and_rules=round(allocated_work), physical_hardware_test_and_delivery=round(allocated_hardware_and_tests),
                       required_development_cash_cost=round(allocated_hardware_and_tests+allocated_work),
                       program_cash_flow=round(flow), cumulative_cash=round(cash),
                       peak_sponsor_deficit=round(maximum_deficit), present_program_cash=round(pv))


if __name__=="__main__":
    out=Path(sys.argv[1]) if len(sys.argv)>1 else HERE/"projections"
    cases=load("cases.csv")
    write_rows(out/"assessment.csv",list(evidence(cases)))
    write_rows(out/"lift_and_departure.csv",list(sizes()))
    write_rows(out/"illustrative_mission_cost.csv",list(mission_cost()))
    rows=list(annual(cases))+list(annual([cases[-1]],delayed=True))+list(annual([cases[-1]],delayed=True,adverse=True))
    write_rows(out/"program_cash.csv",rows)
    replay_annual_service_offers(load("offers.csv"),cases,out)
