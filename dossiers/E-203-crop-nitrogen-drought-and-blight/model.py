"""Replay independently established field results and distinct market adoption."""

from csv import DictReader
from itertools import product
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import replay_annual_service_offers, write_rows
from crop_contract import Evidence, MarketYear, blight_margin, drought_margin, nitrogen_margin, paid_market, same_maize_line

DENOMINATORS={"nitrogen":(98_800_000,98_800_000),"drought":(98_800_000,98_800_000),"late_blight":(902_000,902_000)}
PREFIX={"nitrogen":"n","drought":"d","late_blight":"b"}


def load(name):
    with (HERE/name).open(newline="") as source:
        return [{k:v if k in {"case","offer","target_column"} else float(v) for k,v in row.items()}
                for row in DictReader(source)]


def portfolio_fixture(p):
    cohort = dict(independently_managed_site_year_count=16, regions=3, seasons=4,
                  independently_matched_comparator_and_original_fields=True)
    nitrogen=Evidence("nitrogen","maize-n",**cohort,trait_point=p["n_frac"],trait_lower=.02,
                      normal_yield_lower_relative=p["n_yield_lower"], synthetic_n_cut=p["n_cut_purchased"],
                      reactive_n_cut=p["n_cut_total"], whole_plant_atmosphere_attribution_and_no_added_or_legacy_input=bool(p["n_line_field"]),
                      synthetics_and_conventional_mineral_n_zero_including_offseason=p["n_cut_purchased"]==1,
                      balanced_following_season_and_site_history_verified=bool(p["n_strong_balance"]),
                      attributable_to_plant_cells_independently_verified=bool(p["cell_confirmed"]))
    drought=Evidence("drought","maize-d",**cohort,trait_point=p["d_points"],trait_lower=.011,
                     normal_yield_lower_relative=p["d_yield_lower"],representative_matched_water_and_stage=True)
    blight=Evidence("late_blight","potato-b",**cohort,trait_point=p["b_points"],trait_lower=.14,
                    normal_yield_lower_relative=p["b_yield_lower"],matched_blight_peak_control=.27,
                    stipulated_disease_scope_and_independent_unselected_pressure=True,protected_grade_lower_difference=-.019)
    return {line.trait:line for line in (nitrogen,drought,blight)}


def observed_market(p,line, prefix=None):
    prefix=prefix or PREFIX[line.trait]
    return tuple(MarketYear(year,line.lineage,denominator,round(p[f"{prefix}_{year}_paid_m"]*1_000_000),True,
                            p[f"{PREFIX[line.trait]}_margin_lower"])
                 for year,denominator in zip((2035,2036),DENOMINATORS[line.trait]))


def proof(cases):
    for p in cases:
        evidence=portfolio_fixture(p)
        markets={k:paid_market(line,observed_market(p,line)) for k,line in evidence.items()}
        n=evidence["nitrogen"]
        companion=Evidence("nitrogen","companion-a",16,3,3,True,.12,.01,-.02,reactive_n_cut=p["n_companion_cut"],
                           separate_companion_input_attributed_noninferior=True)
        yield dict(case=p["case"],**{f"{k}_field":v.field() for k,v in evidence.items()},
                   **{f"{k}_two_year_5pct":v for k,v in markets.items()}, all_three=sum(markets.values())==3,
                   near_total_nitrogen_at_acreage=markets["nitrogen"] and n.nitrogen_strong(),
                   literal_crop_cells_verified_at_acreage=markets["nitrogen"] and n.nitrogen_strong(cell=True),
                   companion_input_distinct_at_acreage=paid_market(companion,observed_market(p,companion,"n_companion"),
                                                                   qualification=companion.input_alternative()),
                   same_line_all_three=same_maize_line(tuple(evidence.values()), observed_market(p,n), False, False))


def economics():
    for price,yield_delta in product((.35,.55,.85),(-3,0,3)):
        yield dict(trait="nitrogen", setting=f"{price:.2f} USD per pound", unit_effect=yield_delta,
                   grower_cash_per_acre=round(nitrogen_margin(14,price,37.5,4.5,yield_delta),2))
    for stress_frequency in (.28,.55,.70):
        yield dict(trait="drought",setting=f"{stress_frequency:.0%} moderate drought",unit_effect=6.5,
                   grower_cash_per_acre=round(drought_margin(16,4.5,stress_frequency,6.5),2))
    for avoided,cwt in product((0,30,90),(-4,0,6)):
        yield dict(trait="late_blight",setting=f"{avoided} USD covered protection",unit_effect=cwt,
                   grower_cash_per_acre=round(blight_margin(45,12,cwt,avoided),2))


if __name__=="__main__":
    out=Path(sys.argv[1]) if len(sys.argv)>1 else HERE/"projections"
    cases=load("cases.csv")
    write_rows(out/"qualification.csv",list(proof(cases)))
    write_rows(out/"grower_sensitivity.csv",list(economics()))
    replay_annual_service_offers(load("offers.csv"),cases,out)
