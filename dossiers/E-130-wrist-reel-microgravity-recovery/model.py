"""Independent equipment, audited experiments and evidenced-case planning."""

from collections import defaultdict
from csv import DictReader
from dataclasses import dataclass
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
    branch:str
    robotics_ready:int
    permit_delay:int
    price:float
    cost:float
    reach:float


CASES=(
    Case("base","base",2042,0,.97,1.07,1),
    Case("central","central",2035,0,1,1,1),
    Case("series_high","series",2031,0,1,.92,1),
    Case("slower_qualification_and_weaker_orders","central",2043,2,.88,1.19,.54),
    Case("central_delayed_physical_automation","central",2044,0,1,1.04,1),
    Case("series_high_delayed_physical_automation","series",2045,0,1,1.03,1),
)


def read(file,names,ratios=()):
    with (HERE/file).open(newline="") as stream:
        for row in DictReader(stream):
            yield {k:v if k in names else float(v) if k in ratios else int(v) for k,v in row.items()}


def cashflow(x,c):
    first=x[f"{c.branch}_first"]+c.permit_delay
    goals=[round(x[f"{c.branch}_{place}"]*c.reach) for place in ("us","export")]
    annual_limits=[x["us_addressable_new_per_year"],x["global_addressable_new_per_year"]-x["us_addressable_new_per_year"]]
    caps=[x["us_stock_ceiling"],x["export_stock_ceiling"]]
    stock=[0,0]
    pv=running=peak=prev_wc=0
    for year in range(START,first+YEARS):
        annual=x["operating_program_overhead"]*(.42 if year<first else 1.026**(year-first))*c.cost
        develop=x["development_and_qualification"]*c.cost/(first-START) if year<first else 0
        new=[0,0]
        ready_installations=contracts=0
        if year>=first:
            ramp=min(1.30,((year-first+1)/max(1,TARGET-first+1))**1.17)
            carry=[round(r*.923) for r in stock]
            want=[max(0,min(lim,cap-r,round(goal*ramp))) for goal,lim,cap,r in zip(goals,annual_limits,caps,carry)]
            ready_installations=x["skilled_manual_delivery_ceiling"]+(x["extra_automation_delivery_capacity"] if year>=c.robotics_ready else 0)
            if sum(want)>ready_installations:
                new[0]=min(want[0],round(ready_installations*want[0]/sum(want)))
                new[1]=min(want[1],ready_installations-new[0])
            else:
                new=want
            updated=[a+b for a,b in zip(carry,new)]
            contracts=(sum(updated)+sum(stock))/2
            stock=updated
        sales=(new[0]+.93*new[1])*x["us_initial_fee"]*c.price
        support=contracts*x["annual_renewal"]*c.price
        variable=x["manufacturing_or_field_cost"]*(1-x["qualified_automatable_build_fraction"] if year>=c.robotics_ready else 1)
        expense=(sum(new)*variable+contracts*x["annual_direct_service"])*c.cost+annual+develop
        wc=(sales+support)*.08
        flow=sales+support-expense-(wc-prev_wc)
        prev_wc=wc
        running+=flow
        pv+=flow/(1.12)**(year-START)
        peak=max(peak,-running)
        yield {"offer":x["offer"],"case":c.name,"year":year,"commercial_year":max(0,year-first+1),
               "new_us":new[0],"new_export":new[1],"us_active":stock[0],"ex_us_active":stock[1],
               "supplier_capacity_on_qualified_process":ready_installations,"receipts":round(sales+support),
               "outlay_before_working_capital":round(expense),"qualified_development_outlay":round(develop),
               "net_cash":round(flow),"peak_external_cash":round(peak),"npv_2027":round(pv)}


def summarize(data):
    groups=defaultdict(list)
    for row in data:
        groups[row["offer"],row["case"]].append(row)
    for vals in groups.values():
        current=next(r for r in vals if r["year"]==TARGET)
        yield {**current,"ten_year_discounted_npv_2027":vals[-1]["npv_2027"],"ten_year_peak_cash":vals[-1]["peak_external_cash"]}


