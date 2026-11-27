"""Project attributed site contracts and distinct wider goods and services."""

from csv import DictReader
from pathlib import Path
import sys

import engineering

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

YEAR_ZERO, OPENING, TARGET, YEARS, RATE = 2027, 2029, 2036, 10, .12
STANDARD=(.09,.14,.22,.33,.45,.64,.84,1,1.05,1.10)
HIGH=(.04,.10,.17,.27,.42,.67,1,1,1.06,1.13)
SCENARIOS=(("base","base",.16,.94,1.09,1,False),("central","central",.115,1,1,1,False),
           ("adjacent_high","high",.095,1,.96,1,False),("slow_sales","central",.155,.94,1.10,.68,False),
           ("central_staffed","central",.115,1,1.05,1,True))


def value(k,v):
    if k in {"case","market","plant","offer"}:
        return v
    if "|" in v:
        return list(map(int,v.split("|")))
    return float(v) if "." in v else int(v)


def load(filename):
    with (HERE/filename).open(newline="") as f:
        return [{k:value(k,v) for k,v in r.items()} for r in DictReader(f)]


def project(plants):
    for p in plants:
        cap=p["capital_per_site"]
        real_cost=p["plant_annual_cost"]
        hours=p["elapse_original_hours"]
        interruption_per_hour=5
        active_interruption=hours*(1-p["concurrent_service_fraction"])*interruption_per_hour
        passive_interruption=hours*(1-(p["concurrent_service_fraction"] if p["plant"]=="passive" else .94))*interruption_per_hour
        life=engineering.lifecycle(cap,real_cost+active_interruption,p["renewal_cost"],p["active_residual"])
        passive=engineering.lifecycle(p["passive_capital"],p["passive_annual_cost"]+passive_interruption,
                                      p["passive_renewal_cost"],p["passive_residual"])
        ratio=life/passive
        cumulative=pv=peak=last=last_wc=0
        ramp=HIGH if p["case"].startswith(("high","depicted")) else STANDARD
        for year in range(YEAR_ZERO,OPENING+YEARS):
            age=max(0,year-OPENING+1)
            sites=round(p["target_sites"]*ramp[age-1]) if age else 0
            design=round(p["initial_design"]/(OPENING-YEAR_ZERO)) if not age else 0
            capex=round((max(0,sites-last)+last*.035)*cap*(.92 if year>=p["automatable_after"] else 1))
            contracts=sites*p["municipal_ready_fee"]
            cofund=sites*p["cofund_per_site"]
            opex=round(sites*real_cost*(.91 if year>=p["automatable_after"] else 1))
            assurance=round(p["initial_design"]*.24*(.4+.6*sites/p["target_sites"])) if age else 0
            site_electric_kwh=round(sites*22.5*p["elapse_original_hours"]*p["concurrent_service_fraction"]/p["seasonal_ratio"]) if p["seasonal_ratio"] else 0
            outlay=design+capex+opex+assurance
            revenue=contracts+cofund
            wc=round(revenue*p["working_capital"])
            free=revenue-outlay-(wc-last_wc)
            cumulative+=free
            pv+=free/(1+RATE)**(year-YEAR_ZERO)
            peak=max(peak,-cumulative)
            last,last_wc=sites,wc
            thermal=(sites>=3 and p["incremental_mist_pass"] and p["estimated_surface_gain_c"]>=4
                     and p["estimated_pedestrian_mrt_gain_c"]>=1 and p["tail_utci_upper_c"]<=.5)
            metered=bool(thermal and p["trial_heat_lower_kwh"]>0)
            recurring=metered and p["concurrent_service_fraction"]>=.8
            yield dict(case=p["case"],market=p["market"],plant=p["plant"],year=year,operating_year=age,
                       site_contracts=sites,weather_eligible_hours=sites*p["elapse_original_hours"],
                       concurrent_open_fraction_assumption=p["concurrent_service_fraction"],
                       three_component_planning_floor=bool(thermal),metered_active_planning_floor=metered,
                       recurring_numeric_floor=recurring,attendance_numeric_floor=bool(recurring and p["parent_observed_use_pass"]),
                       strict_numeric_floor=recurring and p["seasonal_ratio"]>=3 and p["adjacent_utci_upper_c"]<=.5 and ratio<=1.5,
                       public_venue_annual_fee=contracts,third_party_funding=cofund,total_receipts=revenue,
                       prequalification=design,capital_cost=capex,maintenance_and_energy=opex,quality_assurance=assurance,total_outlay=outlay,
                       working_cash=wc,free_cash=free,cumulative_cash=cumulative,real_discounted_cash=round(pv),peak_funding=peak,
                       imputed_annual_site_interruption_cost=round(active_interruption,2),
                       imputed_annual_passive_interruption_cost=round(passive_interruption,2),
                       site_lifecycle_cost=round(life),matched_passive_lifecycle_cost=round(passive),active_to_passive_cost_ratio=round(ratio,4),
                       projected_electric_kwh_for_parameterized_pavement=site_electric_kwh)


