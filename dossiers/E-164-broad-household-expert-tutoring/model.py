"""Replay paid home tutoring, delayed scope and independently funded evidence."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.10,.19,.32,.47,.60,.73,.84,.91,1,1.06)
from engineering import power, tuition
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


def evaluate(row):
    season=row["q2_factor"]
    eligible=row["paid_us_eligible_learners_q4"]
    q2=round(eligible*season*row["minimum_repeat_fraction"])
    q4=round(eligible*row["minimum_repeat_fraction"])
    floors=(q2>=10000 and row["minimum_provider_households"]>=1000 and row["minimum_each_domain"]>=200
            and row["minimum_each_grade_band"]>=30 and row["session_pass_rate"]>=.9)
    assay=(row["human_benchmark_point_low"]>=.15 and row["human_benchmark_lower"]>0
           and row["uncertainty_and_attrition_cleared"])
    passes={k:bool(floors and assay and row[k]>-.10) for k in ("math_lower","writing_lower","science_lower","ear_or_music_lower")}
    broad=all(passes.values())
    return dict(case=row["case"],paid_learner_units_q4=eligible,qualified_repeat_q2=q2,qualified_repeat_q4=q4,
                paid_scope_numeric=floors,**passes,four_delayed_numeric=broad,
                music_technique_numeric=broad and bool(row["music_technique_valid"]),
                repeat_reach_numeric=broad and 100*q2>=row["us_learners_grades_4_to_12"],
                preliminary_q2_percent=round(100*q2/row["us_learners_grades_4_to_12"],5))


def programmes(inputs):
    for p in inputs:
        prev_wc=0
        cum=npv=-p["original_upfront_capital"]
        peak=-cum
        for age,scale in enumerate(RAMP,1):
            y=2027+age
            assigned=round(scale*p["original_assigned_trial_learners_total"])
            intake=round(assigned*p["study_member_fixed_cost"]*(.93 if y>=p["robotics_qualified_year"] else 1))
            instructors=assigned*p["training_and_human_tutor_per_original"]
            assessment=assigned*p["independent_assessment_per_original"]
            infra=round(p["annual_infrastructure"]*(.55+.45*scale))
            costs=intake+instructors+assessment+infra
            receipts=round(p["annual_public_funding"]*min(1,.1+.9*scale)+p["annual_foundation_and_provider"]*min(1,scale))
            wc=round(costs*.065)
            free=receipts-costs+prev_wc-wc
            cum+=free
            npv+=free/(1+RATE)**age
            peak=max(peak,-cum)
            prev_wc=wc
            yield dict(case=p["case"],year=y,operating_year=age,original_new_assigned_trial_learner_positions=assigned,
                       funded_domains=p["original_material_domains"],enrolment_and_support_cost=intake,human_benchmark_and_instruction=instructors,
                       independent_assessments_cost=assessment,secure_infrastructure=infra,annual_outlay=costs,total_funding=receipts,
                       working_cash=wc,net=free,cumulative_cash=cum,npv=round(npv),peak_funding=peak)


def forecast():
    rows=(("restricted",.58,.26643,.21131,.19752,.13321,.01056,.00264,.00222,.67282,.23113,0,.13321),
          ("central",.84,.62819,.57456,.53626,.41368,.15788,.07263,.07263,.71580,.10358,0,.41368),
          ("fast_transfer",.97,.90513,.86741,.85798,.78256,.60764,.44966,.44358,.36489,.02472,.55930,.78256))
    for name,active,math,writing,science,music,broad,technique,reach,hybrid,manual,lo,hi in rows:
        yield dict(case=name,active=active,math=math,literacy=writing,science=science,ear_or_music=music,all_four=broad,
                   physical_music=technique,reach_1pct=reach,ordered_hybrid=hybrid,ordered_manual=manual,dependence_low=lo,dependence_high=hi)


def main():
    offers=load("offers.csv")
    sales=list(commercial(offers))
    program=list(programmes(load("programmes.csv")))
    output=dict(adoption_2036=[evaluate(x) for x in load("cases.csv")],program_cash=program,
                program_2036=[x for x in program if x["year"]==TARGET],
                program_year_10=[x for x in program if x["operating_year"]==YEARS],commercial_cash=sales,
                commercial_2036=[x for x in sales if x["calendar_year"]==TARGET],
                commercial_year_10=[x for x in sales if x["operating_year"]==YEARS],markets=list(markets(offers)),
                power_sensitivity=list(power()),unit_course_cost=list(tuition()),approved_forecast=list(forecast()))
    for file,rows in output.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
