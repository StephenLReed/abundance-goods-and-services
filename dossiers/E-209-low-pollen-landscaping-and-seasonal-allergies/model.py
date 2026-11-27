"""Replay independent pollen gates, mature source accounting and funding scale."""

from csv import DictReader
from dataclasses import replace
from itertools import product
from pathlib import Path
import sys

from acceptance import YEARS, MetroYear, NationalYear, local, national, repeated_metros

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows


def load(name):
    with (HERE / name).open(newline="") as stream:
        return [{k: v if k in {"case", "offer", "target_column"} else float(v) for k, v in row.items()}
                for row in DictReader(stream)]


def qualification(cases):
    for c in cases:
        sites = tuple(MetroYear(year, f"metro-{i}", f"op-{i}", f"region-{i}", c["source_lower"], .025,
                                True, True, 10, 12, c["exposure_lower"], c["symptom_lower"], True,
                                c["mature_area"], c["adult_scope_per_metro"])
                      for year, i in product(YEARS, range(int(c["metros"]))))
        field = local(sites, MetroYear.clinical)
        health = tuple(NationalYear(y, .18, c["seasonal_active_burden"], c["seasonal_burden_upper"],
                                    c["national_attributed_lower"], c["case"] == "high", c["nhis_upper"]) for y in YEARS)
        mature = repeated_metros(sites, MetroYear.mature)
        mature_gate = field and len(mature) >= 5 and sum(m.us_adult_share for m in mature) >= .10
        national_gate = national(health)
        personal_alternative = tuple(replace(row, exposure_reduction_lower=.45,
                                             clinical_symptom_days_reduction_lower=c["personal_symptom_lower"])
                                     for row in sites)
        personal_gate = local(personal_alternative, lambda m: m.comparable_exposure_and_causal_comparison
                              and min(m.comparison_clusters, m.treated_clusters) >= 2
                              and m.clinical_symptom_days_reduction_lower >= .20)
        yield dict(case=c["case"], paid_low_emitting=local(sites, MetroYear.source),
                   local_exposure=local(sites, MetroYear.exposure), local_causal=field,
                   mature_area_and_metro_scale=mature_gate, national_clinical=national_gate,
                   national_with_metro_network=national_gate and mature_gate,
                   nhis_parallel=national_gate and all(row.nhis_comparable_upper < .05 for row in health),
                   ordered_personal_exposure_alternative=not field and personal_gate,
                   planned_annual_normal_retirement_share=c["annual_turnover"],
                   normal_retirement_tenth_year_mature_share=round(.90 * (1 - (1 - c["annual_turnover"]) ** 7), 5))


def turnover():
    for annual, maturity_years, outside, emission_delta in product((.025, .04, .08, .12), (0, 3, 6), (.25, .50, .80), (.80, .90)):
        exposure = (1 - (1 - annual) ** (10 - maturity_years)) * .9 * outside * emission_delta
        yield dict(annual_source_replacement=annual, equivalent_maturation_lag=maturity_years,
                   participating_source_share=outside, qualified_replacement_share=.9,
                   target_emission_reduction=emission_delta, first_decade_ambient_reduction=round(exposure, 5),
                   illustrative_symptom_days_reduction=round(1 - (1 - exposure) ** .6, 5))


def national_cost():
    for share, climate_responsive, cut, cost, years in product((.32, .61, .94), (.5, .8, .96), (.8, .92), (6400, 12800), (8, 10)):
        target_area_acres = 2_800_000
        exposed = share * climate_responsive * cut
        modeled = .145 * (1 - exposed) ** .72
        acres = share * target_area_acres
        yield dict(mature_service_area_share=share, addressable_exposure_share=climate_responsive,
                   lower_stock_emission_share=cut, annual_era_replacement_if_zero_lag=round(1 - (1 - share) ** (1 / years), 5),
                   modeled_ambient_decrease=round(exposed, 5), simple_modeled_active_burden=round(modeled, 5),
                   nominal_area_acres=target_area_acres, replacement_acres=round(acres),
                   cost_per_equivalent_acre=cost, physical_program_cost=round(acres * cost),
                   years=years, annualized_physical_spend=round(acres * cost / years))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load("cases.csv")
    write_rows(out / "qualification.csv", list(qualification(cases)))
    write_rows(out / "source_turnover.csv", list(turnover()))
    write_rows(out / "national_backcast.csv", list(national_cost()))
    replay_annual_service_offers(load("offers.csv"), cases, out)
