"""Replay original-tone validation and qualifying repeat use with incremental economics."""

from csv import DictReader
from math import sqrt
from statistics import NormalDist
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


def rollout(cases):
    z=NormalDist().inv_cdf(1-.05/20)
    for p in cases:
        cumulative = pv = peak = prior_ready = prior_wc = 0
        for year in range(START,p["opening"]+YEARS):
            age = max(0,year-p["opening"]+1)
            ramp = RAMP[age-1] if age else 0
            ready = round(p["ready_positions"]*ramp)
            at_home = round(ready*p["repeat_fraction"]*p["eligible_adults_per_ready_repeat"])
            venue_only = round(p["net_additional_verified_venue_adults"]*ramp)
            unique = at_home+venue_only
            women = round(unique*p["women_share"])
            men = round(unique*p["men_share"])
            women_share,men_share = women/140_500_000,men/134_000_000
            eff = p["adult_survey_per_group"]/p["adult_survey_variance_multiplier"]
            women_lower,men_lower = (engineering.wilson_lower(share,eff) for share in (women_share,men_share))
            eff_trial = p["paired_trial_n_per_tone"]/p["variance_multiplier"]
            lower_rate = engineering.wilson_lower(p["worst_tone_rate"],eff_trial,.05/20)
            lower_delta = p["worst_standardized_difference"]-z*p["paired_sd"]/sqrt(eff_trial)
            tone = p["worst_tone_rate"]>=.9 and lower_rate>=.85 and lower_delta>=-.05
            sites = round(p["site_accounts"]*ramp)
            paid_addon = round(unique*p["paid_preference_attachment"])
            profile = paid_addon*p["net_annual_profile_fee"]
            site_cash = sites*p["net_annual_venue_fee"]
            revenue = profile+site_cash
            preparation = round(p["prep"]/(p["opening"]-START)) if year<p["opening"] else 0
            physical = .93 if year>=p["qualification_automation_year"] else 1
            field = round(physical*(unique*p["assembly_and_care_per_adult"]+sites*p["physical_validation_per_site"]))
            new_cap = round(physical*max(0,ready-prior_ready)*p["capital_per_thousand_new_qualified_positions"]/1000)
            prepare_quality = round(p["annual_clinical_quality_and_calibration"]*(.55+.45*ramp)) if age else 0
            resources = round(p["annual_programme_opex_at_scale"]*(.3+.7*ramp)) if age else 0
            cost = preparation+field+new_cap+prepare_quality+resources
            wc = round(revenue*.07)
            free = revenue-cost-(wc-prior_wc)
            cumulative += free
            pv += free/(1+RATE)**(year-START)
            peak = max(peak,-cumulative)
            prior_ready,prior_wc=ready,wc
            yield dict(case=p["case"],year=year,operating_year=age,clock_scope_seconds=p["approved_clock"],
                       ready_us_positions_target=ready,original_household_distinct_adults_target=at_home,venue_only_nonoverlapping=venue_only,
                       unique_adults_all_groups=unique,women_repeat_adults_target=women,men_repeat_adults_target=men,
                       women_point=round(women_share,7),men_point=round(men_share,7),
                       women_lower95_planning=round(women_lower,7),men_lower95_planning=round(men_lower,7),
                       worst_tone_lower_rate_planning=round(lower_rate,7),worst_tone_matched_lower_delta_planning=round(lower_delta,7),
                       modeled_parity_gates=bool(tone and p["original_safety_independent"]),
                       modeled_combined_targets=bool(year==TARGET and tone and p["original_safety_independent"]
                           and p["approved_clock"]<=60 and min(women_lower,men_lower)>=.01),
                       paid_incremental_profiles=paid_addon,qualified_operator_accounts=sites,profile_revenue=profile,
                       operator_revenue=site_cash,total_incremental_receipts=revenue,initial_qualification_cash=preparation,
                       physical_assembly_and_field_support=field,new_installation_resources=new_cap,
                       clinical_and_calibration_cash=prepare_quality,programme_opex=resources,outlay=cost,
                       working_cash=wc,free_cash=free,cumulative_cash=cumulative,discounted_cash=round(pv),peak_cash_needed=peak)


def direct_tam():
    for name,domestic,foreign,price,foreign_fraction in (
        ("compatible_personalized_profiles",9_800_000,17_400_000,35,.78),
        ("qualified_venue_service",8_000,21_000,9400,.80)
    ):
        yield dict(offer=name,assumed_us_addressable=domestic,assumed_global_addressable=domestic+foreign,
                   annual_us_tam=domestic*price,annual_global_tam=round((domestic+foreign*foreign_fraction)*price))


def approved():
    for tag,parity,combined,fast,alt in (
        ("low",.00290289,.00004354,.00000348,.51997736),
        ("central",.08209874,.00615741,.00147778,.51679815),
        ("high",.442392,.1548372,.08051534,.43948466)
    ):
        yield dict(approved_case=tag,objective_compatible_parity=parity,exact_through_60_seconds_and_use=combined,
                   exact_five_seconds_and_use=fast,ordered_staged=alt)


def main():
    offers=load("offers.csv")
    data=list(rollout(load("deployment.csv")))
    sales=list(commercial(offers))
    output=dict(offer_markets=list(market(offers)),direct_tam=list(direct_tam()),programme_cash=data,
                programme_2036=[r for r in data if r["year"]==TARGET],
                programme_year_10=[r for r in data if r["operating_year"]==YEARS],
                commercial_cash=sales,commercial_2036=[r for r in sales if r["calendar_year"]==TARGET],
                commercial_year_10=[r for r in sales if r["operating_year"]==YEARS],
                tone_sensitivity=list(engineering.tone_margin()),uptake_sensitivity=list(engineering.uptake_conversion()),
                zero_failure_sensitivity=list(engineering.zero_failure_bound()),approved_forecast=list(approved()))
    for filename,rows in output.items():
        write_rows(HERE/"projections"/(filename+".csv"),rows)


if __name__=="__main__":
    main()
