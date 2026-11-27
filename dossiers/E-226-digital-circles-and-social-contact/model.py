"""Replay allocated social-contact delivery, independently scoped effects and financing."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.06,.12,.20,.34,.47,.64,.79,.91,1,1.08)
from engineering import contact_supply, group_sizes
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


def evaluate(p):
    gain=p["opportunities_per_participating_week"]*p["participation"]*p["delivery"]*p["completion"]*p["incrementality"]
    original_loss=p["loss_per_adultweek"]
    lower=gain/original_loss-p["recovery_ci_deduction"]
    weak=gain*p["weak_tie_gain_share"]
    scope=(p["original_adults_in_independent_endpoint"]>=10000 and p["smallest_catchment_original_adults"]>=2000
           and p["catchments"]>=2 and p["least_effective_clusters_per_arm"]>=20
           and p["one_noncore"] and p["verified_original_shift_and_optin"] and p["lowest_two_lane_visit_loss"]>=.25)
    full=scope and lower>=.75 and p["loneliness_ci_upper_sd"]<.20
    return dict(case=p["case"],study_numeric=bool(scope),original_endpoint_adults=p["original_adults_in_independent_endpoint"],
                contacts_gained_per_eligible_adult_week=round(gain,6),original_positive_loss=original_loss,
                conservative_recovery_sensitivity=round(lower,6),loneliness_worsening_upper_sensitivity=p["loneliness_ci_upper_sd"],
                functional_numeric=bool(full),weak_gains_per_eligible_adult_week=round(weak,6),
                weak_tie_numeric=bool(full and p["weak_tie_gain_share"]>=.4 and weak>=.5*p["weak_loss"]),
                natural_disruption_numeric=bool(full and p["natural_differential"]),
                rare_frequent_loneliness_numeric=bool(full and p["natural_differential"] and p["representative_frequent_loneliness_upper"]<.05),
                ordered_ordinary_numeric=bool(scope and not full and p["ordinary_comparator_numeric"]))


def programme(inputs):
    for p in inputs:
        prev_wc=0
        cash=npv=-p["initial_capital"]
        peak=-cash
        for i,scale in enumerate(RAMP,1):
            year=2027+i
            offered=round(scale*p["annual_adults_offered_2036"])
            study=round(scale*p["original_adults_in_independent_endpoint"])
            staff=round(offered/1000*p["field_staff_hours_per_1000"])
            field=round(staff*p["loaded_staff_hour"]*(.94 if year>=p["robotics_qualified_year"] else 1))
            sites=offered*p["host_and_travel_per_offered_adult"]
            evidence=study*p["independent_outcomes_per_study_adult"]
            platform=round(p["annual_platform"]*(.55+.45*scale))
            spend=field+sites+evidence+platform
            public=round(p["annual_public"]*min(1,.05+.95*scale))
            civic=round(p["annual_civic"]*min(1,.025+.975*scale))
            operators=round(p["annual_operator"]*min(1,scale))
            funding=public+civic+operators
            wc=round(spend*.065)
            free=funding-spend+prev_wc-wc
            cash+=free
            npv+=free/(1+RATE)**i
            peak=max(peak,-cash)
            prev_wc=wc
            yield dict(case=p["case"],year=year,operating_year=i,adult_offered=offered,endpoint_enrolments=study,
                       funded_field_hours=staff,field_staff_cash=field,host_venue_travel=sites,
                       independent_evidence=evidence,secure_platform=platform,total_outlay=spend,
                       public_cash=public,civic_cash=civic,operator_cash=operators,total_funding=funding,
                       working_cash=wc,net_cash=free,accumulated_cash=cash,npv=round(npv),peak_funding=peak)


def forecast():
    rows=(("constrained",.57,.2665812,.1389534,.0912303,.0313498,.0348556,.0010748,.2345972),
          ("central",.76,.5182072,.3550014,.2665722,.1186795,.1412977,.0066768,.3355309),
          ("strong_participation",.89,.7793982,.6553161,.5776677,.3721869,.4029019,.0324687,.2779757))
    for name,transition,operational,recovery,functional,weak,gap,rare,ordinary in rows:
        yield dict(case=name,eligible_transition=transition,operational=operational,contact_recovery=recovery,
                   functional=functional,weak_tie=weak,natural_access_loss=gap,member_rare_loneliness=rare,ordinary_ordered=ordinary)


def main():
    offers=load("offers.csv")
    cases=load("cases.csv")
    sales=list(commercial(offers))
    funded=list(programme(cases))
    outputs=dict(approximate_effects=[evaluate(p) for p in cases],programme_cash=funded,
                 programme_2036=[r for r in funded if r["year"]==TARGET],
                 programme_year_10=[r for r in funded if r["operating_year"]==YEARS],commercial_cash=sales,
                 commercial_2036=[r for r in sales if r["calendar_year"]==TARGET],
                 commercial_year_10=[r for r in sales if r["operating_year"]==YEARS],markets=list(markets(offers)),
                 contact_throughput=list(contact_supply()),group_size=list(group_sizes()),approved_forecast=list(forecast()))
    for file,rows in outputs.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
