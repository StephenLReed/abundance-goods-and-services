"""Model equipment, qualified deployment and research programme funding for E-129."""

from collections import defaultdict
from csv import DictReader
from dataclasses import dataclass
from math import ceil
from pathlib import Path
import sys

import engineering as e

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import write_rows

START,TARGET,YEARS=2027,2036,10


@dataclass(frozen=True)
class Case:
    name:str
    target:str
    readiness_delay:int
    physical_robots_ready:int
    delivered_price:float
    cost:float
    demand:float=1


CASES=(
    Case("base","base",0,2042,0.96,1.10),
    Case("central","central",0,2035,1,1),
    Case("series_high","high",0,2031,1.0,0.94),
    Case("qualification_slip_and_thin_sales","central",2,2045,0.89,1.15,0.56),
    Case("central_robotics_delayed","central",0,2045,1,1.03),
    Case("series_high_robotics_delayed","high",0,2045,1.0,1.04),
)


def load(name,strings,ratios=()):
    with (HERE/name).open(newline="") as f:
        for data in DictReader(f):
            yield {k:v if k in strings else float(v) if k in ratios else int(v) for k,v in data.items()}


def sale(x,c):
    first=x[f"first_{c.target}"]+c.readiness_delay
    count_key="series" if c.target=="high" else c.target
    plans=[round(x[f"{count_key}_{g}"]*c.demand) for g in ("us","foreign")]
    active=[0,0]
    pv=cash=peak=wc=0
    for year in range(START,first+YEARS):
        startup=x["developer_years_capital"]/(first-START)*c.cost if year<first else 0
        office=x["annual_salaried_program_opex"]*c.cost*(0.35 if year<first else 1.022**(year-first))
        adds=[0,0]
        service_baseline=[0,0]
        cap=0
        ongoing=x["us_renewal_price"]*c.delivered_price
        if year>=first:
            ramp=min(1.27,((year-first+1)/max(3,TARGET-first+1))**1.12)
            if year==TARGET and first<=TARGET:
                ramp=1
            kept=[round(z*0.92) for z in active]
            market_limits=[x["us_addressable_annual_units"],x["other_country_addressable_annual_units"]]
            stock_limits=[x["us_active_service_cap"],x["foreign_active_service_cap"]]
            want=[max(0,min(ceiling,max_stock-k,round(ramp*p))) for p,k,ceiling,max_stock in zip(plans,kept,market_limits,stock_limits)]
            cap=x["annual_manual_unit_releases"]+(x["robot_approved_added_units_a_year"] if year>=c.physical_robots_ready else 0)
            if sum(want)>cap:
                adds[0]=min(want[0],round(want[0]*cap/sum(want)))
                adds[1]=min(want[1],cap-adds[0])
            else:
                adds=want
            newer=[k+a for k,a in zip(kept,adds)]
            service_baseline=[(prior+new)/2 for prior,new in zip(active,newer)]
            active=newer
        receipts=(adds[0]+0.93*adds[1])*x["setup_us_price"]*c.delivered_price+ongoing*(service_baseline[0]+0.9*service_baseline[1])
        build=x["build_per_unit_cost"]*c.cost*(1-x["fraction_equipment_build_cost_physical_automation"] if year>=c.physical_robots_ready else 1)
        expenses=build*sum(adds)+sum(service_baseline)*x["warranty_and_service_yearly_unit_cost"]*c.cost+startup+office
        old,wc=wc,receipts*0.08
        cf=receipts-expenses-(wc-old)
        cash+=cf
        peak=max(peak,-cash)
        pv+=cf/(1.12)**(year-START)
        yield {"offer":x["offer"],"case":c.name,"year":year,"commercial_year":max(0,year-first+1),
               "new_us":adds[0],"new_export":adds[1],"u_s_active_units_or_service_contracts":active[0],"ex_us_active_units_or_service_contracts":active[1],
               "qualified_physical_release_capacity":cap,"receipts":round(receipts),"unit_build_cash":round(sum(adds)*build),
               "outlay_before_working_capital":round(expenses),"cash":round(cf),"peak_external_cash":round(peak),"npv_2027":round(pv)}


