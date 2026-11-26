"""Independent resort-air, fixed-lift, and equipment service economics for E-127."""

from collections import defaultdict
from csv import DictReader
from dataclasses import dataclass
from math import ceil
from pathlib import Path
import sys

import engineering as e

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import write_rows

START, TARGET, TERM, DISCOUNT = 2027, 2036, 10, 0.12
AIR = {"four_seat_pilotless_approved_ski_ascent","larger_cabin_pilotless_ski_ascent"}


@dataclass(frozen=True)
class Scenario:
    case: str
    style: str
    approval_delay: int
    physical_robotics: int
    cost_weight: float
    demand: float
    net_fare_factor: float


SCENARIOS = (
    Scenario("base","base",0,2042,1.07,1,0.95),
    Scenario("central","central",0,2035,1.0,1,1.0),
    Scenario("series_high","series",0,2032,0.94,1,1.0),
    Scenario("slow_authority_and_weather_demand","central",2,2044,1.18,0.62,0.87),
    Scenario("central_delayed_physical_automation","central",0,2044,1.04,1,1.0),
    Scenario("series_delayed_physical_automation","series",0,2043,1.04,1,1.0),
)


def read(filename,names,ratios=()):
    with (HERE/filename).open(newline="") as f:
        for row in DictReader(f):
            yield {k:v if k in names else float(v) if k in ratios else int(v) for k,v in row.items()}


def rollout(goal, first, year):
    if year < first or not goal:
        return 0
    duration = TARGET-first+1 if first <= TARGET else 4
    return min(goal,ceil(goal*(year-first+1)/duration))


def operator(x, c):
    y0 = x[f"{c.style}_first"] + c.approval_delay
    # Aircraft qualification is independent of shop robotics. New hub buildout
    # can still proceed conventionally at lower site throughput.
    first = y0
    count_goal = round(x[f"{c.style}_site_tgt"] * (0.7 if c.approval_delay else 1))
    target_per_site = x[f"{c.style}_paid"] * c.demand
    cumulative = peak = pv = wc = stock = 0
    for year in range(START,first+TERM):
        end = rollout(count_goal,first,year)
        capacity = 1 if x["offer"] in AIR and year < c.physical_robotics else 4
        added = max(0,min(end-stock,capacity))
        active_equiv = stock+added/2
        stock += added
        paid = round(active_equiv*target_per_site)
        market_fare = x["net_receipt_per_paid"]*c.net_fare_factor
        design = x["initial_development"]*c.cost_weight/(y0-START) if year < y0 else 0
        fixed = x["nonseasonal_overhead"]*c.cost_weight*(1 if active_equiv else 0.4)
        slot_and_workers = active_equiv*x["fixed_site_cost"]*c.cost_weight
        expense_unit = x["variable_cost_per_paid"]*c.cost_weight*(1-x["physically_automatable_fraction"] if year >= c.physical_robotics else 1)
        capex = added*x["capital_per_site"]*c.cost_weight
        expenses = fixed+capex+design+slot_and_workers+expense_unit*paid
        receipts = paid*market_fare
        old_wc,wc = wc, receipts*0.08
        cash = receipts-expenses-(wc-old_wc)
        cumulative += cash
        pv += cash/(1+DISCOUNT)**(year-START)
        peak=max(peak,-cumulative)
        yield {"offer":x["offer"],"case":c.case,"year":year,"commercial_year":max(0,year-first+1),
               "scheduled_first_possible_paid_year":first,"new_sites":added,"active_sites_end":stock,"aircraft_if_owned_end":stock*x["vehicles_per_site"],
               "paid_uphill_activities":paid,"receipts":round(receipts),"total_expense_before_working_capital":round(expenses),
               "capital_for_sites_and_owned_fleet":round(capex),"retained_site_staff_and_access_readiness":round(slot_and_workers),
               "development":round(design),"net_cash":round(cash),"end_of_year_peak_external_financing":round(peak),
               "least_direct_cost_recovery_fare_for_mature_site":round(expense_unit+x["fixed_site_cost"]*c.cost_weight/target_per_site,2) if target_per_site else "",
               "net_cash_npv_to_date_2027":round(pv)}


