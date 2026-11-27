"""Compare routine-care funding and independently priced provider assurance contracts."""

from csv import DictReader
from math import ceil
from pathlib import Path
from statistics import NormalDist
import sys

import engineering

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales,simulate,write_rows

START, TARGET, YEARS, RATE = 2027, 2036, 10, .12
RAMP = (.016,.042,.085,.14,.26,.45,.75,1.,1.025,1.05)
CASES = (("base","base",.16,.92,1.11,1,False),("central","central",.115,1,1,1,False),
         ("adjacent_high","high",.09,1,.97,1,False),("slow_buyers","central",.16,.94,1.11,.65,False),
         ("central_late_robotics","central",.115,1,1.04,1,True),
         ("adjacent_high_late_robotics","high",.09,1,1.03,1,True))


def read(key,raw):
    if key in {"case","offer"}:
        return raw
    if "|" in raw:
        return list(map(int,raw.split("|")))
    return float(raw) if "." in raw else int(raw)


def load(file):
    with (HERE/file).open(newline="") as f:
        return [{k:read(k,v) for k,v in row.items()} for row in DictReader(f)]


def market(offers):
    for p in offers:
        us, ex, fee = p["us_buyers"], p["export_buyers"], p["annual_us_fee"]
        yield dict(offer=p["offer"],us_buyers=us,global_buyers=us+ex,us_tam=us*fee,
                   global_tam=round(fee*(us+ex*p["export_price_fraction"])))


def commercial(offers):
    for p in offers:
        term = dict(first_year=p["opening"],operating_years=YEARS,discount_rate=RATE,
                    working_capital_fraction_of_revenue=.08)
        for label,path,churn,price,cost,conversion,late in CASES:
            offer = {**p,"central_us_new":p[path],"us_sam":p["us_buyers"],"export_sam":p["export_buyers"],
                     "fixed_opex_annual_growth":.025}
            case = dict(churn=churn,price_multiplier=price,cost_multiplier=cost,new_account_multiplier=conversion)
            us, ex = plan_account_sales(offer,case,YEARS)
            if late:
                share = 1-p["robot_dependent_new_account_fraction"]
                for i in range(max(0,2033-p["opening"]),YEARS):
                    us[i],ex[i] = round(us[i]*share),round(ex[i]*share)
            for result in simulate(term,offer,case,us,ex):
                yield dict(offer=p["offer"],case=label,**result)


def operating(cases):
    z = NormalDist().inv_cdf(.95)
    for p in cases:
        cumulative = pv = 0
        for year in range(START,p["opening"]+YEARS):
            operating_year = max(0,year-p["opening"]+1)
            ramp = RAMP[operating_year-1] if operating_year else 0
            households = round(p["households_m"]*1e6*ramp)
            joint = round(households*p["joint_fraction_of_households"])
            original = round(households*p["care_requests_per_household"])
            closed = round(original*p["machine_completed"])
            optional = round(households*p["optional_per_household"])
            supplied = round(optional*p["optional_capacity_fraction"])
            urgent = round(original*p["separate_clinical_visits_per_routine_request"])
            # Urgent, medically necessary service is represented as separate from routine-machine completion.
            charged_or_unresolved = round(original*(1-p["charge_execution"]))
            served_cost = round(closed*p["fulfillment_machine_cost"]*(.95 if year>=p["robotics_year"] else 1))
            review_cost = (original-closed)*p["failed_or_review_cost"]
            optional_cost = supplied*p["slot_cost"]
            urgent_cost = urgent*p["urgent_referral_cost"]
            core = round(p["core_at_scale"]*(.12+.88*ramp)) if operating_year else 0
            prep = round(p["prep"]/(p["opening"]-START)) if year<p["opening"] else 0
            cost = served_cost+review_cost+optional_cost+urgent_cost+core+prep
            existing = round(p["existing_payer_fraction"]*cost)
            new_funds = round(p["new_public_fraction"]*cost)
            gap = cost-existing-new_funds
            cumulative += gap
            pv += gap/(1+RATE)**(year-START)
            pop = 142_000_000
            fraction = joint/pop
            illus_lower = max(0,fraction-z*(fraction*(1-fraction)/4000)**.5)
            yield dict(case=p["case"],year=year,operating_year=operating_year,enforceable_access_target_households=households,
                       joint_access_and_delay_target_households=joint,approximate_lower_joint_share=round(illus_lower,6),
                       routine_original_requests=original,routine_prompt_quality_completion=closed,
                       charged_or_unverified_original=charged_or_unresolved,
                       optional_original_human_requests=optional,optional_human_capacity=supplied,
                       optional_capacity_gap=optional-supplied,optional_clinician_fte=ceil(supplied/3200),
                       separate_clinically_required_cases=urgent,machine_completion_cost=served_cost,
                       original_uncompleted_review_cost=review_cost,optional_human_capacity_cost=optional_cost,
                       clinically_required_capacity_cost=urgent_cost,overhead=core,startup=prep,expense=cost,
                       existing_payer_funding=existing,proposed_net_public=new_funds,uncovered=gap,
                       cumulative_uncovered=cumulative,discounted_uncovered=round(pv),
                       arithmetic_joint_target=bool(illus_lower>=.25 and p["charge_execution"]>=.95 and p["machine_completed"]>=.8))


def main():
    offers = load("offers.csv")
    op = list(operating(load("programme.csv")))
    sales = list(commercial(offers))
    output = dict(markets=list(market(offers)),programme_cash=op,programme_2036=[r for r in op if r["year"]==TARGET],
                  programme_year_10=[r for r in op if r["operating_year"]==YEARS],commercial_cash=sales,
                  commercial_2036=[r for r in sales if r["calendar_year"]==TARGET],
                  commercial_year_10=[r for r in sales if r["operating_year"]==YEARS],
                  staffing_sensitivity=list(engineering.queue_workload()),sampling_sensitivity=list(engineering.effective_n()))
    for filename, rows in output.items():
        write_rows(HERE/"projections"/(filename+".csv"),rows)


if __name__=="__main__":
    main()
