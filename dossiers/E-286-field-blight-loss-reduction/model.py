"""Replay matched delivery loss and seed and processor economics."""

from csv import DictReader
from itertools import product
from pathlib import Path
import runpy
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from acceptance import DeliveryComparison
from acre_finance import acre_cash
from contract_model import replay_annual_service_offers, write_rows
from crop_contract import MarketYear, paid_market

CROP=runpy.run_path(str(next(HERE.parent.glob("E-203*/model.py"))))
RAMP=(.022,.048,.095,.166,.26,.38,.58,.78,1,1.11)


def load(name):
    with (HERE/name).open(newline="") as f:
        return [{k:v if k in {"case","offer","acres_column","target_column"} else float(v) for k,v in r.items()}
                for r in DictReader(f)]


def fixture(p):
    return DeliveryComparison(int(p["site_years"]),3,True,True,True,p["original_control_loss"],p["candidate_loss"],
                              p["absolute_lower"],p["proportional_lower"],p["grade_lower"])


def proof(cases,parents):
    for p,orig in zip(cases,parents):
        line=CROP["portfolio_fixture"](orig)["late_blight"]
        original_years=CROP["observed_market"](orig,line)
        line_years=tuple(MarketYear(y.year,line.lineage,y.all_us_planted_acres,int(p[f"line_acres_{y.year}"]),True,None)
                         for y in original_years)
        same_scope=all(a.covered_paid_acres_lower_bound<=b.covered_paid_acres_lower_bound for a,b in zip(line_years,original_years))
        parent=paid_market(line,original_years)
        compared=fixture(p)
        primary=parent and same_scope and paid_market(line,line_years) and compared.qualifies()
        alt=DeliveryComparison(16,3,True,bool(p["alternative_independent"]),True,.084,.049,.007,.1,-.020)
        alt_market=alt.qualifies() and all(p[f"alternative_paid_{y.year}"] >= .05*y.all_us_planted_acres for y in original_years)
        yield dict(case=p["case"], original_national_2035_36=parent, measured_market_weight_pass=compared.qualifies(),
                   original_equal_protection_absolute_loss_reduction=round(compared.control_loss_share-compared.candidate_loss_share,5),
                   commercial_loss_reduction=primary, alternative_same_scope=alt_market, ordered_alternative=alt_market and not primary)


def grower():
    for acres, control, candidate, cost in product((45_100,48_000,115_000),(.04,.08,.12),(.02,.05,.08),(24,40,68)):
        saved_per_acre=440*(control-candidate)
        yield dict(acres=acres, original_potential_cwt_per_acre=440, control_loss=control,candidate_loss=candidate,
                   increased_saleable_cwt=round(saved_per_acre*acres),
                   cost_per_incremental_cwt=round(cost/saved_per_acre,2) if saved_per_acre>0 else "",
                   net_2026_cash_per_acre_at_12_per_cwt=round(saved_per_acre*12-cost,2))


if __name__=="__main__":
    out=Path(sys.argv[1]) if len(sys.argv)>1 else HERE/"projections"
    cases=load("cases.csv")
    write_rows(out/"qualification.csv",list(proof(cases,CROP["load"]("cases.csv"))))
    write_rows(out/"delivery_and_price.csv",list(grower()))
    write_rows(out/"crop_cash.csv",list(acre_cash(cases,load("per_acre.csv"),RAMP)))
    replay_annual_service_offers(load("offers.csv"),cases,out)
