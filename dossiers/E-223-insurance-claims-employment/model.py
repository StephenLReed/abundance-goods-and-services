"""Replay claims jobs, separately paid service and matched transition economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.08,.17,.31,.49,.72,1,1.04,1.08,1.12,1.15)
from engineering import BASELINE, job_levels, sensitivity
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
    jobs,control,cause=job_levels(p["demand"],p["coverage"],p["efficiency"],p["oversight"],p["hrs_per_job"],p["scope_transfer"])
    observed=BASELINE-jobs
    causal_lower=cause*(1-p["attribution_lower_cut"]) if cause>=0 else cause
    employer_loss=(p["anchor_fte"]-p["retained_fte"])/p["anchor_fte"]
    national20=jobs<=BASELINE*.8
    return dict(case=p["case"],year=p["year"],scoped_jobs=round(jobs),demand_matched_no_automation_jobs=round(control),
                computed_automation_loss=round(cause),independently_attributable_lower_sensitivity=round(causal_lower),
                net_observed_job_loss=round(observed),occupation_scope_shift_units_excluded_from_credit=p["scope_transfer"],
                loss_threshold_20=national20,attributable_national_20=national20 and 2*causal_lower>=observed,
                anchor_employer_fractional_contraction=round(employer_loss,6),
                documented_anchor_employer_numeric=bool(p["anchor_fte"]>=250 and employer_loss>.2
                    and p["anchor_independently_attributed"] and p["quality_and_access"]),
                redesign_numeric=bool(jobs>BASELINE*.8 and p["redesign_insurers"]>=10 and p["redesign_premiums"]>=.15
                    and p["redesign_save"]>=.25 and p["redesign_human_contested"]>=.50 and p["quality_and_access"]))


def programmes(inputs):
    for p in inputs:
        prior_wc=0
        cash=npv=-p["initial_capital"]
        peak=-cash
        for i,scale in enumerate(RAMP,1):
            year=2027+i
            insurers=round(scale*p["original_insurer_units_audited_2033"])
            workers=round(scale*p["adjuster_workers_tracked_2033"])
            slots=round(scale*p["transition_slots_2033"])
            field=round(insurers*p["unit_field_cost"]*(.93 if year>=p["qualified_field_support"] else 1))
            records=workers*p["worker_annual_panel_cost"]
            transitions=slots*p["per_transition_cost"]
            program=round(p["annual_method_and_access"]*(.51+.49*scale))
            outlay=field+records+transitions+program
            funding=round(p["annual_public_cash_2033"]*(.06+.94*scale)+p["annual_nonprofit_and_carrier_cash_2033"]*scale)
            wc=round(outlay*.06)
            free=funding-outlay+prior_wc-wc
            cash+=free
            npv+=free/(1+RATE)**i
            peak=max(peak,-cash)
            prior_wc=wc
            yield dict(case=p["case"],year=year,operating_year=i,original_insurer_audits=insurers,
                       original_worker_panel_positions=workers,transition_places=slots,independent_field_cash=field,
                       worker_records_cash=records,transition_outlay=transitions,methods_and_support=program,
                       budget=outlay,funding=funding,working_cash=wc,net=free,npv=round(npv),peak_capital=peak)


def forecast():
    rows=(("limited",2033,.4881870,.1715603,.0510880,.1422531,.7763674,.5558355,.9194689),
          ("limited",2036,.4632022,.1991016,.1061524,.1730268,.8446071,.5342559,.9029811),
          ("central",2033,.6174584,.2589209,.0887747,.2303002,.8180243,.5223124,.8787572),
          ("central",2036,.5922553,.3111385,.1868903,.2883234,.8736929,.4802481,.8527290),
          ("strong_diffusion",2033,.7546317,.4010347,.1708396,.3743452,.8643922,.4414917,.8217329),
          ("strong_diffusion",2036,.7312860,.4883928,.3294384,.4712032,.9053806,.3697769,.7849821))
    for name,year,ten,twenty,thirty,cause,employer,redesign,retention in rows:
        yield dict(case=name,year=year,loss_10pct=ten,loss_20pct=twenty,loss_30pct=thirty,automation_20pct=cause,
                   employer_contraction=employer,human_redesign=redesign,mean_job_retention=retention)


def main():
    sales=list(commercial(load("offers.csv")))
    programme=list(programmes(load("programmes.csv")))
    results=dict(national_and_employer=[evaluate(x) for x in load("cases.csv")],programme_cash=programme,
                 programme_2033=[r for r in programme if r["year"]==2033],
                 programme_year_10=[r for r in programme if r["operating_year"]==YEARS],
                 commercial_cash=sales,commercial_2036=[r for r in sales if r["calendar_year"]==TARGET],
                 commercial_year_10=[r for r in sales if r["operating_year"]==YEARS],
                 markets=list(markets(load("offers.csv"))),labor_sensitivity=list(sensitivity()),
                 approved_forecast=list(forecast()))
    for file,rows in results.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
