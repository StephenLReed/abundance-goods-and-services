"""Replay payer episode evidence, real national costs and market economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
from acceptance import EpisodeStudy, Expenditure, evaluate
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


def nationally(p, narrower=False, central_trend=False, bottom_up=False):
    starting=p["base_pc"]
    exams,meds=(.09,.06) if narrower else (p["broad_exam_share"],p["broad_med_share"])
    total_growth=.014 if central_trend else p["counterfactual_growth"]
    ramp=(.03,.07,.14,.23,.35,.49,.65,.83,1,1.07)
    for year,activation in enumerate(ramp,2028):
        counterfactual=starting*(1+total_growth)**(year-2024.5)
        residents=p["paid_service_baseline_population"]+1700000*(year-2024)
        if bottom_up:
            exams=146000000*p["exam_cost_pre"]/(counterfactual*residents)
            meds=390000000*p["med_cost_pre"]/(counterfactual*residents)
        exam=min(1,activation*p["home_exam"])
        med=min(1,activation*p["home_med"])
        savings=counterfactual*(exams*exam*p["payer_exam_save"]+meds*med*p["payer_med_save"])
        overhead=counterfactual*p["net_added_overhead"]*activation
        observed=counterfactual-savings+overhead
        yield dict(case=p["case"],year=year,baseline_pc=starting,counterfactual_per_capita=counterfactual,
                   home_exam_share=exam,home_medication_share=med,eligible_exam_spending_share=exams,
                   eligible_medication_spending_share=med,gross_savings_per_capita=savings,
                   added_overhead_per_capita=overhead,observed_real_per_capita=observed,
                   attributed_cash_per_capita=savings-overhead,
                   total_cash_change_fraction=observed/starting-1)


def make_study(category,input,row):
    prefix="exam" if category=="exam" else "med"
    migration=row["home_exam_share" if prefix=="exam" else "home_medication_share"]
    cash=input[prefix+"_cost_pre"]
    return EpisodeStudy(category,10000,round(10000*migration),100000,
                        100000*(1-input[prefix+"_staff_saved"]),cash,cash*(1-input["payer_"+prefix+"_save"]),
                        input[prefix+"_lower_saving"],input[prefix+"_serious_upper"],input[prefix+"_survival_lower"],
                        11 if prefix=="exam" else 6,True,True,True,True)


def proof(p,variant="planned"):
    runs=tuple(row for row in nationally(p,narrower=variant=="narrow_only",central_trend=variant=="central_trend",bottom_up=variant=="bottom_up")
               if row["year"] in (2035,2036))
    years={year:tuple(make_study(cat,p,row) for cat in ("exam","medication"))
           for row in runs for year in (row["year"],)}
    people=p["paid_service_baseline_population"]
    deflate={2024:.949,2025:.975,2035:1.27,2036:1.30}
    archive=tuple(Expenditure(year,"test-vintage",p["base_pc"]*people*deflate[year],people,deflate[year])
                  for year in (2024,2025))
    for row in runs:
        year=row["year"]
        population=people+1700000*(year-2024)
        archive+=(Expenditure(year,"test-vintage",row["observed_real_per_capita"]*population*deflate[year],population,
                              deflate[year],row["attributed_cash_per_capita"],row["counterfactual_per_capita"]),)
    result=evaluate(years,archive,1,True)
    counterfactual=sum(row["counterfactual_per_capita"] for row in runs)/2
    needed_nets=1-.90*p["base_pc"]/counterfactual
    return dict(case=p["case"],sensitivity=variant,**result,
                minimum_counterfactual_pct_savings_to_clear_cash_gate=needed_nets,
                baseline_total_dollars_for_scale=p["base_pc"]*people)


def payment_replay(cases):
    """Price patient/caregiver costs separately from payer savings per matched original case."""
    for p in cases:
        for track in ("exam","med"):
            baseline=p[track+"_cost_pre"]
            proposed=baseline*(1-p["payer_"+track+"_save"])
            for wages in (20,30,48):
                annual=2 if track=="exam" else 6
                original_minutes=79 if track=="exam" else 39
                shifted_minutes=42 if track=="exam" else 28
                old_cash_allowed=round(baseline,2)
                new_cash_allowed=round(proposed,2)
                yield dict(case=p["case"],track=track,household_time_value_dollars_hour=wages,
                           old_payer_plus_equipment=old_cash_allowed,new_payer_plus_equipment=new_cash_allowed,
                           societal_old=round(baseline+original_minutes*wages/60,2),
                           societal_new=round(proposed+shifted_minutes*wages/60,2),
                           annual_payer_savings_per_eligible_member_at_given_visits=round(annual*(baseline-proposed),2))


def capacity_replay():
    """Size the offers separately from the maximum macro attribution model."""
    for category, yearly_origin, base,central,high,minutes in (
         ("routine_exam",146000000,.28,.52,.86,28),("planned_medication_administration",390000000,.19,.48,.83,18)):
        for scenario,share in zip(("base","central","high"),(base,central,high)):
            home=round(yearly_origin*share)
            yield dict(category=category,case=scenario,assumed_eligible_original_us=yearly_origin,
                       annual_substituted_home_slots=home,reference_staff_hours_per_case=minutes/60,
                       annual_counterfactual_staff_hours=round(home*minutes/60),
                       annual_fte_at_1680_hours=round(home*minutes/60/1680))


def acquisition_bridge(cases):
    for p in cases:
        row=next(row for row in nationally(p) if row["year"]==TARGET)
        pop=p["paid_service_baseline_population"]+1700000*(TARGET-2024)
        for category,origins in (("exam",146000000),("med",390000000)):
            expected=row["counterfactual_per_capita"]*pop*p["broad_"+category+"_share"]
            ordinary=origins*p[category+"_cost_pre"]
            yield dict(case=p["case"],category=category,assumed_origin_slots=origins,
                       built_up_price_per_original=p[category+"_cost_pre"],
                       illustrative_cash_base_for_these_slots=ordinary,
                       top_down_cash_base=round(expected),otherwise_unexplained_spend_to_reconcile=round(expected-ordinary),
                       average_claim_plus_allocated_care_needed_at_given_origins=round(expected/origins))


def public_purchase(models):
    for row in models:
        case=row["case"]
        max_members={"base":3800000,"central":14000000,"high":48000000}[case]
        cost={"base":650,"central":575,"high":565}[case]
        scale=max(row["home_exam_share"],row["home_medication_share"])/{"base":.28,"central":.52,"high":.86}[case]
        members=round(max_members*scale)
        procurement=members*cost
        household_charge_relief=members*120
        audits=members*16
        yield dict(case=case,year=row["year"],sponsored_members=members,facility_and_home_care_contract=procurement,
                   added_only_if_household_share_previously_uncovered=household_charge_relief,
                   independent_audits=audits,maximum_sponsor_budget=procurement+household_charge_relief+audits)


def main():
    cases=load("cases.csv")
    offers=load("offers.csv")
    cash=list(commercial(offers))
    model=[row for p in cases for row in nationally(p)]
    reports=dict(national_accounts=model,qualification_2036=[proof(p) for p in cases],
                 national_sensitivity=[proof(cases[-1],name) for name in ("planned","narrow_only","central_trend","bottom_up")],
                 original_episode_costs=list(payment_replay(cases)),top_down_to_slots=list(acquisition_bridge(cases)),
                 public_purchase=list(public_purchase(model)),capacity=list(capacity_replay()),market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],
                 approved_forecast=[dict(case="low",national=.0117,episode_only="",qualified_dual_episode_including_national="",ordered_hybrid=.1875),
                                    dict(case="central",national=.0958,episode_only=.3586,qualified_dual_episode_including_national=.4544,ordered_hybrid=.3874),
                                    dict(case="high",national=.3721,episode_only="",qualified_dual_episode_including_national="",ordered_hybrid=.5294)])
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
