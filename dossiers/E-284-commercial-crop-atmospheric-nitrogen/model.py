"""Replay multi-year nitrogen accounting, strict uptake and per-acre venture cash."""

from csv import DictReader
from itertools import product
from pathlib import Path
import runpy
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from acceptance import FieldBalance, strict_conventional, strict_host
from crop_contract import MarketYear, nitrogen_margin, paid_market
from contract_model import replay_annual_service_offers, write_rows

CROP=runpy.run_path(str(next(HERE.parent.glob("E-203*/model.py"))))
RAMP=(.015,.04,.09,.16,.27,.42,.60,.79,1,1.12)


def load(name):
    with (HERE/name).open(newline="") as source:
        return [{k:v if k in {"case","offer","target_column"} else float(v) for k,v in row.items()}
                for row in DictReader(source)]


def fixture(p, parent):
    line=CROP["portfolio_fixture"](parent)["nitrogen"]
    partial=CROP["observed_market"](parent,line)
    strict=tuple(MarketYear(year,line.lineage,98_800_000,int(p[f"strict_candidate_paid_{year}"]),True,
                            p["strict_margin_lower"]) for year in (2035,2036))
    complete=bool(p["balanced_to_following_year"])
    bounds={year:FieldBalance(p["strict_observed_n_lb"],p["offseason_mineral_lb"],p["all_reactive_lb"],150,
                              complete,complete,complete) for year in (2035,2036)}
    return line,partial,strict,bounds


def proof(cases, parents):
    for p,parent in zip(cases,parents):
        line, partial, strict, budgets=fixture(p,parent)
        credited=strict_host(line,strict,budgets)
        managed=tuple(MarketYear(year,"conventional-site-management",98_800_000,int(p[f"management_strict_{year}"]),True,None)
                      for year in (2035,2036))
        observed=bool(p["qualified_distinct_management_market"])
        managed_budget=FieldBalance(0,0,p["management_reactive_lb"],150,observed,observed,observed)
        matched=strict_conventional(managed,{2035:managed_budget,2036:managed_budget},p["management_yield_lower"],observed)
        yield dict(case=p["case"], exact_partial_parent=paid_market(line,partial),
                   near_total_parent=paid_market(line,partial,qualification=line.nitrogen_strong()),
                   all_paid_strict_both_years=credited, strict_market_and_economics=strict_host(line,strict,budgets,economic=True),
                   modeled_strict_2036_candidate_acres=int(p["strict_candidate_paid_2036"]),
                   management_service_acres=int(p["actual_management_paid_acres"]),
                   conventional_same_low_input_scope=matched, ordered_conventional_same_low_input_scope=not credited and matched)


def acre_metrics():
    for price, mode, loss in product((.35,.55,.85),("partial","strict"),(0,2,6)):
        cutoff=4_940_000
        saved_lbs, premium=(37.5,14) if mode=="partial" else (150,54)
        amount=nitrogen_margin(premium,price,saved_lbs,4.5,-loss)
        yield dict(mode=mode,n_price=price,marketable_yield_loss_bu=loss,baseline_saved_lbs=saved_lbs,
                   savings_tons_if_at_5pct=round(cutoff*saved_lbs/2000,2),
                   modeled_direct_annual_per_acre=round(amount,2),
                   aggregate_direct_grower_effect_at_5pct=round(amount*cutoff))


def cash(cases, delayed=False, adverse=False):
    for p in cases:
        for pathway,acres,target_share,base_fee,base_unit,initial,opex,us_market,world_market in (
            ("strict_candidate_license",p["strict_candidate_paid_2036"],p["strict_vendor_share"],54,27,32_000_000,7_300_000,24_000_000,87_000_000),
            ("verified_management_bundle",p["actual_management_paid_acres"],p["management_vendor_share"],23,11,13_000_000,3_400_000,51_000_000,186_000_000),
        ):
            signed=npv=-initial
            peak=initial
            for year,ramp in enumerate(RAMP,2028):
                count=round(acres*target_share*ramp*(.61 if adverse else 1))
                if pathway.startswith("strict") and year<2033:
                    count=0
                offshore=round(.38*count) if year>=2034 else 0
                robotic=p["case"]=="high" and year>=2034+3*delayed
                fee=base_fee*(.83 if adverse else 1)
                variable=(count+offshore)*(base_unit-(2.3 if robotic else 0))*(1.16 if adverse else 1)
                revenue=fee*(count+.86*offshore)
                renewal=.07*revenue
                fixed=opex*1.02**(year-2028)
                cashflow=revenue-renewal-variable-fixed
                signed+=cashflow
                npv+=cashflow/1.12**(year-2027)
                peak=max(peak,-signed)
                yield dict(case=p["case"],pathway=pathway,year=year,robotics_delay=delayed,stress=adverse,
                           usa_tam=us_market*base_fee,global_tam=round((us_market+.86*(world_market-us_market))*base_fee),
                           paid_us_acres=count,paid_export_acres=offshore,revenue=round(revenue),variable_cash=round(variable),
                           audited_seed_and_lot_reinvestment=round(renewal),fixed_cash=round(fixed),cash_flow=round(cashflow),
                           present_value_cash=round(npv),peak_financing=round(peak))


if __name__=="__main__":
    out=Path(sys.argv[1]) if len(sys.argv)>1 else HERE/"projections"
    cases=load("cases.csv")
    write_rows(out/"strict_audit.csv",list(proof(cases,CROP["load"]("cases.csv"))))
    write_rows(out/"saved_n_and_grower_cash.csv",list(acre_metrics()))
    financials=list(cash(cases))+list(cash(cases[-1:],delayed=True))+list(cash(cases[-1:],delayed=True,adverse=True))
    write_rows(out/"per_acre_vendor_cash.csv",financials)
    replay_annual_service_offers(load("offers.csv"),cases,out)
