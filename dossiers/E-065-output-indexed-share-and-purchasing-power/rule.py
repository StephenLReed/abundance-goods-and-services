"""Replay statutory GDP pools and actual, comparable payment windows."""

from math import ceil
from statistics import mean


def inherited(data):
    result = {}
    for key, details in data.items():
        result[key] = {**result.get(details.get("inherit"), {}), **details}
    return result


def fiscal_months(year):
    return [f"{year-1}-{m:02}" for m in (10, 11, 12)] + [f"{year}-{m:02}" for m in range(1, 10)]


def annual_windows(settings, case):
    """Treat all CPI and GDP observations as synthetic values on named releases."""
    outcome = []
    intended_citizens = settings["people_2036"]
    funded = intended_citizens + case.get("extra_people_2036", 0)
    indexed_people = intended_citizens if case.get("apply_original_citizen_share_to_pool") else funded
    anchor = settings["gdp_release_real_2036"]
    recipient_growth = 1 + settings["eligible_growth"]
    deflator_growth = 1 + settings["nominal_gdp_deflator_growth"]
    statutory_fraction = case["final_monthly_2025"] * settings["bridge_2026_per_2025"] * 12 * indexed_people / anchor
    growth = 1 + case["real_growth"]
    relative_cpi = case.get("relative_cpi")
    if relative_cpi is None:
        relative_cpi = growth / (recipient_growth * case["target_ratio_four_years"] ** .25) - 1
    for year in settings["case_years"]:
        years = year - 2036
        citizen_n = round(intended_citizens * recipient_growth ** years)
        n = round(funded * recipient_growth ** years)
        effective = year >= case["first_fy"]
        vintage_ok = not case.get("missing_gdp_rule_vintage")
        legal_gdp = case["rule"] == "gdp"
        deflator = deflator_growth ** years
        nominal_gdp = anchor * (growth * deflator_growth) ** years
        pool = nominal_gdp * statutory_fraction if legal_gdp and effective else 0
        payout_multiplier = case.get("formula_payment_multipliers", {}).get(str(year), 1)
        for j, month in enumerate(fiscal_months(year)):
            seasonal = 1 + (j - 5.5) * .001
            cpi = settings["bridge_2026_per_2025"] * (deflator_growth * (1 + relative_cpi)) ** years * seasonal
            if not effective or case["rule"] == "none":
                standard = 0
            elif legal_gdp:
                standard = round(pool * payout_multiplier / (n * 12), 2)
            else:
                standard = ceil(case["final_monthly_2025"] * cpi * 100) / 100
            bonus = case.get("final_temporary_bonus_2025", 0) * cpi if year == 2036 and j == 0 else 0
            rate = case["coverage"] if effective and month != case.get("missing_month") else 0
            citizen_paid = int(citizen_n * rate)
            all_paid = citizen_paid + int((n - citizen_n) * rate)
            outcome.append({
                "fiscal_year": year, "month": month, "reference_gdp_calendar_year": year - 2,
                "legal_reference_release": f"{year-1}-September-vintage" if vintage_ok and legal_gdp else "",
                "reference_nominal_gdp": round(nominal_gdp), "positive_statutory_gdp_fraction": round(statutory_fraction, 10) if legal_gdp else 0,
                "standard_pool_formula": round(pool), "funded_persons": n, "citizens_owed": citizen_n,
                "citizens_fully_paid": citizen_paid, "paid_all_funded_persons": all_paid,
                "full_receipt_rate": citizen_paid / citizen_n,
                "standard_nominal_monthly": standard, "cpi_ratio_from_2025": cpi,
                "standard_real_monthly_2025": standard / cpi,
                "one_time_bonus_nominal": round(bonus, 2),
                "settled_ordinary_benefit_cash": round(all_paid * standard),
            })
    return relative_cpi, outcome


def evaluate(case_name, case, settings, relative_cpi, months):
    needed = settings["coverage_required"]
    fy = {year: [r for r in months if r["fiscal_year"] == year] for year in settings["case_years"]}

    def comparable(year):
        return all(r["full_receipt_rate"] >= needed and r["standard_real_monthly_2025"] > 0 for r in fy[year])

    renewal = case.get("authority_through", "2037-09") >= "2037-09"
    final = renewal and comparable(2036) and min(r["standard_real_monthly_2025"] for r in fy[2036]) >= 100
    settled = {year: sum(r["settled_ordinary_benefit_cash"] for r in fy[year]) for year in (2035, 2036)}
    deviation = {}
    for year in (2035, 2036):
        pool = fy[year][0]["standard_pool_formula"]
        deviation[year] = (settled[year] / pool - 1) if pool else None
    rule_pass = (
        final and comparable(2035) and case["rule"] == "gdp" and not case.get("missing_gdp_rule_vintage")
        and all(x is not None and abs(x) <= .05 for x in deviation.values())
    )
    avg = {year: mean(r["standard_real_monthly_2025"] for r in fy[year]) for year in settings["case_years"]}

    def comparison(earlier):
        if final and all(comparable(year) for year in range(earlier, 2037)):
            return avg[2036] / avg[earlier]
        return None

    four = comparison(2032)
    double = four is not None and four >= 2
    return {
        "scenario": case_name, "final_universal_100": final, "prior_fy2035_coverage": comparable(2035),
        "renewal_through_september_2037": renewal,
        "reference_vintage_verified": case["rule"] == "gdp" and not case.get("missing_gdp_rule_vintage"),
        "fy2035_cash": settled[2035], "fy2036_cash": settled[2036],
        "fy2035_formula_deviation": "" if deviation[2035] is None else round(deviation[2035], 8),
        "fy2036_formula_deviation": "" if deviation[2036] is None else round(deviation[2036], 8),
        "cpi_relative_to_deflator_pa": round(relative_cpi, 8),
        "fy2032_mean_real_2025": round(avg[2032], 4), "fy2036_mean_real_2025": round(avg[2036], 4),
        "fy2036_minimum_real_2025": round(min(r["standard_real_monthly_2025"] for r in fy[2036]), 4),
        "real_ratio_three_years": round(comparison(2033), 6) if comparison(2033) is not None else "",
        "real_ratio_four_years": round(four, 6) if four is not None else "",
        "real_ratio_five_years": round(comparison(2031), 6) if comparison(2031) is not None else "",
        "reaches_1_8": four is not None and four >= 1.8, "broad_double": double,
        "operating_gdp_rule": rule_pass, "both": double and rule_pass,
    }


def basket_examples(settings):
    base = sum(r["base_dollars"] for r in settings["basket"]["components"])
    for name, field, payment in (
        ("ordinary_gdp", "ordinary_price_ratio", (1.045 / 1.003) ** 4),
        ("depicted_high", "high_price_ratio", (1.145 / 1.003) ** 4),
        ("depicted_with_access_adjustment", "reliable_access_price_ratio", (1.145 / 1.003) ** 4),
    ):
        total = sum(r["base_dollars"] * r[field] for r in settings["basket"]["components"])
        yield {
            "case": name, "original_basket_relative_cost": base, "updated_basket_relative_cost": total,
            "aggregate_price_unchanged_weights": round(total / base, 7),
            "real_payment_using_gdp_deflator": round(payment, 7), "buying_power_ratio_using_this_basket": round(payment * base / total, 7),
        }
