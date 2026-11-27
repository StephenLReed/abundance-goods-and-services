"""Evaluate actual continuous monthly cash and comparable fiscal rules."""

from dataclasses import dataclass
from math import isfinite
from statistics import mean


@dataclass(frozen=True)
class Month:
    fiscal_year: int
    month_of_window: int
    scheduled_ordinary_cash: float
    cpi_u_relative_to_2025: float
    eligible_people: int
    full_spendable_payments_on_time: int
    verified_same_legal_population_and_program: bool


@dataclass(frozen=True)
class FormulaYear:
    fiscal_year: int
    fraction: float
    recognized_nominal_gdp: float
    observed_recognized_outlays: float
    verified_common_population_rule_and_gdp_vintage: bool
    permanent_external_increase: bool


def score(months, federal_universal_and_continuity_authority, formula_years=(), *, repeat=False, strict=False,
          lookback=4, threshold=1.8):
    if not federal_universal_and_continuity_authority or lookback not in (3, 4, 5) or repeat and lookback != 4:
        return False
    first = 2028 if repeat else 2036 - lookback
    years = set(range(first, 2037))
    retained = [m for m in months if m.fiscal_year in years]
    positions = {(m.fiscal_year, m.month_of_window) for m in retained}
    if len(positions) != len(retained) or positions != {(y, m) for y in years for m in range(1, 13)}:
        return False
    receipt_years = {2036, 2036 - lookback}
    if repeat:
        receipt_years.update(years)
    if any(not (m.verified_same_legal_population_and_program and m.eligible_people > 0
                and isfinite(m.scheduled_ordinary_cash) and m.scheduled_ordinary_cash > 0
                and isfinite(m.cpi_u_relative_to_2025) and m.cpi_u_relative_to_2025 > 0
                and 0 <= m.full_spendable_payments_on_time <= m.eligible_people
                and (m.fiscal_year not in receipt_years or m.full_spendable_payments_on_time >= .95 * m.eligible_people))
           for m in retained):
        return False

    def average(year):
        return mean(m.scheduled_ordinary_cash / m.cpi_u_relative_to_2025 for m in retained if m.fiscal_year == year)

    if average(2036) < 100 or average(2036) < threshold * average(2036 - lookback):
        return False
    if repeat and average(2032) < threshold * average(2028):
        return False
    if strict:
        rule = [year for year in formula_years if year.fiscal_year in years]
        if len(rule) != len(years) or {r.fiscal_year for r in rule} != years or len({r.fraction for r in rule}) != 1:
            return False
        if any(not (0 < r.fraction <= 1 and isfinite(r.recognized_nominal_gdp) and r.recognized_nominal_gdp > 0
                    and .95 <= r.observed_recognized_outlays / (r.fraction * r.recognized_nominal_gdp) <= 1.05
                    and r.verified_common_population_rule_and_gdp_vintage and not r.permanent_external_increase)
               for r in rule):
            return False
    return True
