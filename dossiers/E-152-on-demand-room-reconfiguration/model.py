"""Replay installed room kits, separately certified transitions and partner accounts."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import zones, capacity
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
            homes=round(scale*p["us_paid_transformation_homes_2036"])
            tri=round(scale*p["three_mode_paid_candidate_homes"])
            sampled=round(scale*p["independent_scope_repeated_homes"])
            qualified=sampled>=2 and bool(p["verified_egress_and_safety_clear"])
            three=qualified and p["lowest_three_mode_first_pass"]>=.85
            two=qualified and p["lowest_two_mode_pass"]>=.85
            yield dict(case=p["case"],calendar_year=year,active_us_applicable_homes=homes,
                       homes_paying_for_three_mode_intent=tri,original_protocol_homes=sampled,
                       minimum_three_mode_first_pass=p["lowest_three_mode_first_pass"],
                       two_numeric=two,three_numeric=three,
                       unstaged_numeric=three and p["lowest_unstaged_first_pass"]>=.85,
                       adult_present_numeric=three and p["lowest_approved_adult_present_pass"]>=.85,
                       ordinary_mobile_numeric=three and p["lowest_ordinary_mobile_pass"]>=.85
                         and round(scale*p["ordinary_mobile_homes"])>=1)


def forecast():
    rows=(("constrained",.11723,.69986,.02814,.03048,.00938,.73270,.07504),
          ("central",.33306,.90663,.12323,.15321,.06328,.60692,.03782),
          ("fast_transfer",.65074,.97904,.41647,.46853,.27331,.33180,.01380))
    for name,three,two,unstaged,adult,mobile,manual,separated in rows:
        yield dict(case=name,three_physical=three,two_physical=two,no_advance_clearing=unstaged,adult_occupied=adult,
                   ordinary_mobile=mobile,ordered_manual=manual,ordered_separated=separated)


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
                space_layout=list(zones()),time_and_cost=list(capacity()),approved_forecast=list(forecast()))
    for file,rows in output.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
