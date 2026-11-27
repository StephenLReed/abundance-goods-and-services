"""Replay stressed-season evidence, normal-year drag and crop venture cash."""

from csv import DictReader
from itertools import product
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from acceptance import Cohort
from acre_finance import acre_cash
from contract_model import replay_annual_service_offers, write_rows
from crop_contract import paid_market

CROP=runpy.run_path(str(next(HERE.parent.glob("E-203*/model.py"))))
RAMP=(.016,.045,.097,.17,.28,.43,.60,.78,1,1.14)


def load(name):
    with (HERE/name).open(newline="") as f:
        return [{k:v if k in {"case","offer","target_column","acres_column"} else float(v) for k,v in r.items()}
                for r in DictReader(f)]


def fixture(p):
    return Cohort(21,3,int(p["d1"]),int(p["d2"]),True,True,True,p["pooled_yield_advantage"],
                  p["pooled_yield_lower"],p["pooled_margin"],p["pooled_margin_lower"],p["d2_margin_lower"])


def proof(cases, parents):
    for p, parent in zip(cases, parents):
        line=CROP["portfolio_fixture"](parent)["drought"]
        years=CROP["observed_market"](parent,line)
        original=paid_market(line,years)
        stricter=original and fixture(p).qualifies() and all(
            .1*y.all_us_planted_acres <= p[f"strict_candidate_{y.year}"] <= y.covered_paid_acres_lower_bound for y in years)
        # Separately observed management cohort and local water permissions in the scenario.
        managed=Cohort(24,3,8,8,bool(p["managed_lineage_match"]),True,True,.069,.015,18,4,1.1)
        alternate=(managed.qualifies() and all(p[f"managed_strict_{y.year}"] >= .1*y.all_us_planted_acres
                                                               for y in years))
        yield dict(case=p["case"], original_2035_36_5pct=original, adverse_economic_cohort=fixture(p).qualifies(),
                   strict_market_10pct=f"{p['strict_candidate_2036']/years[-1].all_us_planted_acres:.5f}",
                   qualified_full_drought_market=stricter, managed_matched_market=alternate,
                   ordered_managed=alternate and not stricter)


def price_sensitivity():
    for price,cost,loss in product((3.5,4.5,5.5),(10,14,20),(.8,1.85,3)):
        stress=128*.075*price-cost
        normal=-loss*price-cost
        threshold=-normal/(stress-normal)
        yield dict(real_grain_price=price,incremental_seed_cost=cost,normal_market_loss_bu=loss,
                   stress_cash_per_acre=round(stress,3),normal_cash_per_acre=round(normal,3),
                   stress_frequency_break_even=round(threshold,5),
                   expected_at_40pct_stress=round(.4*stress+.6*normal,3))


if __name__=="__main__":
    out=Path(sys.argv[1]) if len(sys.argv)>1 else HERE/"projections"
    cases=load("cases.csv")
    write_rows(out/"qualification.csv",list(proof(cases,CROP["load"]("cases.csv"))))
    write_rows(out/"grower_weather_and_price.csv",list(price_sensitivity()))
    write_rows(out/"crop_cash.csv",list(acre_cash(cases,load("per_acre.csv"),RAMP)))
    replay_annual_service_offers(load("offers.csv"),cases,out)
