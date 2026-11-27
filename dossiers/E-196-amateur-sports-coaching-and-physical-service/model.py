"""Budget separate ordinary venue services, rapid restringing and independently sold support."""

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
    ("base","base",1,1.08,2045,0),("central","central",1,1,2035,0),
    ("depicted_high","high",1,1,2033,0),("high_staffed_physical","high",1,1.16,2045,0),
    ("high_common_vendor_failure","high",.90,1.07,2035,.085),
    ("high_short_set_break_station","high",1,1.02,2033,0),
)


def facilities(inputs):
    z=NormalDist().inv_cdf(1-.05/2)
    for p in inputs:
        for case,branch,price,cost,robotics,correlated_loss in SCENARIOS:
            cum=pv=peak=prior_sites=prior_wc=0
            for year in range(START,p["opening"]+YEARS):
                age=max(0,year-p["opening"]+1)
                ramp=RAMP[age-1] if age else 0
                venue=round(p[f"{branch}_sites"]*ramp)
                original=p["original_requests_per_site"]*venue
                quality=p[f"{branch}_quality"]*(1-correlated_loss)
                passed=round(original*quality)
                distinct=round(passed*p["distinct_users_per_site_factor"])
                retention=0 if branch=="base" else p[f"{branch}_retention_effect"]
                trial_n=180 if branch=="central" else 260
                lower=retention-z*sqrt(2*1.3/(trial_n*.88))
                repeat=p[f"{branch}_repeat"]
                uptake=p[f"{branch}_uptake"]
                startup=round(p["prep"]/(p["opening"]-START)) if year<p["opening"] else 0
                fit=.92 if year>=robotics else 1
                install=round((max(0,venue-prior_sites)+.057*prior_sites)*p["install_cash"]*fit*cost)
                physical=round((venue*p["site_operating_cash"]+original*p["request_variable_cash"])*fit*cost)
                annual=round(p["annual_core"]*(.34+.66*ramp)) if age else 0
                short_sites=round(32*ramp) if case=="high_short_set_break_station" and p["family"]=="stringing" else 0
                short_overhead=round(4_800_000*(.35+.65*ramp)) if short_sites else 0
                short_direct=short_sites*21000
                short_receipts=short_sites*25500
                revenue=round(price*(venue*p["annual_readiness_fee"]+passed*p["receipt_per_completed"]))+short_receipts
                expense=startup+install+physical+annual+short_overhead+short_direct
                wc=round(.08*revenue)
                free=revenue-expense-(wc-prior_wc)
                cum+=free
                pv+=free/(1+RATE)**(year-START)
                peak=max(peak,-cum)
                prior_sites,prior_wc=venue,wc
                performance=(retention>=.30 and lower>0) if p["family"]=="coaching" else quality>=.90
                basic=venue>=12 and distinct>=1000 and repeat>=.25 and uptake>=.10 and performance
                yield dict(case=case,family=p["family"],year=year,operating_year=age,site_service_positions=venue,
                           eligible_venue_coverage=round(venue/p["us_addressable_venues"],6),original_service_attempts=original,
                           modeled_accepted=passed,modeled_distinct_amateur_users=distinct,scope_acceptance_target=round(quality,6),
                           uptake_given_offer_target=uptake,repeat_given_real_opportunity_target=repeat,
                           retained_effect_SD_target=retention,retained_effect_lower_planning_SD=round(lower,6),
                           simple_numeric_targets=basic,additional_short_pause_station_scope=short_sites,
                           short_pause_specialized_target_site_count_met=short_sites>=12,
                           projected_receipts=revenue,startup_cash=startup,installed_and_replaced=install,
                           staffed_support_and_resources=physical,central_opex=annual,short_clock_incremental_cost=short_overhead+short_direct,
                           total_outlay=expense,working_cash=wc,free_cash=free,cumulative_cash=cum,discounted_cash=round(pv),peak_capital=peak)


def portfolio(families):
    for case,*_ in SCENARIOS:
        for year in range(START,2029+YEARS):
            groups=[r for r in families if r["case"]==case and r["year"]==year]
            full=all(r["simple_numeric_targets"] for r in groups)
            yield dict(case=case,year=year,operating_year=max(0,year-2028),venue_family_contracts=sum(r["site_service_positions"] for r in groups),
                       basic_families_target_count=sum(r["simple_numeric_targets"] for r in groups),
                       all_five_point_targets=full,all_five_wider_point_targets=full and all(r["eligible_venue_coverage"]>=.10 for r in groups),
                       additional_short_pause_stations=sum(r["additional_short_pause_station_scope"] for r in groups),
                       total_receipts=sum(r["projected_receipts"] for r in groups),outlay=sum(r["total_outlay"] for r in groups),
                       free_cash=sum(r["free_cash"] for r in groups),npv_sum=sum(r["discounted_cash"] for r in groups),
                       sum_separately_financed_peaks=sum(r["peak_capital"] for r in groups))


def direct_market(inputs):
    for p in inputs:
        spending=p["annual_readiness_fee"]+p["receipt_per_completed"]*p["original_requests_per_site"]*.92
        us,ex=p["us_addressable_venues"],p["export_venues"]
        yield dict(family=p["family"],us_eligible_positions=us,global_eligible_positions=us+ex,
                   annual_us_TAM=round(us*spending),annual_global_TAM=round(spending*(us+ex*p["assumed_export_price_fraction"])))


def forecast():
    for case,joint,vid_coach,history,fast,both,reach,alternative in (
        ("low",.01804,.32514,.07396,.00603,.00026,.00225,.53892),
        ("central",.19502,.63853,.37434,.06776,.02114,.07098,.63563),
        ("high",.67507,.90418,.75925,.34181,.24640,.48098,.29425),
    ):
        yield dict(approved_case=case,all_five=joint,video_and_coaching=vid_coach,authorized_history=history,
                   quick_same_racket=fast,all_five_both_stronger=both,all_five_expanded_venue_reach=reach,ordered_hybrid=alternative)


def main():
    offers=load("offers.csv")
    rows=load("services.csv")
    detail=list(facilities(rows))
    combined=list(portfolio(detail))
    sales=list(commercial(offers))
    result=dict(offer_markets=list(market(offers)),direct_markets=list(direct_market(rows)),
                family_cash=detail,family_2036=[r for r in detail if r["year"]==TARGET],
                combined_cash=combined,combined_2036=[r for r in combined if r["year"]==TARGET],
                combined_year_10=[r for r in combined if r["operating_year"]==YEARS],
                commercial_cash=sales,commercial_2036=[r for r in sales if r["calendar_year"]==TARGET],
                commercial_year_10=[r for r in sales if r["operating_year"]==YEARS],
                retention_sensitivity=list(engineering.retention_comparison()),stringing_clocks=list(engineering.stringing_clock()),
                caddie_round_sensitivity=list(engineering.caddie_round()),approved_forecast=list(forecast()))
    for filename,rows in result.items():
        write_rows(HERE/"projections"/(filename+".csv"),rows)


if __name__=="__main__":
    main()
