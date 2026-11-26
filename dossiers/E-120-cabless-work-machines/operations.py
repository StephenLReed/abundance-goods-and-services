"""Derived work economics, physical scale and independent recovery stress screens."""

from csv import DictReader
from itertools import product
from math import comb
from pathlib import Path

SOURCE = Path("/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/cabless-work-machines")
FACTOR = .08/(1-1.08**-7)
REFERENCE = {
    "orchard": (1000,34,4,9000,45000,.08),
    "earthmover":(1200,47,2,14000,90000,.12),
    "terminal":(2600,42,4,23000,125000,.06),
    "mine":(5000,60,6,65000,320000,.05),
}


def field_economics():
    for label,(hours,wage,batch,extra,premium,loss) in REFERENCE.items():
        for branch,desk,more_loss,more_cost in (
            ("source_reference",batch,0,0),("dedicated_one_machine_per_supervisor",1,0,0),
            ("strong_site_integration",8,-.025,-.10),("more_lost_time_and_recovery",batch,.06,.25),
        ):
            productive=hours*(1-loss-more_loss)
            saved=productive*wage
            supervision=hours*wage*1.2/desk
            repair_and_recovery=extra*(1+more_cost)
            before_cap=saved-supervision-repair_and_recovery
            yield {
                "example":label,"comparison":branch,"productive_hours_equal_work_proxy":round(productive,1),
                "simultaneous_machines_per_supervisor":desk,"matched_manual_cost_avoided_for_equivalent_hours":round(saved),
                "actual_staff_cash_supervision":round(supervision),"maintenance_recovery_and_other_cash":round(repair_and_recovery),
                "max_incremental_capital_at_equal_cost":round(max(0,before_cap/FACTOR)),
                "incremental_acquisition_capital":premium,"annual_incremental_surplus":round(before_cap-premium*FACTOR),
            }


def production_and_energy():
    for label,mass,km,coef,hvac_hours in (
        ("light_machine",82,8000,.018,800),
        ("source_midsize_reference",700,25000,.020,1000),
        ("large_site_machine",1350,46000,.035,1600),
    ):
        kwh=mass*9.80665*coef*km*1000/3_600_000/.85
        for compute_kw in (.15,.75,1.4):
            saved_hvac=1.5*hvac_hours
            added=compute_kw*hvac_hours
            yield {
                "case":label,"cab_support_mass_removed_kg":mass,"annual_km":km,"rolling_resistance":coef,
                "gross_removed_rolling_energy_input_kwh":round(kwh,1),"gross_removed_hvac_input_kwh":round(saved_hvac,1),
                "computing_and_sensing_kwh_if_same_operating_hours":round(added,1),
                "net_before_payload_effects_and_other_accessories_kwh":round(kwh+saved_hvac-added,1),
            }


def remote_workload():
    # Independent disturbance in a short response interval with an optional common event.
    for sites,p,common,chairs in product((2,4,6,8),(.025,.055),(0,.01),(1,2)):
        if chairs>=sites:
            continue
        separate=sum(comb(sites,k)*p**k*(1-p)**(sites-k) for k in range(chairs+1,sites+1))
        yield {
            "machines_in_one_bounded_local_operating_pool":sites,"direct_intervention_ready_people":chairs,
            "per_machine_unplanned_request_per_window":p,"all_machine_common_cause_request":common,
            "independent_chance_needs_more_concurrent_people":round(separate,6),
            "shortfall_chance_under_joint_event_sensitivity":round(common+(1-common)*separate,6),
        }


def delivery_unit():
    for orders,active,capital,opex in product((1.,2.,3.),(.55,.65,.75),(6500,11000),(7000,11200)):
        shipped=orders*2400*active
        yield {
            "completed_paid_orders_per_productive_hour":orders,"active_fraction_of_2400_scheduled_hours":active,
            "incremental_equipment_capital":capital,"incremental_annual_operating_cash":opex,
            "delivered_orders_year":round(shipped),"required_delivery_fee_before_overhead":round((opex+capital*FACTOR)/shipped,2),
        }


def observe():
    with (SOURCE/"CW00-observations.csv").open() as f:
        yield from DictReader(f)


def expansion_context():
    for annual in (100,1000,5000,12000):
        yield {"new_units_annual_at_one_oem":annual,"units_per_week_at_50_working_weeks":annual/50,
               "qualification_and_tooling_cash_per_unit_over_three_years_at_6m":round(6e6/(3*annual),2)}
