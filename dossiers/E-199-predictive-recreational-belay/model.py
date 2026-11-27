"""Replay independently qualified gym service and separate safety-assurance business."""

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
    if key in {"case","offer","family","tier"}:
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


def operating(rows):
    z=NormalDist().inv_cdf(.95)
    for p in rows:
        cum=pv=peak=old_sites=old_wc=0
        for year in range(START,p["opening"]+YEARS):
            age=max(0,year-p["opening"]+1)
            ramp=RAMP[age-1] if age else 0
            sites=round(p["sites"]*ramp)
            paid_scope=sites*p["original_approaches_site"]
            mechanical=round(paid_scope*p["mechanical_original_delivery_fraction"])
            requests=round(paid_scope*p["predictive_request_share"])
            predicted=round(paid_scope*p["accepted_predictive_approach_share"])
            field=p["lab_comparator_risk"]*(1-p["lab_relative_reduction"])
            base=p["lab_comparator_risk"]
            lower=base-field-z*sqrt(p["lab_variance_factor"]*(base*(1-base)+field*(1-field))/p["lab_original_per_arm"])
            sample=(p["held_out_positives"]>=200 and p["benign_complete"]>=2000
                    and p["positive_timely_recall"]>=.90 and p["unnecessary_benign_events"]<=.01)
            gate=(sites>=16 and p["operators"]>=2 and p["approved_active_safety_case"] and sample
                  and p["accepted_predictive_approach_share"]>=.75
                  and p["accepted_predictive_approach_share"]>=.9*p["predictive_request_share"]
                  and p["lab_relative_reduction"]>=.2 and lower>0)
            fit=.91 if year>=p["qualified_automation"] else 1
            prep=round(p["prep"]/(p["opening"]-START)) if year<p["opening"] else 0
            install=round((max(0,sites-old_sites)+.075*old_sites)*p["hardware_install"]*fit)
            field_ops=round(sites*p["yearly_site_service"]+paid_scope*p["staffed_attempt_cash"]*fit)
            central=round(p["clinical_and_calibration_overhead"]*(.35+.65*ramp)) if age else 0
            revenue=round(sites*p["readiness_fee"]+mechanical*p["per_mechanical_supported_use"])
            costs=prep+install+field_ops+central
            wc=round(.075*revenue)
            free=revenue-costs-(wc-old_wc)
            cum+=free
            pv+=free/(1+RATE)**(year-START)
            peak=max(peak,-cum)
            old_sites,old_wc=sites,wc
            yield dict(case=p["case"],year=year,operating_year=age,site_contracts=sites,original_approaches=paid_scope,
                       mechanical_protections=mechanical,predictive_requests_planning=requests,
                       paired_predictive_scope_ceiling_planning=predicted,physical_benefit_lower95_sensitivity=round(lower,6),
                       exact_indoor_numeric_target=bool(gate),wider_numeric_target=bool(gate and sites>=61),
                       explicit_marker_point_targets=bool(gate and p["independent_marker_complete"]>=.95 and p["early_vs_marker"]>=.9),
                       receipts=revenue,qualification_startup=prep,devices_install_replace=install,field_support=field_ops,
                       central_calibration_and_review=central,outlay=costs,working_cash=wc,free_cash=free,cumulative_cash=cum,
                       discounted_cash=round(pv),peak_financing=peak)


def direct_market():
    us,ex,fee=610,1580,97000
    yield dict(scope="contracted_recreational_protection_and_verification",us_eligible=us,global_eligible=us+ex,
               annual_US_TAM=us*fee,annual_global_TAM=round((us+.82*ex)*fee))


def approved():
    for name,reactive,predictive,benefit,full,lead,marker,reach,alternative in (
        ("low",.95710,.22340,.07914,.03007,.00571,.00397,.00777,.78902),
        ("central",.98310,.50515,.24906,.14298,.05806,.04004,.07501,.78736),
        ("high",.99774,.87426,.72714,.62279,.43722,.38172,.48126,.36583),
    ):
        yield dict(approved_case=name,ordinary_mechanical=reactive,prediction=predictive,independent_benefit=benefit,
                   indoor=full,lead=lead,observable_marker=marker,reach=reach,ordered_reactive=alternative)


def main():
    op=list(operating(load("deployment.csv")))
    offers=load("offers.csv")
    sales=list(commercial(offers))
    result=dict(offer_markets=list(market(offers)),direct_markets=list(direct_market()),programme_cash=op,
                programme_2036=[r for r in op if r["year"]==TARGET],
                programme_year_10=[r for r in op if r["operating_year"]==YEARS],
                commercial_cash=sales,commercial_2036=[r for r in sales if r["calendar_year"]==TARGET],
                commercial_year_10=[r for r in sales if r["operating_year"]==YEARS],
                observed_timing=list(engineering.audited_timing()),natural_exposure=list(engineering.observed_events()),
                lab_contrast=list(engineering.contrast_precision()),rare_failure_precision=list(engineering.rare_failures()),
                approved_forecast=list(approved()))
    for filename,rows in result.items():
        write_rows(HERE/"projections"/(filename+".csv"),rows)


if __name__=="__main__":
    main()
