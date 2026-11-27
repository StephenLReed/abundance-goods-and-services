"""Replay vision accuracy, access, optical sensitivity, adoption and cash."""

from csv import DictReader
from datetime import date
from math import log10, radians, tan
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.025,.065,.125,.205,.305,.450,.620,.815,1,1.17)
from acceptance import Validation, qualifying_offerings, synthetic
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


def validation(p, provider):
    hits=p[f"{provider}_pos"]
    correct=p[f"{provider}_neg"]
    invalid=p[f"{provider}_invalid"]
    missing=p[f"{provider}_missing"]
    return Validation((hits,120-hits-invalid,invalid),(140-correct-invalid,correct,invalid),
                      (missing,missing,1))


def proof(p):
    start=date(2036,9,1)
    offers=tuple(synthetic(provider,"mirror",validation(p,provider),3 if provider=="a" else 2,
                           p[f"on_time_{provider}"],p[f"routes_{provider}"]) for provider in ("a","b"))
    greater=Validation((113,5,2),(3,134,3),(2,2,0))
    portable=tuple(synthetic("portable-"+provider,"portable",greater,3,19,27) for provider in ("a","b"))
    supervised=tuple(synthetic("supervised-"+provider,"supervised",greater,3,19,29) for provider in ("a","b"))
    mirror=bool(qualifying_offerings(offers,"mirror",start))
    mobile=bool(qualifying_offerings(portable,"portable",start))
    clinic=bool(qualifying_offerings(supervised,"supervised",start))
    return dict(case=p["case"],clinical_a=offers[0].validated.passes(),clinical_b=offers[1].validated.passes(),
                paid_mirror=mirror,paid_portable_comparator=mobile,supervised_comparator=clinic,
                ordered=("mirror" if mirror else "portable" if mobile else "supervised" if clinic else "none"),
                broader_population_evidence=False,specialist_modality_substitution_evidence=False,
                broader_exam_substitution_evidence=False)


def accuracy(cases):
    for p in cases:
        for provider in ("a","b"):
            yield dict(case=p["case"],provider=provider,**validation(p,provider).metrics())


def adoption(cases):
    ramp=(.005,.014,.031,.063,.13,.26,.44,.70,1,1.28)
    for p in cases:
        previous=0
        active=p["suitable_sites"]*p["adopt"]*p["quarterly_run"]
        for year,scale in enumerate(ramp,2028):
            quantity=min(p["eligible_homes"],round(active*scale))
            installed=min(p["eligible_homes"],round(quantity/p["quarterly_run"]))
            new=max(0,installed-round(previous*.96))
            yield dict(case=p["case"],year=year,occupied_us=p["homes"],suitable_sites=p["suitable_sites"],
                       installed_access_homes=installed,active_in_90_days=quantity,
                       active_household_fraction=quantity/p["homes"],new_installs_and_replacements=new,
                       room_suitability_needed_at_high_goal=round(p["high_goal"]/(p["adopt"]*p["quarterly_run"])),
                       one_percent_us=round(p["homes"]*.01))
            previous=installed


def referral_load(cases, stock):
    for p in cases:
        pop=next(x["active_in_90_days"] for x in stock if x["case"]==p["case"] and x["year"]==TARGET)
        for risk in (.02,p["prevalence"],.05):
            valid=p["valid_first"]
            actual_pos=valid*risk
            actual_neg=valid*(1-risk)
            true=actual_pos*p["sensitivity"]
            false=actual_neg*(1-p["specificity"])
            unresolved=1-valid
            routes=pop*(true+false+unresolved)
            appointments=routes*p["appointment_uptake"]
            yield dict(case=p["case"],prevalence=risk,screen_requests_in_90_days=pop,
                       true_positive=round(pop*true),conclusive_false_negative=round(pop*(actual_pos-true)),
                       false_positive=round(pop*false),unresolved=round(pop*unresolved),
                       predictive_value=true/(true+false),referral_contacts_90_days=round(routes),
                       appointments_used_90_days=round(appointments),
                       bookable_slots_per_service_day_at_65_days_and_85_percent_fill=round(routes*.9/(65*.85)),
                       booked_visit_equivalent_hours=round(appointments*.38))


def optical_limits():
    for meters in (.65,1.1,2,3.05):
        for ppi in (220,320,480):
            stroke=1000*meters*tan(radians(1/60))
            yield dict(distance_m=meters,display_ppi=ppi,stroke_mm=stroke,native_pixels_per_20_20_stroke=stroke*ppi/25.4,
                       logmar_at_10pct_short=log10(1/.9),logmar_at_10pct_long=log10(1/1.1))


def hardware():
    rows=(("portable_stand_or_print",89,27,13,7,9,0),("new_mirror_optical_module",459,149,60,24,36,116),
          ("folded_mirror_optics",749,277,84,38,67,185),("dedicated_specialty_instrument",4350,1680,540,220,455,630))
    for name,price,bom,factory,warranty,channel,installation in rows:
        direct=bom+factory+warranty+channel
        yield dict(offer=name,sale_price=price,bom=bom,manufacture_and_QA=factory,warranty=warranty,
                   channel_and_fulfillment=channel,installation_paid_to_partner=installation,
                   fully_installed_price=price+installation,contribution_before_fixed=price-direct)


def hardware_cash(stock):
    market = {offer["offer"]:offer for offer in hardware()}
    shares = {"base":.06,"central":.12,"high":.19}
    for p in stock:
        offer = market["new_mirror_optical_module"]
        years = p["year"]-2028
        units = round(p["new_installs_and_replacements"]*shares[p["case"]])
        cost_share = {"base":1.10,"central":1,"high":.88}[p["case"]]
        revenue = units*offer["sale_price"]
        variable = round(units*(offer["sale_price"]-offer["contribution_before_fixed"])*cost_share)
        fixed = round(6900000*1.028**years)
        comparison_capex = round(1800000*1.025**years+7*units)
        yield dict(case=p["case"],year=p["year"],us_mirror_units=units,
                   revenue=revenue,variable_cost=variable,fixed_cost=fixed,tooling_capex=comparison_capex,
                   channel_onsite_charges=units*offer["installation_paid_to_partner"],
                   cash_before_working_capital_tax_and_debt=revenue-variable-fixed-comparison_capex)


def forecasts():
    rows=(("low",.1222,.0288,.0201,.0175,.0015,.3519,.0431),
          ("central",.3031,.1141,.0855,.0635,.0091,.5337,.1519),
          ("high",.6033,.3803,.3029,.2553,.0486,.5725,.2598))
    for name,scope,age,reach,disease,exam,portable,supervised in rows:
        yield dict(source_case=name,mirror=scope,age_expansion=age,active_household_one_percent=reach,
                   device_disease=disease,broad_exam=exam,ordered_portable=portable,ordered_supervised=supervised)


def main():
    cases=load("cases.csv")
    offers=load("offers.csv")
    stock=list(adoption(cases))
    cash=list(commercial(offers))
    results=dict(qualification_2036=[proof(x) for x in cases],clinical_accuracy=list(accuracy(cases)),
                 adoption=stock,referral_load=list(referral_load(cases,stock)),optical_limits=list(optical_limits()),
                 unit_hardware=list(hardware()),hardware_cash=list(hardware_cash(stock)),market=list(markets(offers)),approved_forecast=list(forecasts()),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS])
    for name,rows in results.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__ == "__main__":
    main()
