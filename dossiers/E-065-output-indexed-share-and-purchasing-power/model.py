#!/usr/bin/env python3
"""Run the Share rule, historical replay and public or private financial models."""

import csv
import json
import sys
from math import log
from pathlib import Path
from statistics import mean

from rule import annual_windows, basket_examples, evaluate, inherited

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def annual_fiscal(settings, monthly):
    plans = settings["public"]
    bridge = settings["bridge_2026_per_2025"]
    n0 = settings["people_2036"]
    early = {}
    for case in ("ordinary_gdp_if_enacted", "depicted_high"):
        for year in range(2031, 2037):
            months = [r for r in monthly if r["scenario"] == case and r["fiscal_year"] == year]
            early[case, year] = sum(r["standard_nominal_monthly"] * r["funded_persons"] / r["cpi_ratio_from_2025"] * bridge for r in months)
    annual, summary = [], []
    for name, plan in inherited(plans["plans"]).items():
        path = plan["rule"]
        starting = {"none": 9999, "cpi": 2036, "fund": 2036, "gdp": 2031, "high_gdp": 2031}[path]
        original_fund = plan.get("fund_initial", 0)
        fund = original_fund
        forecasts = []
        for i in range(2036 - plans["first_year"] + plans["years"]):
            year = plans["first_year"] + i
            if year >= starting:
                eligible = round(n0 * (1 + settings["eligible_growth"]) ** (year - 2036))
                payout = plan["monthly_2025"] * bridge * 12 * eligible
                if path in ("gdp", "high_gdp"):
                    if year <= 2036:
                        baseline = "ordinary_gdp_if_enacted" if path == "gdp" else "depicted_high"
                        payout = early[baseline, year]
                    else:
                        payout *= (1 + plan["paid_growth_after_2036"]) ** (year - 2036)
            else:
                eligible = payout = 0
            expenditure = plan["fixed"] * 1.02 ** i
            if eligible == 0 and path != "none":
                expenditure *= .26
            operations = plan["audit_unit"] * eligible * 12
            field_cost = plan["field_audit_volume"] * (30 if year >= plan["robot_year"] else 43)
            setup = plan["startup"] * (.55, .45)[i] if i < 2 else 0
            funding_needed = round(payout + expenditure + operations + setup + field_cost)
            drawn = round(fund * plan["fund_draw"]) if fund and eligible else 0
            if drawn:
                fund = fund * (1 + plan["fund_real_rate"]) - drawn
            elif fund:
                fund *= 1 + plan["fund_real_rate"]
            voted = round(plan["funded_new_revenue"] * (1.022 ** (year - 2036))) if eligible else 0
            residual = plan.get("residual_assessment", 0) if eligible and year >= 2036 else 0
            gap = funding_needed - drawn - voted - residual
            forecasts.append({
                "plan": name, "year": year, "funded_people": eligible, "cash_entitlement_2026": round(payout),
                "annual_public_funding_needed": funding_needed, "setup_cash": round(setup),
                "operations_clearance_cost": round(operations), "field_audit_cash": round(field_cost), "gross_revenue_source": voted,
                "residual_assessment_source": residual, "public_fund_draw": drawn, "end_fund_asset_stock": round(fund),
                "funding_gap": gap,
            })
        annual.extend(forecasts)
        chosen = next(y for y in forecasts if y["year"] == 2036)
        first_operating_year = plans["first_year"] if path == "none" else starting
        decade = [r for r in forecasts if first_operating_year <= r["year"] < first_operating_year + plans["years"]]
        summary.append({
            **chosen, "first_operating_year": first_operating_year,
            "required_fund_stock_if_fully_funded_from_draw": round(chosen["annual_public_funding_needed"] / .04),
            "predeployment_cost": sum(r["annual_public_funding_needed"] for r in forecasts if r["year"] < first_operating_year),
            "ten_year_total_appropriation": sum(r["annual_public_funding_needed"] for r in decade),
            "ten_year_total_gap": sum(r["funding_gap"] for r in decade),
            "ten_year_present_cost": round(sum(y["annual_public_funding_needed"]/(1 + plans["rate"])**j
                                              for j, y in enumerate(decade, 1))),
        })
    return annual, summary


