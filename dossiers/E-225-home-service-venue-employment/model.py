"""Replay paid service migration, public observation and transition financing."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.06,.12,.20,.34,.47,.64,.79,.91,1,1.08)
from engineering import mixes, study_cost
SCENARIOS=(("base","base",.16,.94,1.09,1,False),("central","central",.115,1,1,1,False),
           ("adjacent_high","high",.095,1,.96,1,False),("slow_sales","central",.155,.94,1.10,.68,False),
           ("central_staffed","central",.115,1,1.05,1,True))


def value(key,raw):
    if key in {"case","offer","geography","lane"}:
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


def service(rows):
    for p in rows:
        min_completion=p["lowest_completion_relative_to_2025"]
        accepted=min_completion>=.90 and p["independent_access_quality_pass"]
        max_venue=max(p["2035_venue_hour_ratio"],p["2036_venue_hour_ratio"])
        max_total=max(p["2035_all_human_ratio"],p["2036_all_human_ratio"])
        sharp=accepted and max_venue<=.75 and p["lower_attributable_venue_fraction"]>=.50
        attendants=max(p["2035_venues_ratio"],p["2036_venues_ratio"])
        vals=dict(**p)
        yield dict(**vals,sharp_in_both_numeric=bool(sharp),
                   all_paid_human_in_both_numeric=bool(sharp and max_total<=.75 and p["lower_attributable_human_fraction"]>=.5),
                   near_both_numeric=bool(sharp and attendants<.1 and max_venue<.1
                                          and p["minimum_completed_unattended_per_original_demand"]>=.70),
                   hybrid_numeric=bool(accepted and p["minimum_paid_people_among_delivered"]>=.20
                                       and p["minimum_home_or_digital_among_delivered"]>=.05),
                   visits_reduced_25_screen=bool(accepted and p["lowest_original_visit_ratio"]<=.75
                                                 and p["minimum_home_or_digital_among_delivered"]>=.05))


def group(lanes):
    for case in dict.fromkeys(row["case"] for row in lanes):
        national=[r for r in lanes if r["geography"]=="national" and r["case"]==case]
        geo=[r for r in lanes if r["geography"]=="metro_reference" and r["case"]==case]
        assert len(national)==4
        sharp=sum(r["sharp_in_both_numeric"] for r in national)
        yield dict(case=case,sharp_lanes_national=sharp,all_four_sharp_numeric=sharp==4,
                   four_equivalent_paid_human_losses_numeric=all(r["all_paid_human_in_both_numeric"] for r in national),
                   near_all_four_numeric=all(r["near_both_numeric"] for r in national),
                   ordered_metro_numeric=(sharp<4 and len(geo)==4 and all(r["sharp_in_both_numeric"] for r in geo)),
                   ordered_hybrid_numeric=sharp<4 and all(r["hybrid_numeric"] for r in national))


def programmes(inputs):
    for p in inputs:
        prev_wc=0
        cash=npv=-p["capital_preparation"]
        peak=-cash
        for age,scale in enumerate(RAMP,1):
            y=2027+age
            venues=round(p["annual_distinct_venues_audited"]*scale)
            residents=round(p["annual_continuing_service_residents_observed"]*scale)
            trainees=round(p["training_positions_2036"]*scale)
            audit=round(venues*p["net_field_cost_per_venue"]*(.89 if y>=p["robotic_sampling_ready"] else 1))
            panel=residents*p["participant_panel_cost_per_resident"]
            pathway=trainees*p["cost_per_funded_training_position"]
            core=round(p["annual_data_and_admin"]*(.59+.41*scale))
            receipts=round(p["annual_public_funding"]*min(1,.04+.96*scale)
                           +p["sponsor_and_operator_funding"]*min(1,.01+.99*scale))
            outlay=audit+panel+pathway+core
            wc=round(outlay*.06)
            net=receipts-outlay+prev_wc-wc
            cash+=net
            npv+=net/(1+RATE)**age
            peak=max(peak,-cash)
            prev_wc=wc
            yield dict(case=p["case"],year=y,operating_year=age,original_venue_audit_capacity=venues,
                       resident_panels=residents,funded_training_positions=trainees,field_audit_outlay=audit,
                       resident_panel_cost=panel,worker_training_cost=pathway,admin_and_data=core,total_outlay=outlay,
                       public_and_sponsor_receipts=receipts,working_cash=wc,net=net,npv=round(npv),peak_capital=peak)


def forecast():
    rows=(("limited",.15796032,.10126144,.52805696,.13242624,.66907585,.00305556,.00037644,.04511429,.00000002,.81087895,.15156201,.00174793,.10126144),
          ("central",.31421560,.23179404,.69179404,.27593456,.84182806,.03083265,.00606597,.09405739,.00000376,.84133350,.28394078,.01126967,.23179404),
          ("strong_substitution",.62397024,.54660728,.89671104,.59342208,.96902437,.25170453,.10654610,.24555655,.00047605,.61266588,.43194322,.07410634,.54660728))
    for name,clinic,salon,bank,repair,any_lane,all_lanes,human,near_bank,near_all,hybrid,metro,near_hi,sharp_hi in rows:
        yield dict(case=name,clinics=clinic,salons=salon,bank=bank,repair=repair,any_sharp=any_lane,all_sharp=all_lanes,
                   all_human=human,near_bank=near_bank,near_all=near_all,ordered_hybrid=hybrid,ordered_metro=metro,
                   near_arbitrary_dependence_upper=near_hi,sharp_arbitrary_dependence_upper=sharp_hi)


def main():
    offers=load("offers.csv")
    sales=list(commercial(offers))
    lanes=list(service(load("metrics.csv")))
    program=list(programmes(load("programmes.csv")))
    outputs=dict(lanes_2035_2036=lanes,national_register=list(group(lanes)),programme_funding=program,
                 programme_2036=[r for r in program if r["year"]==TARGET],
                 programme_year_10=[r for r in program if r["operating_year"]==YEARS],
                 adjacent_cash=sales,adjacent_2036=[r for r in sales if r["calendar_year"]==TARGET],
                 adjacent_year_10=[r for r in sales if r["operating_year"]==YEARS],markets=list(markets(offers)),
                 labor_migration_grid=list(mixes()),study_unit_cost_screen=list(study_cost()),approved_forecast=list(forecast()))
    for file,rows in outputs.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
