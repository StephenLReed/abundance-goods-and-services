"""Project independently operated lodging service and paid partner economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import readiness, jointly_ready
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


def coverage(inputs):
    for p in inputs:
        for y,ramp in enumerate(RAMP,2028):
            properties=round(ramp*p["operating_properties"])
            stays=round(ramp*p["us_prepared_eligible_stays"])
            q2=round(ramp*p["portable_guest_both_q2"])
            q4=round(ramp*p["portable_guest_both_q4"])
            phys=properties>=4 and p["lower_property_physical_first_pass"]>=.90
            automatic=phys and p["lowest_automatic_property_first_pass"]>=.90
            portable=phys and min(q2,q4)>=1000 and round(ramp*p["lower_original_transfer_direction_count"])>=100 and p["lowest_profile_property_first_pass"]>=.90
            private=portable and p["lifecycle_challenge_capacity"]>=200 and bool(p["verification_no_material_lifecycle_failure_assumed"])
            furniture=private and p["furniture_pass_original_property"]>=.90
            yield dict(case=p["case"],year=y,paid_prepared_stays_annual=stays,independent_property_slots=properties,
                       physically_automatic_original_eligible_stays=round(stays*p["automatic_share_of_original_eligible"]),
                       minimum_property_setup_rate=p["lower_property_physical_first_pass"],
                       paired_distinct_portable_q2=q2,paired_distinct_portable_q4=q4,
                       lifecycle_challenge_capacity_per_operator_quarter=p["lifecycle_challenge_capacity"],
                       broad_numeric=phys,automatic_numeric=automatic,portable_numeric=portable,forgetting_numeric=private,
                       independent_two_zone_furniture_numeric=furniture,
                       opposing_contact_end_numeric=furniture and p["opposing_contact_end_original_property"]>=.90,
                       rental_numeric=private and bool(p["rentals_verify_exact_scope"]))


def forecast():
    rows=(("restricted",.63640,.20249,.11008,.03426,.00387,.00116,.01439,.52988,.34906),
          ("central",.912,.60922,.41587,.28214,.08123,.04305,.19185,.59837,.08624),
          ("fast_transfer",.98579,.91231,.78903,.71892,.43209,.33703,.63265,.26153,.01407))
    for name,broad,automatic,portable,private,furniture,thermal,rental,managed,after in rows:
        yield dict(case=name,physical=broad,automatic=automatic,portable=portable,verified_forgetting=private,
                   furniture=furniture,opposing_contact_end=thermal,rentals=rental,ordered_managed=managed,ordered_after_entry=after)


def main():
    offers=load("offers.csv")
    sales=list(commercial(offers))
    network=list(coverage(load("horizon.csv")))
    outputs=dict(operations=network,operations_2036=[r for r in network if r["year"]==TARGET],
                 sales_cash=sales,sales_2036=[r for r in sales if r["calendar_year"]==TARGET],
                 sales_year_10=[r for r in sales if r["operating_year"]==YEARS],markets=list(markets(offers)),
                 thermal_room=list(readiness()),joint_readiness=list(jointly_ready()),approved_forecast=list(forecast()))
    for file,rows in outputs.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
