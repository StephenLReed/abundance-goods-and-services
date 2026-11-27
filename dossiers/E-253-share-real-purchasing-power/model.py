"""Replay broad monthly purchasing power, fiscal obligations and adjacent markets."""

from csv import DictReader
from pathlib import Path
from statistics import mean
import sys

from acceptance import FormulaYear, Month, score

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows

BRIDGE = 1.027


def load(name):
    with (HERE / name).open(newline="") as f:
        return [{k: v if k in {"case", "offer", "target_column"} else float(v) for k, v in row.items()}
                for row in DictReader(f)]


def payment(p, y):
    if y < p["first_year"]:
        return 0, 0
    return (round(p["final_people"] * (1 + p["population_growth"]) ** (y - 2036)),
            p["final_real_monthly_2025"] * (1 + p["annual_real_payment_growth"]) ** (y - 2036))


def evidence(p):
    months, years = [], []
    fraction = p["final_real_monthly_2025"] * BRIDGE * p["final_people"] * 12 / p["final_real_gdp_2026"]
    relative_price_drift = ((1 + p["annual_real_payment_growth"]) * (1 + p["population_growth"])
                            / (1 + p["real_gdp_growth"]))
    for year in range(2028, 2037):
        people, cash = payment(p, year)
        if not people:
            continue
        monthly_cpi = tuple(1.027 ** (year - 2025 + (month - 6.5) / 12) for month in range(1, 13))
        real_gdp = p["final_real_gdp_2026"] * (1 + p["real_gdp_growth"]) ** (year - 2036)
        gdp_deflator = mean(monthly_cpi) * relative_price_drift ** (year - 2036) / BRIDGE
        nominal_gdp = real_gdp * gdp_deflator
        if p["fixed_rule"]:
            cash = fraction * nominal_gdp / (12 * people * mean(monthly_cpi))
        original = [Month(year, month, cash * cpi, cpi, people, round(people * p["receipt_rate"]), True)
                    for month, cpi in enumerate(monthly_cpi, 1)]
        months.extend(original)
        if p["fixed_rule"]:
            years.append(FormulaYear(year, fraction, nominal_gdp, sum(m.scheduled_ordinary_cash * m.eligible_people for m in original),
                                     True, False))
    return months, years


def acceptance(cases):
    for p in cases:
        months, laws = evidence(p)
        universality = bool(p["universal"])
        primary = score(months, universality)
        _, initial = payment(p, 2032)
        _, final = payment(p, 2036)
        yield dict(case=p["case"], broad_1p8=primary, broad_2=score(months, universality, threshold=2),
                   strict_fixed_gdp_1p8=score(months, universality, laws, strict=True),
                   repeat_1p8=score(months, universality, repeat=True),
                   repeat_fixed_gdp_1p8=score(months, universality, laws, strict=True, repeat=True),
                   standard_2032_2025_dollars=round(initial, 4), standard_2036_2025_dollars=round(final, 4),
                   ratio_2036_to_2032=round(final / initial, 4) if initial else "")


def funding(cases, delayed=False, downside=False):
    for p in cases:
        cumulative = discounted = 0
        for year in range(int(p["first_year"]), int(p["first_year"]) + 10):
            people, cash = payment(p, year)
            outlay = 12 * cash * BRIDGE * people
            settlement = .41 * 12 * people
            platform = (1_450_000_000 if p["universal"] else 36_000_000) if year == p["first_year"] else 0
            audit = (19_600_000 if not people else 63_000_000) + .0006 * people * (
                30 if p["case"] == "high" and year >= 2034 + 3 * delayed else 43)
            appropriation_growth = .09 if p["case"] == "high" else .02
            appropriation = p["appropriation_2036"] * ((1 + appropriation_growth) ** (year - 2036))
            if downside and p["case"] == "high":
                appropriation *= 645 / 870
            total = outlay + settlement + platform + audit
            gap = total - appropriation
            cumulative += gap
            discounted += gap / 1.04 ** (year - p["first_year"] + 1)
            yield dict(case=p["case"], year=year, physical_delay=delayed, funding_downside=downside, covered_people=people,
                       real_monthly_payment_2026=round(cash * BRIDGE, 2), gross_cash=round(outlay),
                       settlement=round(settlement), price_and_availability_validation=round(audit),
                       launch_capex=platform, full_program_cost=round(total), appropriated_hypothesis=round(appropriation),
                       signed_gap=round(gap), cumulative_signed_gap=round(cumulative), discounted_signed_gap=round(discounted))


def basket():
    for change in (-.10, -.20, -.30, -.50):
        for attention in (.25, .40, .60, .80):
            for lag in (0, 1):
                quantities = attention * (1 + change)**4 + (1 - attention) * (.6 * 1.02**4 + .4 * 1.05**4)
                output_gain = (1.045 / 1.004)**(4 - lag)
                yield dict(scalable_relative_price_yearly=change, initial_scalable_spend_fraction=attention,
                           effective_growth_year_lag=lag, reference_fixed_checkout_cost=round(quantities, 5),
                           real_output_per_recipient_factor=round(output_gain, 5),
                           buying_power_in_matched_checkout_basket=round(output_gain / quantities, 5))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load("cases.csv")
    write_rows(out / "qualification.csv", list(acceptance(cases)))
    write_rows(out / "matched_basket.csv", list(basket()))
    write_rows(out / "annual_fiscal.csv", list(funding(cases)) + list(funding([cases[-1]], delayed=True))
               + list(funding([cases[-1]], delayed=True, downside=True)))
    replay_annual_service_offers(load("offers.csv"), [cases[0] | {"case": "base"}, cases[1] | {"case": "central"}, cases[-1]], out)