def supplier(x,c):
    first=x["first_year"]+c.approval_delay
    target=(x["series_us"] if c.style=="series" else x["central_us"]*(0.55 if c.style=="base" else 1))*c.demand
    goals=[round(target),round(target*1.23)]
    caps=[x["us_serviceable_accounts"],x["export_serviceable_accounts"]]
    peaks=pv=cash=wc=0
    stock=[0,0]
    for year in range(START,first+TERM):
        install=[0,0]
        equivalent=0
        upfront=x["design_and_qualification"]*c.cost_weight/(first-START) if year<first else 0
        overhead=x["annual_program_fixed"]*c.cost_weight*(0.39 if year<first else 1.026**(year-first))
        if year>=first:
            capacity=x["baseline_market_rate_workorders"]+(x["physically_automated_increment"] if year>=c.physical_robotics else 0)
            kept=[round(v*0.93) for v in stock]
            demand=[max(0,min(maximum,rollout(goal,first,year))-previous) for maximum,goal,previous in zip(caps,goals,kept)]
            if sum(demand)>capacity:
                install[0]=min(demand[0],round(capacity*demand[0]/sum(demand)))
                install[1]=min(demand[1],capacity-install[0])
            else:
                install=demand
            next_stock=[a+b for a,b in zip(kept,install)]
            equivalent=(sum(stock)+sum(next_stock))/2
            stock=next_stock
        revenue=(sum(install)*x["commission"]+equivalent*x["year_fee"])*c.net_fare_factor
        opex=(sum(install)*x["installation_cost"]*(0.85 if year>=c.physical_robotics else 1)
              +equivalent*x["variable_annual_cost"])*c.cost_weight+overhead+upfront
        old_wc,wc=wc,revenue*0.063
        period_cash=revenue-opex-(wc-old_wc)
        cash+=period_cash
        pv+=period_cash/(1+DISCOUNT)**(year-START)
        peaks=max(peaks,-cash)
        yield {"offer":x["offer"],"case":c.case,"year":year,"commercial_year":max(0,year-first+1),
               "u_s_paid_accounts_end":stock[0],"export_paid_accounts_end":stock[1],"new_integrations":sum(install),
               "receipts":round(revenue),"outlay":round(opex),"net_cash":round(period_cash),
               "end_of_year_peak_external_financing":round(peaks),"net_cash_npv_to_date_2027":round(pv)}


def summary(flow):
    bins=defaultdict(list)
    for r in flow:
        bins[r["offer"],r["case"]].append(r)
    for lines in bins.values():
        row=next(r for r in lines if r["year"]==TARGET)
        yield {**row,"ten_operating_year_npv_2027":lines[-1]["net_cash_npv_to_date_2027"],
               "ten_operating_year_peak_external_cash":lines[-1]["end_of_year_peak_external_financing"]}


def markets(offers,suppliers):
    for x in offers:
        u=x["annual_us_candidate_resorts"]
        global_count=u+x["annual_ex_us_candidate_resorts"]
        yield {"offer":x["offer"],"unit":x["unit"],"us_market_scope_count":u,"global_market_scope_count":global_count,
               "annual_gross_us_at_modeled_demand_or_fee":u*x["market_mature_paid_per_site"]*x["gross_ticket"],
               "annual_global_gross_at_modeled_demand_or_fee":global_count*x["market_mature_paid_per_site"]*x["gross_ticket"]}
    for x in suppliers:
        u=x["us_serviceable_accounts"]
        global_count=u+x["export_serviceable_accounts"]
        yield {"offer":x["offer"],"unit":x["unit"],"us_market_scope_count":u,"global_market_scope_count":global_count,
               "annual_gross_us_at_modeled_demand_or_fee":u*x["year_fee"],"annual_global_gross_at_modeled_demand_or_fee":global_count*x["year_fee"]}


