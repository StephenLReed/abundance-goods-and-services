"""Replay paid beach packages, paired trail delivery and adjacent site services."""

from csv import DictReader
from pathlib import Path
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
    for p in cases:
        cumulative = pv = peak = prior_beach = prior_trail = prior_wc = 0
        for year in range(START, p["opening"]+YEARS):
            age = max(0,year-p["opening"]+1)
            ramp = RAMP[age-1] if age else 0
            beach = round(ramp*p["beach_sites_target"])
            trail = round(ramp*p["trail_sites_target"])
            beach_n = p["beach_service_opportunities_per_site"]*beach
            trail_n = p["trail_eligible_requests_per_site"]*trail
            shared = 1-p["annual_common_disruption"]
            beach_joint = p["beach_task_probability"]**4*shared
            trail_joint = p["trail_task_probability"]**2*shared
            done_beach,done_trail = round(beach_n*beach_joint), round(trail_n*trail_joint)
            sponsor_revenue = beach*p["beach_site_fee"]+trail*p["trail_site_fee"]
            earned = round(done_beach*p["beach_success_cash"]+done_trail*p["trail_success_cash"])
            total_revenue = sponsor_revenue+earned
            operation = round(beach_n*p["beach_per_attempt_cash"]+trail_n*p["trail_per_attempt_cash"])
            service = (beach+trail)*p["site_maintenance_cash"]
            core = round(p["annual_overhead_at_scale"]*(.37+.63*ramp)) if age else 0
            automation = .9 if year>=p["qualified_robotics_year"] else 1
            capital = round(automation*(max(0,beach-prior_beach)*p["beach_site_capital"]+
                                        max(0,trail-prior_trail)*p["trail_site_capital"]))
            replacement = round(.05*automation*(prior_beach*p["beach_site_capital"]+prior_trail*p["trail_site_capital"]))
            prep = round(p["prep"]/(p["opening"]-START)) if year<p["opening"] else 0
            cost = operation+service+core+capital+replacement+prep
            wc = round(.085*total_revenue)
            free = total_revenue-cost-(wc-prior_wc)
            cumulative += free
            pv += free/(1+RATE)**(year-START)
            peak = max(peak,-cumulative)
            prior_beach,prior_trail,prior_wc=beach,trail,wc
            score = bool(p["staged_business_exact_scope"] and min(beach,trail)>=4 and beach_joint>=.90 and trail_joint>=.90
                         and p["independent_beach_ops"]>=2 and p["independent_trail_ops"]>=2)
            yield dict(case=p["case"],year=year,operating_year=age,paid_beach_sites=beach,paid_trail_sites=trail,
                       original_beach_visits=beach_n,original_trips=trail_n,beach_joint_accepted=done_beach,
                       trail_joint_accepted=done_trail,beach_acceptance_sensitivity=round(beach_joint,6),
                       paired_trip_acceptance_sensitivity=round(trail_joint,6),count_and_modeled_acceptance_target=score,
                       enlarged_site_count_numeric_target=score and min(beach,trail)>=20
                           and p["independent_beach_ops"]>=4 and p["independent_trail_ops"]>=4,
                       site_readiness_revenue=sponsor_revenue,accepted_service_revenue=earned,total_revenue=total_revenue,
                       original_attempt_cash=operation,site_maintenance=service,core_opex=core,new_install_cash=capital,
                       replacement_cash=replacement,startup=prep,outlay=cost,ending_working_cash=wc,free_cash_flow=free,
                       cumulative_cash=cumulative,discounted_cash=round(pv),peak_capital=peak)


def direct_market():
    for mode,us,ex,price,discount in (
        ("paid_beach_package_site_year",490,1190,160000,.84),
        ("paid_trail_site_year",870,1660,174000,.82),
    ):
        yield dict(offer=mode,us_buyers=us,global_buyers=us+ex,us_tam=us*price,
                   global_tam=round((us+ex*discount)*price))


def approved_forecast():
    for case,across,beach,trail,all_joined,larger in (
        ("low",.00443,.00349,.02387,.00018,.00005),
        ("central",.08742,.06752,.20413,.01799,.00917),
        ("high",.46842,.42888,.62308,.28029,.21582),
    ):
        yield dict(approved_case=case,all_five_across_programmes=across,full_beach=beach,
                   paired_trail=trail,both_joined=all_joined,expanded_both=larger)


def main():
    offers = load("offers.csv")
    op = list(operating(load("deployment.csv")))
    sales = list(commercial(offers))
    output = dict(offer_markets=list(market(offers)),direct_markets=list(direct_market()),programme_cash=op,
                  programme_2036=[r for r in op if r["year"]==TARGET],
                  programme_year_10=[r for r in op if r["operating_year"]==YEARS],commercial_cash=sales,
                  commercial_2036=[r for r in sales if r["calendar_year"]==TARGET],
                  commercial_year_10=[r for r in sales if r["operating_year"]==YEARS],
                  joint_reliability=list(engineering.reliability()),loads=list(engineering.loads()),
                  alert_burden=list(engineering.notice_load()),approved_forecast=list(approved_forecast()))
    for filename,rows in output.items():
        write_rows(HERE/"projections"/(filename+".csv"),rows)


if __name__=="__main__":
    main()