def market(offers):
    for x in offers:
        u,g=x["us_addressable_new_per_year"],x["global_addressable_new_per_year"]
        yield {"offer":x["offer"],"commercial_unit":x["commercial_unit"],"us_annual_eligible_units":u,"global_annual_eligible_units":g,
               "us_new_installation_gross_value":u*x["us_initial_fee"],"world_new_installation_at_us_price":g*x["us_initial_fee"],
               "us_recurring_stock_ceiling":x["us_stock_ceiling"],"us_recurring_fee_ceiling":x["us_stock_ceiling"]*x["annual_renewal"],
               "direct_per_new_contract_margin_before_overhead":x["us_initial_fee"]-x["manufacturing_or_field_cost"]}


def funded(inputs):
    series=next(x for x in inputs if x["case"]=="series_high")
    cases=(
        ("ground_fixture_and_assisted_trials",2028,0,4,2,0,.45),
        ("bounded_passenger_host",2031,1,4,4,0,.55),
        ("fully_provisioned_series_programme",2032,2,series["proposed_couches"],6,4,.60),
        ("series_programme_loses_unaided_clearance",2032,2,series["proposed_couches"],6,0,.50),
    )
    for name,first,cabin_periods,couches,tests,strict,cover in cases:
        for year in range(first,first+YEARS):
            ramp=min(1,(year-first+1)/(TARGET-first+1))
            periods=round(cabin_periods*ramp)
            analogue_sessions=round(tests*ramp)
            strict_test_windows=round(strict*ramp)
            authorized_couches=couches if periods else 0
            fit_out=(authorized_couches+(series["spare_wrist_units"] if couches>=20 and authorized_couches else 0))*6250 if year==TARGET else 0
            operating=140000+analogue_sessions*62000+strict_test_windows*90000+periods*245000
            total=fit_out+operating
            partner=round(total*.30)
            outside=round((total-partner)*cover)
            yield {"programme":name,"year":year,"observable_occupied_periods":periods,
                   "operator_approved_couches_target":authorized_couches,
                   "test_sorties_or_analogue_sessions":analogue_sessions,"booked_instrumented_unaided_windows":strict_test_windows,
                   "gross_equipment_and_installation":fit_out,"qualification_and_operator_readiness":operating,
                   "total_cost":total,"owner_cost_share":partner,"assumed_committed_sponsors":outside,
                   "uncovered_programme_cost":total-partner-outside}


def cohorts(inputs):
    for row in inputs:
        for case,periods_lost in (("planned",0),("lost_one_repeat_window",1)):
            qualified=max(0,row["periods_with_approved_provision"]-periods_lost)
            yield {**row,"sensitivity":case,
                   "estimated_couch_devices_including_spares":row["proposed_couches"]+row["spare_wrist_units"],
                   "durably_run_occupied_periods":qualified,
                   "meets_overall_count_for_unaided_sample_if_authority_and_results_verified":(
                       qualified>=2 and row["proposed_unaided_attempts_each_period"]>=5 and row["proposed_distinct_participants"]>=3
                   )}


def main():
    products=list(read("offers.csv",{"offer","commercial_unit"},{"qualified_automatable_build_fraction"}))
    inputs=list(read("series_assumptions.csv",{"case"}))
    cash=[r for x in products for c in CASES for r in cashflow(x,c)]
    outputs={
        "original_forecast":list(e.forecast()),"payout_and_initial_recoil":list(e.acquisition_sensitivity()),
        "independent_arrest_sizing":list(e.approach_sensitivity()),"offset_rotation":list(e.offset_sensitivity()),
        "scenario_probability_of_passing_ten_attempts":list(e.acceptance_sampling()),"series_and_adoption":list(cohorts(inputs)),
        "commercial_markets":list(market(products)),"commercial_cash":cash,"commercial_summary":list(summarize(cash)),
        "vehicle_and_research_programme":list(funded(inputs)),
    }
    for key,rows in outputs.items():
        write_rows(HERE/"projections"/(key+".csv"),rows)


if __name__=="__main__":
    main()
