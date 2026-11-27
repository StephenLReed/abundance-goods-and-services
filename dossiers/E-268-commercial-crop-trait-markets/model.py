"""Replay paid planting, native trait license economics and unsubsidized grower margin."""

from csv import DictReader
from pathlib import Path
import runpy
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import replay_annual_service_offers, write_rows
from crop_contract import blight_margin, drought_margin, nitrogen_margin, paid_market

CROP = runpy.run_path(str(next(HERE.parent.glob("E-203*/model.py"))))
RAMP=(.012,.034,.072,.14,.23,.38,.55,.73,1,1.14)


def load(name):
    with (HERE/name).open(newline="") as f:
        return [{k:v if k in {"case","offer","target_column","trait"} else float(v) for k,v in row.items()}
                for row in DictReader(f)]


def proof(fixture_cases):
    for p in fixture_cases:
        fields=CROP["portfolio_fixture"](p)
        traits={k:paid_market(line,CROP["observed_market"](p,line)) for k,line in fields.items()}
        viable={k:paid_market(line,CROP["observed_market"](p,line),economics=True) for k,line in fields.items()}
        yield dict(case=p["case"],**{f"{k}_paid_and_field":v for k,v in traits.items()},
                   **{f"{k}_margin":v for k,v in viable.items()},
                   any_markets=any(traits.values()), all_three=all(traits.values()),
                   at_least_one_with_economics=any(viable.values()), all_with_economics=all(viable.values()))


def illustrative_grower(cases):
    for p in cases:
        grain=p["ordinary_corn_price_per_bu"]
        n_price=p["nitrogen_price_per_lb"]
        for adverse in (False,True):
            yield dict(case=p["case"], input_and_grade_downside=adverse,
                       partial_nitrogen_usd_per_acre=round(nitrogen_margin(14,n_price*(.75 if adverse else 1),37.5,
                                                                         grain,-2 if adverse else -.3,1.5),2),
                       drought_usd_per_acre=round(drought_margin(16,grain,p["average_qualified_stress_share"]*(.70 if adverse else 1),
                                                                 6.5,2.0 if adverse else .5),2),
                       late_blight_usd_per_acre=round(blight_margin(45,p["potato_price_per_cwt"],-2 if adverse else 4,
                                                                   21 if adverse else 42,2.5),2))


def commercial(cases, fields, offers, delay=False, downside=False):
    for p,scope in zip(cases,fields):
        field=CROP["portfolio_fixture"](scope)
        for o in offers:
            kind=o["trait"]
            approximate_installed_capex=o["seed_program_initial_investment"]
            cumulative=npv=-approximate_installed_capex
            peak=-cumulative
            plant_market=CROP["observed_market"](scope,field[kind])
            portfolio_qualified = paid_market(field[kind], plant_market)
            for year,rate in enumerate(RAMP,2028):
                signal_acres=plant_market[0].covered_paid_acres_lower_bound if year==2035 else plant_market[1].covered_paid_acres_lower_bound*rate
                n_us=round(signal_acres*p["vendor_fraction_of_observed_qualifying_sales"]*(.70 if downside else 1))
                n_export=round(n_us*p["export_ratio"]) if year>=2033 else 0
                fee=o["incremental_price"]*(.88 if downside else 1)
                robotics=p["case"]=="high" and year>=2034+3*delay
                unit=o["base_cost_per_acre"]+o["multiplier_and_delivery_per_acre"]-(o["late_robot_saving_per_acre"] if robotics else 0)
                cost=(n_us+n_export)*unit*(1.12 if downside else 1)
                revenue=(n_us+.88*n_export)*fee
                fixed=o["annual_fixed_opex"]*(1.02**(year-2028))
                program_reinvestment=.09*revenue
                flow=revenue-cost-fixed-program_reinvestment
                cumulative+=flow
                npv+=flow/1.12**(year-2027)
                peak=max(peak,-cumulative)
                yield dict(case=p["case"],trait=kind,year=year,physical_delay=delay,downside=downside,
                           us_category_tam=round(o["us_eligible_acres"]*o["incremental_price"]),
                           global_category_tam=round((o["us_eligible_acres"]+.88*o["export_eligible_acres"])*o["incremental_price"]),
                           conditionally_audited_2035_36_market=portfolio_qualified, vendor_paid_us_acres=n_us,vendor_paid_export_acres=n_export,sales=round(revenue),variable_cost=round(cost),
                           annual_fixed=round(fixed),retained_program_reinvestment=round(program_reinvestment),cash_flow=round(flow),
                           peak_financing_before_debt=round(peak),npv=round(npv))


if __name__=="__main__":
    out=Path(sys.argv[1]) if len(sys.argv)>1 else HERE/"projections"
    cases=load("cases.csv")
    technical_cases=CROP["load"]("cases.csv")
    offers=load("seed_economics.csv")
    write_rows(out/"market_qualification.csv",list(proof(technical_cases)))
    write_rows(out/"grower_economics.csv",list(illustrative_grower(cases)))
    rows=list(commercial(cases,technical_cases,offers))+list(commercial(cases[-1:],technical_cases[-1:],offers,delay=True))
    rows+=list(commercial(cases,technical_cases,offers,delay=True,downside=True))
    write_rows(out/"paid_seed_royalty_cash.csv",rows)
    replay_annual_service_offers(load("offers.csv"),cases,out)