def market(offers):
    for x in offers:
        u,g=x["us_addressable_annual_units"],x["us_addressable_annual_units"]+x["other_country_addressable_annual_units"]
        yield {"offer":x["offer"],"primary_unit":x["primary_unit"],"u_s_addressable_new_units":u,
               "global_addressable_new_units":g,"u_s_new_gross_tam":u*x["setup_us_price"],
               "global_new_tam_at_us_price":g*x["setup_us_price"],
               "domestic_recurring_scope_per_year":x["us_active_service_cap"]*x["us_renewal_price"],
               "contribution_per_first_sale_before_fixed_and_renewal":x["setup_us_price"]-x["build_per_unit_cost"]}


def funded(x):
    variants=(
        ("bench_and_two_user_analogue",2028,0,2,4,0,92000,0.55,0.67),
        ("central_confirmed_matched_trial",2030,1,4,8,1,185000,0.52,0.80),
        ("series_paired_and_flight_provision",2030,2,6,12,3,235000,0.65,0.83),
        ("series_missing_long_microgravity_access",2030,1,6,12,0,275000,0.47,0.70),
    )
    target=next(r for r in x if r["case"]=="series_high")
    for label,start,periods,people,runs,long_window,tech,carve,conversion in variants:
        for year in range(start,start+YEARS):
            milestone=min(1,(year-start+1)/(TARGET-start+1))
            lab=round(tech*(0.8+0.2*milestone))
            air_test_spend=round(52000*runs*milestone*1.04)
            continuous=round(325000*long_window*milestone)
            approved=max(0,round(periods*milestone))
            support=approved*209000
            supply=(target["proposed_cabin_seats"]+target["additional_spare_sets"])*3550 if year==TARGET and label.startswith("series") and periods>=2 else 0
            opex=lab+air_test_spend+continuous+support+supply
            owner=round(opex*0.29)
            requested=max(0,opex-owner)
            committed=round(requested*carve*conversion)
            yield {"programme":label,"year":year,"target_people_in_matched_study":people,"planned_qualified_paid_test_sorties":round(runs*milestone),
                   "booked_continuous_long_windows":round(long_window*milestone),"occupied_documented_provision_periods_plan":approved,
                   "equipment_build_and_kitting_ready":supply,
                   "shared_instrumentation_labor_and_analogue_cost":lab,"aviation_trial_cash":air_test_spend,
                   "allocated_continuous_window_cost":continuous,"qualified_mission_support_reservation":support,
                   "cost":opex,"owner_or_operator_cost_share":owner,"additional_assumed_verified_cofunding":committed,
                   "uncovered_budget":opex-owner-committed}


def cohort(x):
    for r in x:
        for runs in (0.50,0.75,1.0):
            kits=r["proposed_cabin_seats"]+r["additional_spare_sets"]
            people=int(r["independent_short_trial_people"]*runs)
            blocks=int(r["paired_record_blocks_all_three_arms"]*runs)
            yield {**r,"qualified_test_exposure_fraction_assumed":runs,"potential_independent_trial_people":people,
                   "possible_paired_record_blocks":blocks,"individual_short_condition_exposures":3*blocks,
                   "provision_total_kits_across_seats_and_spares":kits,
                   "two_period_quantity_condition_if_all_other_gates_hold":r["n_approved_occupied_flights_or_periods"]>=2}


def summarize(cash):
    book=defaultdict(list)
    for row in cash:
        book[row["offer"],row["case"]].append(row)
    for entries in book.values():
        stop=entries[-1]
        now=next(r for r in entries if r["year"]==TARGET)
        yield {**now,"ten_year_npv_at_2027":stop["npv_2027"],"ten_year_peak_external_funding":stop["peak_external_cash"]}


def main():
    offers=list(load("offers.csv",{"offer","primary_unit"},{"fraction_equipment_build_cost_physical_automation"}))
    inputs=list(load("series_inputs.csv",{"case","priority"}))
    finance=[r for x in offers for c in CASES for r in sale(x,c)]
    archive={
        "approved_probabilities":list(e.forecast()),"drag_and_fin_sensitivity":list(e.drag_strokes()),
        "thrust_to_meet_timing":list(e.required()),"flow_and_residual_error":list(e.disturbances()),
        "push_and_rotation_comparison":list(e.push_and_rotate()),"adoption_and_series_study":list(cohort(inputs)),
        "market_by_product":list(market(offers)),"product_and_service_cash":finance,"commercial_summary":list(summarize(finance)),
        "research_and_deployment_funding":list(funded(inputs)),
    }
    for name,rows in archive.items():
        write_rows(HERE/"projections"/f"{name}.csv",rows)


if __name__=="__main__":
    main()
