"""Replay home monitoring, examination, specimen pathways and care economics."""

from csv import DictReader
from datetime import date, timedelta
from math import ceil, prod
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
from acceptance import Assay, DiagnosticEvidence, Exam, Modules, Offering, Resident, Signal, Skin, cohort, same_cohort_modules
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


START=date(2036,5,1)


def measurements(hits, cleared):
    return DiagnosticEvidence((hits,116-hits,4),(136-cleared,cleared,4),(2,2,1),True,True)


def synthetic(p, provider, clinical_author=False):
    days=tuple(START+timedelta(days=i) for i in range(180))
    first_count=170 if clinical_author else p["primary_"+provider]
    time_series=Signal(tuple((day,24) for day in days),tuple((day,21) for day in days[:first_count]),True,True,True)
    second_count=155 if clinical_author else p["secondary_"+provider]
    context=Signal(tuple((day,8) for day in days),tuple((day,6) for day in days[:second_count]),True,True,True)
    resident_count=3 if provider=="a" else 2
    high=p["case"]=="high"
    people=tuple(Resident(f"{provider}-home-{i}",f"{provider}-participant-{i}",time_series,context,
                          literal_lower_leg_patch_validated=(high and not clinical_author) or (provider=="a" and i==0))
                 for i in range(resident_count))
    timely=19 if clinical_author else p["first_exam_"+provider]
    handoff=10 if clinical_author else p["accepting_"+provider]
    exams=tuple(Exam(f"{provider}-exam-{i}",people[i%len(people)].participant_id,START+timedelta(days=9+i*7),
                     i<timely, i<timely, i<timely, i<10, i<handoff, high and not clinical_author, i<handoff-2)
                for i in range(20))
    clinical=measurements(112,128) if clinical_author else measurements(p["exam_hits"],p["exam_true_clear"])
    return Offering(provider,people,exams,clinical,True,True,True,not clinical_author)


def adjuncts(p, o, scope):
    """Generate separate candidate team workflows on the same original residents."""
    high=p["case"]=="high"
    assays=tuple(Assay(f"{r.participant_id}-blood-{i}",r.participant_id,START+timedelta(days=25+45*i),
                       True,True,True,5,scope!="collected",scope=="automated" and j==0)
                 for j,r in enumerate(o.residents) for i in range(2))
    skin=tuple(Skin(f"{r.participant_id}-skin",r.participant_id,START+timedelta(days=55),
                    True,True,high,True) for r in o.residents)
    correct=p["assay_analytical"]-(3 if scope=="onsite" else 1 if scope=="automated" else 0)
    return Modules(assays,correct,100,True,skin,measurements(p["skin_hits"],p["skin_true_clear"]))


def proof(p):
    machines=tuple(synthetic(p,s) for s in ("a","b"))
    clinician=tuple(synthetic(p,s,True) for s in ("a","b"))
    results={scope:len(cohort(machines,START,scope)) for scope in ("core","patch","rail")}
    branches={}
    for scope in ("collected","onsite","automated","skin","combined"):
        route=scope if scope in {"onsite","automated"} else "collected"
        tracks={"collected","skin"} if scope=="combined" else {scope}
        modules=tuple(adjuncts(p,o,route) for o in machines)
        branches[scope]=len(same_cohort_modules(machines,modules,START,tracks))
    literal=tuple(adjuncts(p,o,"collected") for o in machines)
    branches["literal"]=len(same_cohort_modules(machines,literal,START,{"collected","skin"},"rail"))
    clinical_homes=len(cohort(clinician,START,"clinician"))
    return dict(case=p["case"],**{k+"_homes":v for k,v in results.items()},
                **{k+"_homes":v for k,v in branches.items()},clinician_homes=clinical_homes,
                ordered="machine" if results["core"] else "clinician" if clinical_homes else "partial")


def growing(cases):
    ramp=(.008,.022,.047,.088,.16,.29,.49,.73,1,1.22)
    for p in cases:
        central=p["eligible_us"]*p["delivery_access"]*p["participant_take_up"]*p["all_gates_given_offer"]
        for year,m in enumerate(ramp,2028):
            actual=min(p["eligible_us"],round(central*m))
            patch=round(actual*p["patch_adoption"])
            yield dict(case=p["case"],calendar_year=year,source_market=p["eligible_us"],
                       repeated_qualified_us=actual,lower_leg_patch=patch,rail=round(patch*p["rail_given_patch"]),
                       blood_eligible_and_bundled=round(actual*p["blood_attach"]),
                       skin_eligible_and_bundled=round(actual*p["skin_attach"]),
                       access_share_needed_at_high=p["high_target"]/(p["eligible_us"]*p["participant_take_up"]
                                                                     *p["all_gates_given_offer"]))


def workload(stock):
    for row in stock:
        if row["calendar_year"]!=TARGET:
            continue
        people=row["repeated_qualified_us"]
        for risk in (.002,.004,.015):
            daily=people*risk
            yearly=round(daily*365*.2)
            fte=ceil(yearly/1680)
            yield dict(case=row["case"],people=people,risk_of_action_per_person_day=risk,reviews_per_day=round(daily),
                       clinician_year_hours=yearly,clinical_fte_at_1680_hours=fte,
                       clinical_alert_cost_at_105_per_hour=round(yearly*105),
                       checkups_annually_at_four=4*people,
                       live_exam_fte_if_20_minutes_each=ceil(4*people*(20/60)/1680))


def adjunct_sensitivity():
    for workflow,rates in (("mail_ordinary",(.93,.97,.97)),("mail_improved",(.97,.99,.99)),
                           ("onsite_with_commissioned_QA",(.97,.99,.97)),("autonomous_collector",(.88,.99,.97))):
        yield dict(path=workflow,collection=rates[0],preserved_to_assay=rates[1],valid_assay=rates[2],
                   first_value_within_clock=prod(rates),required=.90)


def official():
    rows=(("low",.1476,.0329,.0067,.0583,.0166,.0026,.0286,.0131,.3010,.0340),
          ("central",.3566,.1282,.0393,.2102,.0858,.0236,.1202,.0865,.5050,.1343),
          ("high",.6644,.4131,.2392,.5187,.3443,.1783,.4294,.3662,.5895,.2472))
    for case,core,patch,rail,blood,onsite,automatic,skin,both,live,partial in rows:
        yield dict(source=case,core=core,patch=patch,rail=rail,blood=blood,onsite=onsite,automatic=automatic,
                   skin=skin,both=both,ordered_live=live,ordered_partial=partial,
                   literal_bundle_upper_bound=min(rail,both),literal_automated_blood_upper_bound=min(rail,both,automatic))


def main():
    cases=load("cases.csv")
    offers=load("offers.csv")
    cash=list(commercial(offers))
    stock=list(growing(cases))
    exams=[dict(case=p["case"],**measurements(p["exam_hits"],p["exam_true_clear"]).metrics()) for p in cases]
    reports=dict(adoption=stock,qualification_2036=[proof(p) for p in cases],core_validation=exams,
                 workload=list(workload(stock)),assay_sensitivity=list(adjunct_sensitivity()),exchange_market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],approved_forecast=list(official()))
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__ == "__main__":
    main()
