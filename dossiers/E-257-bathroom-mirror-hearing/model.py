"""Replay home hearing first results, acoustic feasibility and economics."""

from csv import DictReader
from dataclasses import replace
from datetime import date
from math import log10
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.025,.065,.125,.205,.305,.450,.620,.815,1,1.17)
sys.path.insert(0,str(next(HERE.parent.glob("E-256-*"))))
from acceptance import Validation, qualifying_offerings, synthetic
from acoustic_acceptance import ACOUSTIC_PROBES, AcousticOffering, HearingValidation, qualified, same_mirrors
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


def hearing(p, provider, scope):
    if scope == "paired":
        hits=p[f"clinical_hits_{provider}"]
        negatives=140-p[f"specific_misses_{provider}"]
    elif scope == "room":
        hits,negatives=p["room_hits"],p["room_true_clear"]
    elif scope == "no_worn":
        hits,negatives=80,110
    else:
        hits,negatives=114,131
    invalid=2
    misses=2
    results=Validation((hits,120-hits-invalid,invalid),(140-negatives-invalid,negatives,invalid),(misses,misses,1))
    return HearingValidation(results,scope,frozen_language_and_cutoff=True)


def fixtures(p, scope, operator):
    letter=operator[-1]
    primary=scope=="paired"
    timely=p[f"timely_{letter}"] if primary else 19
    routes=p[f"paired_route_{letter}"] if primary else 28
    validation=hearing(p,letter,scope)
    operations=replace(synthetic(operator,scope,validation.original_results,3 if letter=="a" else 2,timely,routes),
                       validated=validation)
    serials=tuple((h.identifier,"serial-"+h.identifier) for h in operations.homes)
    return AcousticOffering(operations,validation,ACOUSTIC_PROBES,
                            scope in {"paired","no_worn","room"},scope!="room",
                            scope in {"paired","portable","supervised"},True,serials,scope=="room")


def proof(p):
    start=date(2036,9,1)
    programs={scope:tuple(fixtures(p,scope,letter if scope=="paired" else scope+letter) for letter in ("a","b"))
              for scope in ("paired","no_worn","room","portable","supervised")}
    results={kind:qualified(offering,kind,start) for kind,offering in programs.items()}
    strong=Validation((116,2,2),(3,135,2),(2,2,0))
    incomplete=Validation((105,12,3),(10,126,4),(2,2,1))
    around_eyes=strong if p["case"]=="high" else incomplete
    eyes=tuple(synthetic(operator,"mirror",around_eyes,3 if operator=="a" else 2,19,29)
              for operator in ("a","b"))
    independent_vision=qualifying_offerings(eyes,"mirror",start)
    serials=tuple((o.operator,h.identifier,"serial-"+h.identifier) for o in eyes for h in o.homes)
    same=same_mirrors(results["paired"],independent_vision,start,serials)
    priority=("paired","portable","supervised")
    return dict(case=p["case"],**{kind:bool(answer) for kind,answer in results.items()},
                matched_same_home_both=len(same),same_fixture_both=bool(same),
                separate_program_both=bool(results["paired"] and independent_vision),
                broader_audiology=False,
                ordered=next((k for k in priority if results[k]),"none"))


def adoption(cases):
    ramp=(.007,.018,.036,.075,.145,.25,.45,.70,1,1.29)
    for p in cases:
        previous=0
        base=p["equipped_or_suitable"]*p["attach_conversion"]*p["active_90d"]
        for year,scale in enumerate(ramp,2028):
            active=min(p["homes"],round(base*scale))
            installed=min(p["homes"],round(active/p["active_90d"]))
            new=installed-round(.95*previous)
            yield dict(case=p["case"],year=year,us_homes=p["homes"],paid_or_bundled_installations=installed,
                       active_requests_90d=active,new_and_replacement= new,
                       reach=active/p["homes"],sites_at_high_goal=round(p["high_target"]/(p["attach_conversion"]*p["active_90d"])),
                       two_ear_accessories_needed=round(new*1.08))
            previous=installed


