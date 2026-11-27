"""Replay paid home contact equipment, adjacent offers and original clinical gates."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import assurance, cost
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
                hardware=total_new*p["upfront_landed_cost"]*unit_mul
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
                           export_active_end=end_ex,new_paid_us=new_us,new_paid_export=new_ex,
                           upfront_receipts=round(upfront),service_receipts=round(service),total_revenue=round(upfront+service),
                           landed_equipment=round(hardware),field_and_acquisition=round(field),direct_service=round(support),
                           fixed_expense=round(fixed),supporting_capital=round(capex),working_cash=round(wc),free_cash=round(free),
                           running_cash=round(cash),peak_funding=round(peak),npv=round(npv))


def physical_market(products):
    for p in products:
        us,ex=p["us_sam"],p["export_sam"]
        price=p["upfront_sale_us"]+p["annual_us_service"]
        yield dict(offer=p["offer"],eligible_us_homes_assumption=us,eligible_world_homes_assumption=us+ex,
                   illustrative_first_year_outlay_us=price,us_offer_cohort_first_year_tam=us*price,
                   global_offer_cohort_first_year_tam=round((us+ex*p["export_price_fraction"])*price))


def adoption(inputs):
    for p in inputs:
        for year,scale in enumerate(RAMP,2028):
            homes=round(scale*p["homes_passing_original_scope"])
            approved=round(scale*p["clinically_authorized_homes"])
            without_live=round(scale*p["approved_no_live_homes"])
            core=homes>=2 and bool(p["commissioned_scope_verified"]) and p["minimum_original_rail_acceptance"]>=.85
            clinical=core and approved>=2 and bool(p["validated_professional_functional_outcomes"]) and p["clinical_first_accepted"]>=.85
            yield dict(case=p["case"],calendar_year=year,
                       paid_rail_enabled_homes=round(scale*p["us_paid_rail_enabled_q4_2036"]),
                       dedicated_and_staffed_homes=round(scale*p["us_dedicated_and_staff_supported_homes_2036"]),
                       audited_original_homes=homes,minimum_original_acceptance=p["minimum_original_rail_acceptance"],
                       authorized_clinical_sites=approved,authorized_no_live_sites=without_live,
                       conditional_core=core,conditional_dual=core and p["minimum_dual_per_mode_first_acceptance"]>=.85,
                       conditional_clinical=clinical,
                       conditional_no_live=clinical and without_live>=2 and p["no_live_first_accepted"]>=.85,
                       conditional_relief=core and bool(p["matched_validated_relief"]),
                       posture_numeric_assuming_two_qualified_sites=p["posture_positive_timely"]>=.85 and p["posture_negative_cuefree"]>=.90)


def forecast():
    rows=(("constrained",.05930,.01779,.00652,.00111,.01423,.77137,.12869,.660),
          ("central",.24588,.11802,.06639,.02324,.10819,.69379,.05249,.810),
          ("fast_transfer",.54445,.40289,.26678,.16540,.38656,.43733,.01713,.930))
    for name,core,dual,clinical,no_live,relief,dedicated,staffed,posture in rows:
        yield dict(case=name,rail_wellness=core,dual_modes=dual,clinical=clinical,no_live=no_live,
                   relief=relief,ordered_fixed=dedicated,ordered_staffed=staffed,posture_cue=posture)


def main():
    products=load("products.csv")
    offers=load("offers.csv")
    sold=list(physical(products))
    sales=list(commercial(offers))
    scopes=list(adoption(load("cases.csv")))
    output=dict(adoption=scopes,adoption_2036=[x for x in scopes if x["calendar_year"]==TARGET],
                product_cash=sold,product_2036=[x for x in sold if x["calendar_year"]==TARGET],
                product_year_10=[x for x in sold if x["operating_year"]==YEARS],products_market=list(physical_market(products)),
                commercial_cash=sales,commercial_2036=[x for x in sales if x["calendar_year"]==TARGET],
                commercial_year_10=[x for x in sales if x["operating_year"]==YEARS],market_assurance=list(markets(offers)),
                session_cost=list(cost()),first_acceptance_and_risk=list(assurance()),approved_forecast=list(forecast()))
    for file,rows in output.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
