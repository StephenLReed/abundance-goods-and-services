"""Reproduce original venue exposure cases and independent service accounts."""

from csv import DictReader
from pathlib import Path
import sys

from engineering import mist_grid

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

YEAR_ZERO, OPENING, TARGET, YEARS, RATE = 2027, 2029, 2036, 10, .12
STANDARD=(.04,.08,.14,.20,.33,.52,.79,1,1.04,1.08)
HIGH=(.04,.09,.16,.27,.40,.65,1,1,1.05,1.08)
SCENARIOS=(("base","base",.16,.94,1.09,1,False),("central","central",.115,1,1,1,False),
           ("adjacent_high","high",.095,1,.96,1,False),("slow_sales","central",.155,.94,1.10,.68,False),
           ("central_staffed","central",.115,1,1.05,1,True))


def value(key,raw):
    if key in {"case","market","offer"}:
        return raw
    if "|" in raw:
        return list(map(int,raw.split("|")))
    return float(raw) if "." in raw else int(raw)


def load(filename):
    with (HERE/filename).open(newline="") as file:
        return [{k:value(k,v) for k,v in row.items()} for row in DictReader(file)]


def venues(inputs):
    for p in inputs:
        old=old_wc=cumulative=pv=peak=0
        ramp=HIGH if p["case"].startswith(("high","depicted")) else STANDARD
        for year in range(YEAR_ZERO,OPENING+YEARS):
            age=max(0,year-OPENING+1)
            scale=ramp[age-1] if age else 0
            sites=round(p["target_sites"]*scale)
            opening=round(p["preparation"]/(OPENING-YEAR_ZERO)) if not age else 0
            capital=round((max(0,sites-old)+.04*old)*p["capital_per_site"]*(.93 if year>=p["robot_ready"] else 1))
            field=round(sites*p["annual_field_cost"]*(.92 if year>=p["robot_ready"] else 1))
            assurance=round(p["preparation"]*.16*(.4+.6*scale)) if age else 0
            water=sites*p["scheduled_hours"]*p["open_fraction"]*p["water_l_per_open_hour"]/1000
            utilities=round(water*4.9)
            public=sites*p["season_fee"]
            cofund=sites*p["annual_cofund"]
            receipts=public+cofund
            outlay=opening+capital+field+assurance+utilities
            wc=round(receipts*.065)
            free=receipts-outlay+old_wc-wc
            cumulative+=free
            pv+=free/(1+RATE)**(year-YEAR_ZERO)
            peak=max(peak,-cumulative)
            old,old_wc=sites,wc
            thermal=(sites>=3 and p["combined_wbgt_lower"]>=1.5 and p["baseline_burden"]>=.15
                     and p["adverse_relative_burden_lower"]>=.30)
            use=p["open_fraction"]>=.80 and p["outdoor_baseline_min"]>=10 and p["use_retention_lower"]>=.95
            integrated=bool(thermal and use and p["mist_parent_qualified"] and p["incremental_wbgt_lower"]>=.50)
            yield dict(case=p["case"],market=p["market"],year=year,operating_year=age,commissioned_positions=sites,
                       original_scheduled_hours=sites*p["scheduled_hours"],open_original_fraction=p["open_fraction"],
                       conservative_outdoor_retention=p["use_retention_lower"],water_m3=round(water,3),
                       ordinary_mist_numeric_target=integrated,worker_target=integrated and p["worker_burden_lower"]>=.25,
                       access_tail_target=integrated and p["access_tail_lower"]>=1,
                       fixed_numeric_target=thermal and use and p["case"]=="base_fixed",
                       public_receipts=public,cofund=cofund,receipts=receipts,prequalification=opening,capital=capital,
                       field=field,assurance=assurance,water_outlay=utilities,total_outlay=outlay,working_cash=wc,
                       free_cash=free,cumulative_cash=cumulative,real_discounted_cash=round(pv),peak_capital=peak)


def combined(rows):
    totals=("commissioned_positions","original_scheduled_hours","water_m3","receipts","total_outlay","free_cash",
            "real_discounted_cash","peak_capital")
    targets=("ordinary_mist_numeric_target","worker_target","access_tail_target","fixed_numeric_target")
    for case in dict.fromkeys(r["case"] for r in rows):
        for y in range(YEAR_ZERO,OPENING+YEARS):
            subset=[r for r in rows if r["case"]==case and r["year"]==y]
            yield dict(case=case,year=y,**{k:round(sum(r[k] for r in subset),3) for k in totals},
                       **{k:all(r[k] for r in subset) for k in targets})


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
    direct=(("active_venue_zone",7400,17400,26700,.81),("fixed_shade_service",14600,29500,12800,.81))
    adjacent=((p["offer"],p["us_buyers"],p["export_buyers"],p["annual_us_fee"],p["export_price_fraction"]) for p in offers)
    for name,us,ex,price,fx in (*direct,*adjacent):
        yield dict(offer=name,conditional_us_buyer_universe=us,conditional_global_buyer_universe=us+ex,
                   annual_us_tam=us*price,annual_global_tam=round((us+ex*fx)*price))


def forecast():
    values=(("low",.31548,.22469850,.10423647,.06913419,.03373810,.03235542,.70080277),
            ("central",.58752350,.51179359,.34291529,.28497761,.19091182,.18276298,.61568127),
            ("high",.833268,.79919076,.67574763,.62771183,.50425510,.48300792,.34782831))
    for case,parent,dry,both,ordinary,worker,tail,fixed in values:
        yield dict(case=case,parent_mist=parent,dry_within_parent=dry,both_wbgt=both,ordinary_service=ordinary,
                   worker=worker,upper_exposure=tail,fixed_ordered=fixed)


def main():
    inputs=load("offers.csv")
    local=list(venues(load("venues.csv")))
    pair=list(combined(local))
    sales=list(commercial(inputs))
    outputs=dict(venue_ledger=local,by_market_2036=[r for r in local if r["year"]==TARGET],
                 two_market_cash=pair,finance_2036=[r for r in pair if r["year"]==TARGET],
                 finance_year_10=[r for r in pair if r["year"]==OPENING+YEARS-1],
                 adjacent_cash=sales,adjacent_2036=[r for r in sales if r["calendar_year"]==TARGET],
                 adjacent_year_10=[r for r in sales if r["operating_year"]==YEARS],
                 markets=list(markets(inputs)),wbgt_grid=list(mist_grid()),approved_forecast=list(forecast()))
    for file,rows in outputs.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