def referral(cases, stock):
    for p in cases:
        count=next(x["active_requests_90d"] for x in stock if x["case"]==p["case"] and x["year"]==TARGET)
        valid=p["noise_pass"]*p["fit_given_noise"]*p["session_given_both"]
        for prevalence in (.08,.14,.25):
            positives=count*valid*prevalence
            true=positives*p["sensitivity"]
            false=count*valid*(1-prevalence)*(1-p["specificity"])
            invalid=count*(1-valid)
            needs=true+false+invalid
            yield dict(case=p["case"],reference_prevalence=prevalence,active_90d=count,valid_first_fraction=valid,
                       confirmed_referral=round(true),false_referral=round(false),
                       valid_positive_misses=round(positives-true),invalid=round(invalid),
                       patient_contacts=round(needs),used_assessments=round(needs*p["booking_take_up"]),
                       bookable_daily_slots=round(needs*.90/(.85*65)),
                       whole_cohort_sensitivity_if_independent_missingness=valid*p["sensitivity"])


def acoustic():
    for distance in (.5,.75,1,1.25,1.5):
        yield dict(distance_m=distance,free_field_level_vs_point_5_m_db=20*log10(.5/distance),
                   purely_geometric_difference_between_1_and_1_15_m=20*log10(1.15),
                   simulated_signal_to_noise_unisolated=2,simulated_signal_to_noise_at_15_db_noise_only_attenuation=17)


def devices():
    economics = (("paired_transducer_and_coupler",129,39,13,9,14),
                 ("portable_calibrated_kit",179,57,20,12,21),
                 ("room_speech_firmware_and_service",58,0,0,5,16))
    for name,price,bom,calibration,warranty,fulfillment in economics:
        yield dict(device=name,net_price=price,bill_of_materials=bom,factory_calibration=calibration,
                   field_warranty=warranty,fulfillment=fulfillment,unit_cash_cost=bom+calibration+warranty+fulfillment)


def hardware_cash(stock):
    paired=next(devices())
    share={"base":.041,"central":.092,"high":.182}
    multipliers={"base":1.13,"central":1,"high":.88}
    for p in stock:
        age=p["year"]-2028
        choice=p["case"]
        units=round(p["two_ear_accessories_needed"]*share[choice])
        revenue=units*paired["net_price"]
        direct=round(units*paired["unit_cash_cost"]*multipliers[choice])
        fixed=round(2150000*1.027**age)
        capex=round(990000*1.019**age+units*2.9)
        yield dict(case=choice,year=p["year"],seller_us_paired_units=units,hardware_revenue=revenue,
                   manufacturing_cost=direct,fixed_cost=fixed,capex=capex,
                   cash_before_working_capital_tax_debt=revenue-direct-fixed-capex)


def clinical_metrics(cases):
    for p in cases:
        for scope in ("paired","no_worn","room","portable","supervised"):
            for provider in ("a","b"):
                v = hearing(p,provider,scope)
                yield dict(case=p["case"],scope=scope,provider=provider,design_pass=v.passes(scope),
                           **v.original_results.metrics())


def forecasts():
    rows=(("low",.1024,.0038,.2431,.0011,.0271,.0111,.3637,.0258),
          ("central",.2849,.0229,.4449,.0084,.147,.0913,.6101,.1009),
          ("high",.6100,.1353,.7128,.0634,.4877,.3938,.6476,.2276))
    for name,paired,no_worn,room,broad,separate,same,portable,clinic in rows:
        yield dict(source_case=name,mirror_paired=paired,mirror_no_worn=no_worn,room_binaural=room,
                   broader_audiology=broad,separate_program_intersection=separate,same_mirror=same,
                   ordered_portable=portable,ordered_supervised=clinic)


def main():
    cases=load("cases.csv")
    offers=load("offers.csv")
    stock=list(adoption(cases))
    cash=list(commercial(offers))
    results=dict(qualification_2036=[proof(x) for x in cases],adoption=stock,referral=list(referral(cases,stock)),
                 acoustics=list(acoustic()),clinical_accuracy=list(clinical_metrics(cases)),
                 unit_hardware=list(devices()),hardware_cash=list(hardware_cash(stock)),approved_forecast=list(forecasts()),
                 market=list(markets(offers)),commercial_cash=cash,
                 commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS])
    for name,rows in results.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__ == "__main__":
    main()
