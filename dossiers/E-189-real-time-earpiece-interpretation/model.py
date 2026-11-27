"""Evaluate user activation, acoustic scope and independent interpretations economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import timing, reliability, duty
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
            for quarter,quarter_rate in ((2,p["q2_activity_fraction"]),(4,1)):
                paid=round(scale*quarter_rate*p["us_paid_active_adults_q4"])
                quiet_active=round(paid*p["quiet_service_repeated_scoped_fraction"])
                robust_active=round(paid*p["robust_service_repeated_scoped_fraction"])
                quiet=(quiet_active>=1000 and p["independent_paid_providers"]>=2
                       and p["quiet_original_delivery_rate"]>=.90 and p["lowest_quiet_fact_rate"]>=.95
                       and p["quiet_p90_s"]<=3 and p["uncorrected_consequential_share"]<=.01)
                robust=(quiet and robust_active>=1000 and p["robust_original_delivery_rate"]>=.90
                        and min(p["lowest_robust_fact_rate"],p["overlap_attribution_rate"])>=.95
                        and p["robust_p90_s"]<=4 and bool(p["authentic_varieties_retained"]))
                wide=robust and p["wide_audited_pairs"]>=8 and p["lowest_low_resource_fact_rate"]>=.95
                offline=wide and p["offline_private_leakage_unidentified_share"]>=.90 and bool(p["private_no_export_test_pass"])
                reach=robust_active*.96/p["us_adult_civilian_2036"]
                yield dict(case=p["case"],year=year,quarter=quarter,paid_active_adults=paid,
                           quiet_repeat_eligible_users=quiet_active,robust_repeat_eligible_users=robust_active,
                           illustrative_adult_repeat_share_haircut=round(reach,7),quiet_numeric=quiet,robust_numeric=robust,
                           wider_pairs_numeric=wide,private_offline_numeric=offline,reach_numeric=robust and reach>=.01)


def forecast():
    rows=(("restricted",.70950,.23298,.25988,.05735,.00479,.02796,.721,.04004),
          ("central",.9569,.67835,.73124,.41133,.11547,.28491,.31522,.00605),
          ("fast_transfer",.99692,.93649,.95937,.82216,.51749,.71173,.06319,.00031))
    for name,quiet,robust,both,wide,offline,reach,phone,human in rows:
        yield dict(case=name,quiet=quiet,robust=robust,quiet_both_earpieces=both,wide=wide,offline_both_earpieces=offline,
                   robust_adult_reach_1pct=reach,ordered_phone=phone,ordered_human=human)


def main():
    offers=load("offers.csv")
    sales=list(commercial(offers))
    scopes=list(adoption(load("horizon.csv")))
    outputs=dict(adoption=scopes,adoption_2036=[r for r in scopes if r["year"]==TARGET],sales_cash=sales,
                 sales_2036=[r for r in sales if r["calendar_year"]==TARGET],
                 sales_year_10=[r for r in sales if r["operating_year"]==YEARS],markets=list(markets(offers)),
                 timing=list(timing()),all_anchor_fidelity=list(reliability()),battery_duty=list(duty()),
                 approved_forecast=list(forecast()))
    for file,rows in outputs.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