def vendor(settings):
    term, offer = settings["term"], settings["offer"]
    annual, summary = [], []
    score = 2036 - term["first_year"] + 1
    for name, case in settings["cases"].items():
        us, abroad = plan_account_sales(
            offer, case, score, active_target=settings["high_target"] if name == "depicted_high" else None,
            robotics_delay=name == "robotics_delay",
        )
        rows = list(simulate(term, offer, case, us, abroad))
        annual.extend({"scenario": name, **r} for r in rows)
        active, end = rows[score-1], rows[-1]
        summary.append({
            "scenario": name, "us_active_2036": active["us_active_end"], "global_outside_us_2036": active["non_us_active_end"],
            "revenue_2036": active["revenue_us"] + active["revenue_non_us"],
            "cash_2036": active["cash_flow_before_tax_debt"], "ten_year_npv": end["npv_including_year_zero"],
            "peak_cash_deficit": end["peak_cash_deficit"],
        })
    return annual, summary


def historical_proxy():
    """Compare fixed-share proxies at a single frozen and revised historical vintage."""
    root = HERE / "data"
    with (root / "bea_annual.csv").open() as stream:
        bea = {int(r["year"]): r for r in csv.DictReader(stream)}
    with (root / "bls_monthly.csv").open() as stream:
        cpi = list(csv.DictReader(stream))
    for field in ("all_items_cpi_u", "all_services_cpi_u", "video_audio_cpi_u"):
        proxy = {}
        for year, row in bea.items():
            vals = [float(x[field]) for x in cpi if int(x["date"][:4]) == year and x[field]]
            if len(vals) >= 11:
                proxy[year] = float(row["nominal_gdp_billions"]) / float(row["population_thousands"]) / mean(vals)
        longest = max(((proxy[y]/proxy[y-4], y) for y in proxy if y-4 in proxy))
        annual_rate = (proxy[max(proxy)]/proxy[min(proxy)])**(1/(max(proxy)-min(proxy))) - 1
        yield {
            "index": field, "first_calendar_year": min(proxy), "last_calendar_year": max(proxy),
            "endpoint_annual_growth": round(annual_rate, 6),
            "endpoint_growth_implied_doubling_years": round(log(2)/log(1 + annual_rate), 2),
            "largest_observed_four_year_ratio": round(longest[0], 6), "largest_observed_four_year_endpoint": longest[1],
            "last_year_price_observations": sum(int(x["date"][:4]) == max(proxy) and bool(x[field]) for x in cpi),
        }


def main():
    settings = json.loads((HERE / "assumptions.json").read_text())
    monthly, outcomes = [], []
    for name, item in inherited(settings["cases"]).items():
        relative, rows = annual_windows(settings, item)
        monthly.extend({"scenario": name, **r} for r in rows)
        outcomes.append(evaluate(name, item, settings, relative, rows))
    public_annual, public_summary = annual_fiscal(settings, monthly)
    vendor_annual, vendor_summary = vendor(settings["vendor"])
    for name, rows in {
        "fiscal_months": monthly, "rule_scores": outcomes, "discretionary_baskets": list(basket_examples(settings)),
        "public_annual": public_annual, "public_summary": public_summary,
        "vendor_annual": vendor_annual, "vendor_summary": vendor_summary,
        "historical_proxy": list(historical_proxy()),
    }.items():
        write_rows(HERE / "projections" / f"{name}.csv", rows)
    print("Passing both original gates:", ", ".join(r["scenario"] for r in outcomes if r["both"]))


if __name__ == "__main__":
    main()