def combined(ledger):
    for case in dict.fromkeys(r["case"] for r in ledger):
        for year in range(YEAR_ZERO,OPENING+YEARS):
            rows=[r for r in ledger if r["case"]==case and r["year"]==year]
            common=("site_contracts","total_receipts","total_outlay","free_cash","real_discounted_cash","peak_funding")
            floor=("metered_active_planning_floor","recurring_numeric_floor","attendance_numeric_floor","strict_numeric_floor")
            yield dict(case=case,year=year,**{k:sum(r[k] for r in rows) for k in common},
                       **{k:all(r[k] for r in rows) for k in floor})


def commercial(offers):
    for p in offers:
        term=dict(first_year=p["opening"],operating_years=YEARS,discount_rate=RATE,working_capital_fraction_of_revenue=.08)
        for label,path,churn,price,cost,conversion,late in SCENARIOS:
            offer={**p,"central_us_new":p[path],"us_sam":p["us_buyers"],"export_sam":p["export_buyers"],
                   "fixed_opex_annual_growth":.025}
            case=dict(churn=churn,price_multiplier=price,cost_multiplier=cost,new_account_multiplier=conversion)
            us,ex=plan_account_sales(offer,case,YEARS)
            if late:
                share=1-p["robot_dependent_new_account_fraction"]
                for i in range(max(0,2033-p["opening"]),YEARS):
                    us[i],ex[i]=round(us[i]*share),round(ex[i]*share)
            for row in simulate(term,offer,case,us,ex):
                yield dict(offer=p["offer"],case=label,**row)


def market(offers):
    for tag,us,ex,fee,fx in (
        ("direct_active_pavement",2250,6050,18700,.81),
        ("direct_site_passive_maintained_surface",15300,41200,6100,.81),
        *((p["offer"],p["us_buyers"],p["export_buyers"],p["annual_us_fee"],p["export_price_fraction"]) for p in offers),
    ):
        yield dict(offer=tag,assumed_us_independent_buyers=us,assumed_global_buyers=us+ex,
                   annual_us_TAM=us*fee,annual_world_TAM=round((us+ex*fx)*fee))


def forecast():
    for case,parent,active,duty,use,strict,passive in (
        ("low",.18164,.058,.0354,.0158,.015,.1102),
        ("central",.43987,.2235,.1688,.1049,.1007,.2337),
        ("high",.75603,.5225,.4577,.3768,.343,.2766),
    ):
        yield dict(case=case,parent_e211_three_components=parent,metered_active=active,recurring_active=duty,
                   same_site_attendance=use,strict_plant=strict,passive_ordered=passive)


def main():
    offers=load("offers.csv")
    ledger=list(project(load("plants.csv")))
    national=list(commercial(offers))
    paired=list(combined(ledger))
    outputs=dict(operations=ledger,two_market_finance=paired,
                 finance_2036=[r for r in paired if r["year"]==TARGET],
                 climate_2036=[r for r in ledger if r["year"]==TARGET],
                 finance_year_10=[r for r in paired if r["year"]==OPENING+YEARS-1],
                 adjacent_sales=national,adjacent_2036=[r for r in national if r["calendar_year"]==TARGET],
                 adjacent_year_10=[r for r in national if r["operating_year"]==YEARS],
                 market=list(market(offers)),engineering_grid=list(engineering.sizes()),approved_forecast=list(forecast()))
    for file,rows in outputs.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
