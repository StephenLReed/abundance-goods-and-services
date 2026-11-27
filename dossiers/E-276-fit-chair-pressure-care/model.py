"""Replay calibrated pressure care, enrolled patients and business capacity."""

from csv import DictReader
from pathlib import Path
import sys


HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
from math import ceil, sqrt
from acceptance import Clinical, OfferedResident, Technical, delivery, fitted_alternative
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


def roster(a,b):
    return tuple(OfferedResident(f"{i}-{n}",str(i),True,True,22 if n<good else 18,True)
                 for i,good in enumerate((a,b)) for n in range(50))


def tech(p):
    good=p["expanded_signal_coverage"]
    return Technical(300,2,True,True,True,p["posture"],(p["posture_low"],p["posture_low"]+.02,p["posture_low"]+.03),
                     p["pressure_median"],True,p["primary_reduction"],p["primary_lower"],p["other_loaded_upper"],
                     p["skin_low_load_upper"],True,True,.05,p["case"]!="base",((good,.12),(good,.42),(good,4.5)),
                     100,p["clean_joint_vitals"],True)


def clinical(p,passive=False):
    harms=p["harm_upper"] if not passive else .008
    return Clinical(p["control_risk"],p["dynamic_risk"],p["relative_improvement_lower"],
                    p["occupied_lower"],tuple((k,harms) for k in ("fall","shear","thermal")),True,True,True,True,True,True)


def proof(cases):
    for p in cases:
        t=tech(p)
        c=clinical(p)
        active=roster(p["uses_a"],p["uses_b"])
        passive=roster(p["passive_a"],p["passive_b"])
        hybrid=fitted_alternative(passive,clinical(p,True),.08,.0075,p["case"]!="base")
        full=t.dynamic() and c.passes() and delivery(active)
        yield dict(case=p["case"],mapping=t.mapping(),dynamic=t.dynamic(),
                   meaningful_comfort=t.dynamic() and t.comfort_improvement_lower>0 and t.clinically_meaningful_predeclared_comfort,
                   calibrated_contact=t.expanded(),vitals_same_windows=t.simultaneous_vitals(),
                   clinical=t.dynamic() and c.passes(),ordinary_delivery=full,
                   independent_fitted_alternative=hybrid,ordered_fitted=hybrid and not full)


def adoption(cases):
    growth=(.018,.042,.085,.146,.235,.35,.49,.69,1,1.18)
    for p in cases:
        g=p["match_service_access"]*p["clinical_take_up"]*p["uses_repeat"]
        for year,m in enumerate(growth,2028):
            conditional=round(min(p["clinical_scope_us"],p["clinical_scope_us"]*g*m))
            treated=conditional if p["release_clinical"] and year>=2034 else 0
            yield dict(case=p["case"],year=year,clinical_eligible=round(p["clinical_scope_us"]),
                       technical_domestic_or_occupational_use=round(p["consumer_tech_active"]*m),
                       clinical_conditional_if_qualified=conditional,actual_qualified_clinical_use=treated,
                       static_care_path_equivalent_volume=conditional,
                       minimum_covered_share_to_high=p["high_target"]/(p["clinical_scope_us"]*p["clinical_take_up"]*p["uses_repeat"]),
                       high_cost_at_1800_increment=treated*1800,
                       supported_seated_care_starts_if_4h_each=treated*4)


def sample_resources():
    for base in (.04,.08,.15):
        expected=.75*base
        m=(base+expected)/2
        n=ceil((1.95996*sqrt(2*m*(1-m))+.84162*sqrt(base*(1-base)+expected*(1-expected)))**2/(base-expected)**2)
        patients=2*ceil(n/.85)
        yield dict(control=base,expected_dynamic=.75*base,evaluable_per_arm=n,enrolled_total_with_15pct_loss=patients,
                   one_trial_cost_at_2400_each_plus_5m_fixed=5000000+2400*patients,
                   expected_cost_offset_per_person_at_35000_if_reduction_caused=(base-expected)*35000)


def budget(cases):
    for p in cases:
        for event in (18000,35000,60000):
            avoided=max(0,p["control_risk"]-p["dynamic_risk"])
            yield dict(case=p["case"],assumed_nonduplicated_cost_per_new_injury=event,
                       gross_cost_offset_per_resident_6mo=event*avoided,
                       modeled_incremental_6mo_care_cost=900,
                       remaining_after_offset=900-event*avoided,
                       conditional_expected_risk_reduction=avoided)


def official():
    rows=(("low",.6220,.3179,.2341,.0917,.0283,.0414,.0220,.4559),
          ("central",.8859,.7047,.6256,.4175,.2379,.2299,.1806,.6737),
          ("high",.9780,.9079,.8692,.7573,.6098,.5351,.4938,.6737))
    for case,posture,pressure,comfort,contact,vitals,clinical,actual,ordered in rows:
        yield dict(source_case=case,posture=posture,pressure=pressure,comfort=comfort,contact=contact,vitals=vitals,
                   clinical=clinical,actual_care=actual,ordered_fitted=ordered)


def main():
    cases,offers=load("cases.csv"),load("offers.csv")
    cash=list(commercial(offers))
    reports=dict(qualification=list(proof(cases)),adoption=list(adoption(cases)),trial_resource=list(sample_resources()),
                 funding_sensitivity=list(budget(cases)),approved_forecast=list(official()),market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS])
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