def fleet_finance(national,offers):
    owner={r["offer"]:r for r in offers}
    for x in national:
        if x["case"]!="series_high" or x["operating_sensitivity"]!="base_operating_conditions":
            continue
        scope="four_seat_pilotless_approved_ski_ascent" if x["architecture"]=="pilotless_cabin" else "larger_cabin_pilotless_ski_ascent"
        aircraft_unit_cost=4200000 if scope=="four_seat_pilotless_approved_ski_ascent" else 6300000
        site=owner[scope]["capital_per_site"]-aircraft_unit_cost*x["owned_aircraft_per_site"]
        n=x["released_site_count_scenario"]
        yield {"series_offer":scope,"number_of_resorts":n,"owned_aircraft":x["total_owned_aircraft"],
               "siting_and_terminals_capital":site*n,"aircraft_procurement_capital":aircraft_unit_cost*x["total_owned_aircraft"],
               "sector_net_ticket_receipts_at_stated_price_before_passes":x["total_national_paid_uphill_legs"]*owner[scope]["net_receipt_per_paid"],
               "standalone_total_capital":site*n+aircraft_unit_cost*x["total_owned_aircraft"]}


def facility_funding(offers):
    for x in offers:
        if x["offer"] not in AIR:
            continue
        y=x["series_paid"]
        reference=next(c for c in SCENARIOS if c.case=="series_high")
        operating_unit=x["variable_cost_per_paid"]*(1-x["physically_automatable_fraction"])*reference.cost_weight
        for retained_pct in (1.0,0.65,0.35):
            cost=x["fixed_site_cost"]*reference.cost_weight*retained_pct+operating_unit*y
            revenue=y*x["net_receipt_per_paid"]
            board_capital=x["capital_per_site"]*reference.cost_weight
            yield {
                "offer":x["offer"],"share_of_direct_staff_and_site_cost_allocated_to_this_flight_route":retained_pct,
                "paid_activities_per_mature_site":y,"net_tickets":revenue,"direct_costs":round(cost),
                "available_before_any_aircraft_lease_or_capital_recovery":round(revenue-cost),
                "annualized_12_year_capital_at_9_pct_real":round(board_capital*0.09/(1-1.09**-12)),
                "direct_airport_and_ownership_capital_gap_at_9_pct_real":round(cost+board_capital*0.09/(1-1.09**-12)-revenue),
            }


def main():
    fleet=list(read("series_assumptions.csv",{"case","product"},{"booked_seat_fraction","dispatchability","weather_and_site_open_fraction"}))
    offers=list(read("operating_assumptions.csv",{"offer","unit"},{"physically_automatable_fraction"}))
    supplier_offers=list(read("suppliers.csv",{"offer","unit"}))
    national=list(e.scenario_capacity(fleet))
    operator_book=[r for x in offers for c in SCENARIOS for r in operator(x,c)]
    supplier_book=[r for x in supplier_offers for c in SCENARIOS for r in supplier(x,c)]
    projections={
        "source_probability":list(e.odds()),"fleets_pads_and_traffic":list(e.sizing()),"density_and_hover":list(e.density()),
        "series_and_central_winter_capacity":national,"series_standalone_procurement":list(fleet_finance(national,offers)),
        "resort_seasonal_lease_and_capital":list(facility_funding(offers)),
        "market_ceilings":list(markets(offers,supplier_offers)),"operator_cash":operator_book,"operator_summary":list(summary(operator_book)),
        "supplier_cash":supplier_book,"supplier_summary":list(summary(supplier_book)),
    }
    for caption,rows in projections.items():
        write_rows(HERE/"projections"/f"{caption}.csv",rows)


if __name__=="__main__":
    main()
