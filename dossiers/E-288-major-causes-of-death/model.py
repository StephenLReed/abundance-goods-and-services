"""Replay fixed-cause mortality targets, public resources and service contracts."""

from csv import DictReader
from pathlib import Path
import sys


HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
from acceptance import BASE, CODES, Release, evaluate
SCENARIOS=(("base","base",.16,.94,1.09,1,False),("central","central",.115,1,1,1,False),
           ("depicted_high","high",.095,1,.96,1,False),("slow_sales","central",.155,.94,1.10,.68,False),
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


def predicted(p,year,variant="case"):
    elapsed=year-2023.5
    secular_names=("heart","cancer","injury","stroke")
    reductions={k:p["annual_"+k] for k in secular_names}
    if variant=="cardiovascular_increment_fails":
        reductions["heart"]=.017
    if variant=="injury_gain_halves":
        reductions["injury"]=reductions["injury"]/2
    if variant=="stroke_gain_halves":
        reductions["stroke"]=reductions["stroke"]/2
    output={k:BASE[k]*(1-reductions[k])**elapsed for k in secular_names}
    residual=BASE["all_cause"]-sum(BASE[k] for k in secular_names)
    other_change=p["annual_other"] if variant!="other_rates_increase" else -.02
    output["all_cause"]=sum(output.values())+residual*(1-other_change)**elapsed
    return output


def proof(p,variant="case",verified=True):
    # Synthetic forecasts scored as if they were an equivalent audited national release.
    releases=tuple(Release(year,predicted(p,year,variant),verified,True,CODES,True,True) for year in (2035,2036))
    return dict(case=p["case"],scenario=variant,**evaluate(releases))


def target_math():
    for cause,value in BASE.items():
        ground=min(25,.50*value) if cause!="all_cause" else 515.41
        yield dict(cause=cause,baseline_per_100000=value,maximum_qualifying_rate=ground,
                   improvement_required=1-ground/value,
                   yearly_constant_decline_to_gate=1-(ground/value)**(1/12))


def intervention_portfolio(cases):
    expected={"heart":(.45,.55,.10),"cancer":(.23,.45,.06),"injury":(.34,.53,.10),"stroke":(.37,.51,.08)}
    for p in cases:
        reach=p["contract_access"]*p["accept"]*p["actual_continuity"]
        for cause,(risk_effect,eligible_share,verified_other_reduction) in expected.items():
            secular_12=(1-{"heart":.014,"cancer":.013,"injury":.015,"stroke":.011}[cause])**12
            modeled=(1-eligible_share*reach*risk_effect)*(1-verified_other_reduction)*secular_12
            limit=min(25,.50*BASE[cause])
            other_multiplier=(1-verified_other_reduction)*secular_12*(1-eligible_share*reach*risk_effect)
            yield dict(case=p["case"],cause=cause,program_reach_among_eligible=reach,
                       fraction_of_original_cause_at_risk_in_scope=eligible_share,
                       illustrative_relative_effect_given_treatment=risk_effect,
                       illustrative_rate=BASE[cause]*modeled,
                       additional_proportional_reduction_needed=max(0,1-limit/(BASE[cause]*other_multiplier)))


def public(cases):
    ramp=(.05,.10,.17,.26,.38,.51,.65,.82,1,1.10)
    for p in cases:
        eligible=p["eligible_program_people"]
        access=p["contract_access"]
        follow=p["accept"]*p["actual_continuity"]
        for year,m in enumerate(ramp,2028):
            active=round(eligible*min(1,access*m)*follow)
            direct=active*p["direct_cash_per_active"]
            outreach=active*48
            measurement=active*14+156000000*m
            capex=p["capex_at_scale"]*(.35 if year==2028 else .10)
            gross=direct+outreach+measurement+capex
            bundled=.48*direct
            yield dict(case=p["case"],year=year,eligible=round(eligible),actual_active=active,
                       access_needed_to_reach_high=p["high_covered_target"]/(eligible*follow),
                       direct_clinical_care=round(direct),access_and_outreach=round(outreach),
                       independent_measurement=round(measurement),annual_cash_equipment=round(capex),
                       gross_cash_requested=round(gross),prior_contract_payments_assumed=round(bundled),
                       new_unfunded_requirement_if_prior_payments_realized=round(gross-bundled))


def official():
    return [dict(source="low",main=.00077,two_plus_all="",all_cause="",ordered_moderate=.6495,ordered_concentrated=.1099),
            dict(source="central",main=.0091,two_plus_all=.0253,all_cause=.1100,ordered_moderate=.7432,ordered_concentrated=.1263),
            dict(source="high",main=.0689,two_plus_all="",all_cause="",ordered_moderate=.7449,ordered_concentrated=.1539)]


def check_source_baselines():
    with (HERE/"observed_nchs_2023_24.csv").open(newline="") as handle:
        rows=list(DictReader(handle))
    observed={r["cause"]:round((float(r["year_2023_age_adjusted_per_100000"])
                               +float(r["year_2024_age_adjusted_per_100000"]))/2,2) for r in rows}
    if observed!=BASE:
        raise ValueError("Observed mortality does not match the approved two-year baseline")
    return rows


def main():
    cases,offers=load("cases.csv"),load("offers.csv")
    cash=list(commercial(offers))
    reports=dict(baseline_reconciled=check_source_baselines(),qualification=[proof(p) for p in cases],identical_high_sensitivity=[
        proof(cases[-1],v) for v in ("case","cardiovascular_increment_fails","injury_gain_halves","stroke_gain_halves","other_rates_increase")],
        annual=[dict(case=p["case"],year=y,**predicted(p,y)) for p in cases for y in range(2028,2038)],
        required_decline=list(target_math()),delivery_and_risk=list(intervention_portfolio(cases)),
        public_funding=list(public(cases)),approved_forecast=official(),market=list(markets(offers)),
        commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
        commercial_year_10=[x for x in cash if x["operating_year"]==YEARS])
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
