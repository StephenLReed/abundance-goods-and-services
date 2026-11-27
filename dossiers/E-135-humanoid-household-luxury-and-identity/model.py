"""Replay actual rare-luxury design scope and supplier purchase or lease cash."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import household_diffusion, appliance_price
SCENARIOS=(("base","base",.16,.94,1.09,1,False),("central","central",.115,1,1,1,False),
           ("adjacent_high","high",.095,1,.96,1,False),("slow_sales","central",.155,.94,1.10,.68,False),
           ("central_staffed","central",.115,1,1.05,1,True))


def value(key,raw):
    if key in {"case","offer"}:
        return raw
    if "|" in raw:
        return list(map(int,raw.split("|")))
    return float(raw) if "." in raw else int(raw)


def load(filename):
    with (HERE/filename).open(newline="") as file:
        return [{k:value(k,v) for k,v in row.items()} for row in DictReader(file)]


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


def markets(offers):
    for p in offers:
        us,ex,price=p["us_buyers"],p["export_buyers"],p["annual_us_fee"]
        yield dict(offer=p["offer"],assumed_us_buyers=us,assumed_global_buyers=us+ex,annual_us_TAM=us*price,
                   annual_global_TAM=round((us+ex*p["export_price_fraction"])*price))


def adoption(inputs):
    for p in inputs:
        for year,scale in enumerate(RAMP,2028):
            homes=round(p["us_paid_active_humanoid_homes_2036"]*scale)
            share=homes/p["us_occupied_households"]
            upper=share*p["upper_prevalence_multiple"]
            lower=share*p["lower_prevalence_multiple"]
            favorable_income=p["top_decile_observed_among_reported"]*(1-p["missing_income_share"])
            market=homes>=1000 and p["independent_suppliers_2036"]>=2
            rare=market and upper<.01
            luxe=rare and favorable_income>=.50
            livery=luxe and p["livery_share"]>=.10 and p["participating_livery_suppliers"]>=2
            visual=(min(p["visual_robot_lowest_recognition"],p["visual_human_lowest_recognition"])>=.90
                    and p["visual_added_recognition_10m"]>=.10)
            marker=luxe and p["shared_marker_covered_active_share"]>.50 and p["shared_marker_suppliers"]>=2 and visual
            yield dict(case=p["case"],calendar_year=year,active_paid_us_homes=homes,planning_active_share=round(share,8),
                       illustrative_prevalence_upper=round(upper,8),illustrative_prevalence_lower=round(lower,8),
                       top_decile_with_all_missing_adverse=round(favorable_income,6),rare_numeric=rare,broad_numeric=market and lower>=.01,
                       rare_luxury_numeric=luxe,premium_numeric=rare and p["premium_minimum_outlay_household_share"]>.50,
                       livery_numeric=livery,marker_numeric=marker,
                       livery_exact_numeric=livery and marker and p["minimum_exact_across_two_suppliers"]>=.90)


def physical(products):
    for p in products:
        for label,trajectory,churn,price_mul,unit_mul,sales_mul,physical_ready in (
            ("base","base",.18,.97,1.10,1,2040),("central","central",.12,1,1,1,2035),
            ("depicted_high_supplier","high",.085,1,.96,1,2033),("central_slow_sales","central",.18,.94,1.1,.66,2040),
            ("central_staffed","central",.12,1,1.05,.85,2040)
        ):
            previous_us=previous_ex=previous_wc=0
            cash=-p["initial_investment"]*unit_mul
            npv=cash
            peak=-cash
            for i,scheduled in enumerate(p[trajectory],1):
                y=p["opening"]+i-1
                drop_us,drop_ex=round(previous_us*churn),round(previous_ex*churn)
                retained_us,retained_ex=previous_us-drop_us,previous_ex-drop_ex
                new_us=min(round(scheduled*sales_mul),p["us_sam"]-retained_us)
                new_ex=min(round(scheduled*sales_mul*p["export_ratio"]),p["export_sam"]-retained_ex) if i>=p["export_launch_year"] else 0
                end_us,end_ex=retained_us+new_us,retained_ex+new_ex
                total_new=new_us+new_ex
                active_years=(previous_us+end_us+previous_ex+end_ex)/2
                service_fx=p["export_price_fraction"]
                upfront=(new_us+new_ex*service_fx)*p["upfront_sale_us"]*price_mul
                service=((previous_us+end_us)+(previous_ex+end_ex)*service_fx)/2*p["annual_us_service"]*price_mul
                repurposed=min(total_new,round((drop_us+drop_ex)*.51)) if p["leased"] else 0
                hardware=(total_new-repurposed*.78)*p["upfront_landed_cost"]*unit_mul
                if y>=physical_ready:
                    hardware*=1-.30*p["qualified_automated_physical_cost_share"]
                support=active_years*p["annual_service_cost"]*unit_mul
                field=total_new*p["first_year_field_and_acquisition_per_net_home"]*unit_mul
                capex=total_new*p["capex_per_new_unit"]
                fixed=p["year_one_fixed_cost"]*unit_mul*1.025**(i-1)
                wc=.085*(upfront+service)
                free=upfront+service-hardware-support-field-capex-fixed-(wc-previous_wc)
                cash+=free
                npv+=free/(1+RATE)**i
                peak=max(peak,-cash)
                previous_us,previous_ex,previous_wc=end_us,end_ex,wc
                yield dict(offer=p["offer"],case=label,calendar_year=y,operating_year=i,us_active_end=end_us,
                           export_active_end=end_ex,new_paid_us=new_us,new_paid_export=new_ex,refurbished_lease_returns=repurposed,
                           upfront_receipts=round(upfront),service_receipts=round(service),total_revenue=round(upfront+service),
                           landed_new_and_refurbished=round(hardware),field_and_acquisition=round(field),direct_service=round(support),
                           fixed_expense=round(fixed),supporting_capital=round(capex),working_cash=round(wc),free_cash=round(free),
                           running_cash=round(cash),peak_funding=round(peak),npv=round(npv))


def physical_market(products):
    for p in products:
        us,ex=p["us_sam"],p["export_sam"]
        price=p["upfront_sale_us"]+p["annual_us_service"]
        yield dict(offer=p["offer"],eligible_us_homes_assumption=us,eligible_world_homes_assumption=us+ex,
                   illustrative_first_year_outlay_us=price,us_offer_cohort_first_year_tam=us*price,
                   global_offer_cohort_first_year_tam=round((us+ex*p["export_price_fraction"])*price))


def forecast():
    rows=(("constrained",.42,.378,.27216,.31374,.05988,.04355,.01078,.00086,.02604,.1577),
          ("central",.72,.504,.2772,.33768,.08039,.09148,.02814,.00535,.16632,.14672),
          ("fast",.94,.4042,.1536,.19402,.06297,.08909,.03904,.01445,.48758,.05741))
    for name,market,rare,luxury,premium,livery,shared,both,exact,broad,brand in rows:
        yield dict(case=name,market=market,rare=rare,rare_luxury=luxury,rare_premium=premium,livery=livery,common=shared,
                   livery_and_common=both,exact=exact,broad=broad,brand_ordered=brand)


def main():
    offers,products=load("offers.csv"),load("products.csv")
    adj=list(commercial(offers))
    direct=list(physical(products))
    scopes=list(adoption(load("horizon.csv")))
    outputs=dict(adoption=scopes,adoption_2036=[r for r in scopes if r["calendar_year"]==TARGET],
                 product_cash=direct,product_2036=[r for r in direct if r["calendar_year"]==TARGET],
                 product_year_10=[r for r in direct if r["operating_year"]==YEARS],product_markets=list(physical_market(products)),
                 adjacent_cash=adj,adjacent_2036=[r for r in adj if r["calendar_year"]==TARGET],
                 adjacent_year_10=[r for r in adj if r["operating_year"]==YEARS],adjacent_markets=list(markets(offers)),
                 household_diffusion=list(household_diffusion()),appliance_price=list(appliance_price()),approved_forecast=list(forecast()))
    for file,rows in outputs.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
