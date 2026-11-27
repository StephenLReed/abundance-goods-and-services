"""Replay rule-specific official tooling, match coverage and adjacent oversight contracts."""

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
    if key in {"case","offer","family"}:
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


SCENARIOS=(
    ("base","base",1,1.10,2045,0,False),
    ("central","central",1,1,2035,0,False),
    ("depicted_high_geometric","high",1,1,2033,0,False),
    ("high_staffed_physical","high",1,1.19,2045,0,False),
    ("high_rule_adoption_delay","high",.83,1.09,2035,.145,False),
    ("high_discretionary_authority_investment","high",1.12,1.16,2033,0,True),
)


def league_delivery(inputs):
    for p in inputs:
        for case,branch,fee,cost,auto,authority_loss,discretion in SCENARIOS:
            cum=pv=peak=old_sites=old_wc=0
            for year in range(START,p["opening"]+YEARS):
                age=max(0,year-p["opening"]+1)
                ramp=RAMP[age-1] if age else 0
                sites=round(ramp*p[f"{branch}_sites"])
                circuits=round(ramp*p[f"{branch}_circuits"])
                originals=sites*p["orig_cases_per_site"]
                sample_matches=circuits*(225 if branch=="high" else 215 if branch=="central" else 110) if age else 0
                delayed=p[f"{branch}_binding"]*(1-authority_loss)
                tech = (p[f"{branch}_deadline"] >= .99 and p[f"{branch}_correct"] >= .99 and p[f"{branch}_near"] >= .95)
                geometric = bool(sites>=12 and circuits>=2 and sample_matches>=200*circuits and tech and delayed>=.95)
                funded=round(fee*(sites*p["venue_annual_fee"]+circuits*p["league_service_annual_fee"]))
                staff=round(cost*(sites*p["site_field_ops"]*(.95 if year>=auto else 1)+originals*p["cloud_validation_case_cost"]))
                commissioning=round((max(0,sites-old_sites)+.06*old_sites)*p["site_install_cash"]*cost*(.9 if year>=auto else 1))
                core=round(p["annual_central_quality_cost"]*(.33+.67*ramp)) if age else 0
                referee_studies=round(discretion*(sites*14200+circuits*170000))
                prep=round(p["prep"]/(p["opening"]-START)) if year<p["opening"] else 0
                total=staff+commissioning+core+referee_studies+prep
                wc=round(.08*funded)
                cash=funded-total-(wc-old_wc)
                cum+=cash
                pv+=cash/(1+RATE)**(year-START)
                peak=max(peak,-cum)
                old_sites,old_wc=sites,wc
                yield dict(case=case,sport=p["family"],year=year,operating_year=age,sites_funded=sites,ordinary_circuits_target=circuits,
                           matched_original_cases_targets=originals,full_game_audit_capacity_planned=sample_matches,
                           p_timely=p[f"{branch}_deadline"],p_correct_resolvable=p[f"{branch}_correct"],p_near_cor=p[f"{branch}_near"],
                           high_resolvable_target_if_eligible=p["high_independent_resolvable"] if branch=="high" else "",
                           high_near_resolvable_target_if_eligible=p["high_near_resolvable"] if branch=="high" else "",
                           booked_binding_of_originals=round(delayed,6),
                           numeric_basic_plan_targets=geometric,divisions_reach_sensitivity=p["high_division_share"] if geometric and branch=="high" else 0,
                           numeric_discretion_panel_sensitivity=geometric and discretion and p["high_discretionary_bound"]>=.95,
                           receipts=funded,facility_staff_and_review=staff,installation_cash=commissioning,core_opex=core,
                           additional_discretionary_arm_cost=referee_studies,setup_and_qualification=prep,
                           total_outlay=total,working_cash=wc,free_cash=cash,cumulative_cash=cum,discounted_cash=round(pv),peak_cash=peak)


def aggregate(rows):
    for case,*_ in SCENARIOS:
        for year in range(START,2029+YEARS):
            groups=[r for r in rows if r["year"]==year and r["case"]==case]
            count=sum(r["numeric_basic_plan_targets"] for r in groups)
            yield dict(case=case,year=year,operating_year=max(0,year-2028),contracted_venue_sport_positions=sum(r["sites_funded"] for r in groups),
                       geometric_sports_numeric_targets=count,
                       all_four_with_quarter_divisions_sensitivity=count==4 and all(r["divisions_reach_sensitivity"]>=.25 for r in groups),
                       four_discretion_panel_numeric_targets=all(r["numeric_discretion_panel_sensitivity"] for r in groups),
                       revenue=sum(r["receipts"] for r in groups),outlay=sum(r["total_outlay"] for r in groups),
                       free_cash=sum(r["free_cash"] for r in groups),discounted_cash=sum(r["discounted_cash"] for r in groups),
                       separately_financed_peak_sum=sum(r["peak_cash"] for r in groups))


def direct_market(inputs):
    for p in inputs:
        us, ex, fee=p["us_sites"],p["overseas_sites"],p["venue_annual_fee"]
        yield dict(sport=p["family"],assumed_us_positions=us,assumed_global_positions=us+ex,
                   annual_us_TAM=us*fee,annual_global_TAM=round(fee*(us+ex*p["export_price_fraction"])))


def approved_forecast():
    for tag,one,two,four,reach,discretion,rare in (
        ("low",.63626,.23935,.00475,.00103,.00037,.00017),
        ("central",.90195,.65244,.07176,.03426,.01355,.0088),
        ("high",.99408,.95745,.41822,.32521,.20804,.17049),
    ):
        yield dict(approved_case=tag,at_least_one=one,at_least_two=two,all_geometric=four,broader_reach=reach,
                   all_discretionary=discretion,all_discretionary_and_rare_dispute=rare)


def main():
    offers=load("offers.csv")
    inputs=load("lanes.csv")
    lanes=list(league_delivery(inputs))
    combined=list(aggregate(lanes))
    sales=list(commercial(offers))
    result=dict(offer_markets=list(market(offers)),direct_markets=list(direct_market(inputs)),
                lanes_cash=lanes,lane_2036=[r for r in lanes if r["year"]==TARGET],combined_cash=combined,
                combined_2036=[r for r in combined if r["year"]==TARGET],combined_year_10=[r for r in combined if r["operating_year"]==YEARS],
                commercial_cash=sales,commercial_2036=[r for r in sales if r["calendar_year"]==TARGET],
                commercial_year_10=[r for r in sales if r["operating_year"]==YEARS],
                error_precision=list(engineering.few_observed_errors()),rare_calls=list(engineering.rare_contact_class()),
                binding_uptime=list(engineering.authority_availability()),approved_forecast=list(approved_forecast()))
    for filename,rows in result.items():
        write_rows(HERE/"projections"/(filename+".csv"),rows)


if __name__=="__main__":
    main()
