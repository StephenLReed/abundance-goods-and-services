#!/usr/bin/env python3
"""Reproduce the cohort cash simulation, exact gates and ten-year funding plans."""

import json
from datetime import date
from pathlib import Path
import sys

from fiscal import ASSET_CLASSES, END, ORIGINAL_TAX_YEARS, FilingYear, FiscalReceipt, deflator_fixture, evaluate, fixture_scores

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def scenarios(settings):
    compound = {}
    for name, raw in settings["scenarios"].items():
        case = {**compound.get(raw.get("inherit"), {}), **raw}
        if "owner_target_share" in case:
            count = round(settings["original_owners_planning"] * case["owner_target_share"])
            case.update(first_filers=count, second_filers=count)
        compound[name] = case
    return compound


def actions(settings, case, path, term):
    start = case["first_tax_year"]
    end = settings["last_year"]
    last_active = case.get("disabled_from_end_of_year", end)
    wealth = case["original_wealth"]
    owner_capacity = settings["original_owners_planning"]
    loss_carry = {kind: 0 for kind in ASSET_CLASSES}
    for year in range(start, min(last_active, end) + 1):
        index = year - start
        phase = min(1, index)
        private_original = round(wealth * case["private_share"])
        original = {"quoted": wealth - private_original, "illiquid": private_original}
        coverage = {"quoted": case["quoted_coverage"][phase], "illiquid": case["illiquid_coverage"][phase]}
        assessed = {k: round(original[k] * coverage[k]) for k in ASSET_CLASSES}
        if path == "tradable_first":
            assessed["illiquid"] = 0
        filers = (case["first_filers"] if index == 0 else
                  min(owner_capacity, round(case["second_filers"] * (1 + max(0, index - 1) * .032))))
        filing = FilingYear(year, filers, wealth, private_original, assessed["quoted"], assessed["illiquid"])
        price_return = case["returns"][min(index, len(case["returns"]) - 1)]
        yield filing, None
        for kind, base in assessed.items():
            if not base:
                continue
            accrued = round(base * price_return)
            offset = min(max(0, accrued), loss_carry[kind])
            loss_carry[kind] += max(0, -accrued) - offset
            taxable = max(0, accrued - offset)
            prior = 0
            if path == "realization_reform":
                taxable = round(taxable * settings["civil_administration"]["baseline_cash_eligible_share_realization"])
                prior = round(taxable * term["prior_law_effective_rate"])
            gross = round(taxable * term["rate"])
            credits = round(gross * case["credits_rate"])
            while_due = gross - credits
            deferred = round(while_due * case["hardship_fraction"])
            scheduled = while_due - deferred
            yield filing, {
                "tax_year": year, "class_origin": kind,
                "cash_class": kind if path != "realization_reform" else "realized",
                "original_class_exposure": original[kind], "verified_class_exposure": base,
                "market_price_return": price_return, "accrued_year_gain": accrued, "loss_offset": offset,
                "closing_loss_carry": loss_carry[kind], "taxable_amount": taxable,
                "gross_assigned": gross, "credits_at_assessment": credits,
                "assigned_after_credits": while_due, "hardship_pending_beyond_schedule": deferred,
                "scheduled_after_hardship": scheduled, "prior_law_cash_assigned": prior,
            }
        wealth = round(wealth * (1 + price_return))


def settle(cases, term, stop):
    receipts = []
    installments = term["installments"]
    for assessed in cases:
        gross_share, gross_remainder = divmod(
            round(assessed["scheduled_after_hardship"] * term["collection_fraction"]), installments
        )
        prior_share, prior_remainder = divmod(assessed["prior_law_cash_assigned"], installments)
        for payment_num in range(installments):
            year = assessed["tax_year"] + term["payment_lag"] + payment_num
            if year > stop:
                continue
            gross = gross_share + (payment_num < gross_remainder)
            refund = round(gross * term["refund_fraction"])
            prior = prior_share + (payment_num < prior_remainder)
            identity = f"{assessed['tax_year']}-{assessed['class_origin']}-installment-{payment_num + 1}"
            receipts.append(FiscalReceipt(identity, assessed["tax_year"], date(year, 5, 1), assessed["cash_class"], gross, refund, prior_law_cash=prior))
    return receipts


def spending(settings, term, case, universe, receipts, path):
    intake = {r.tax_year: r for r in universe}
    costs = settings["civil_administration"]
    retained = []
    for year in range(settings["first_year"], settings["last_year"] + 1):
        index = year - settings["first_year"]
        proposed = term["startup"] * (.3, .4, .3)[index] if index < 3 else 0
        is_operating = year in intake
        field_unit = term["robotic_field_per_filer"] if year >= case["robots_year"] else term["manual_field_per_filer"]
        volume = intake[year].unique_filers if is_operating else 0
        filed_appeals = round(volume * costs["annual_challenge_rate"])
        fixed = term["full_fixed_opex"] if is_operating else term["design_opex"]
        growing_fixed = fixed * (1 + costs["fixed_cost_growth_real"]) ** index
        variable = volume * (term["valuation_cost_per_filer"] + field_unit) + filed_appeals * costs["appeal_cost"]
        operating = (growing_fixed + variable) * case["cost_multiplier"]
        capex = (proposed + (term["annual_capex"] if is_operating else 0)) * case["cost_multiplier"]
        in_year = [r for r in receipts if r.posting.year == year]
        scoped = [r for r in in_year if r.tax_year in ORIGINAL_TAX_YEARS]
        gross_posted = sum(r.gross_posted for r in in_year)
        refunds = sum(r.refunds for r in in_year)
        prior_law = sum(r.prior_law_cash for r in in_year)
        increment = gross_posted - refunds - prior_law
        funding_base = max(0, increment)
        earmark = round(funding_base * case["health_earmark"]) if path == "broad_accrual" else 0
        qualified_disbursement = round(earmark * case["health_execution"])
        attributable_disbursement = round(
            max(0, sum(r.net for r in scoped)) * case["health_earmark"] * case["health_execution"]
        ) if path == "broad_accrual" else 0
        retained.append({
            "calendar_year": year, "tax_filers_original_for_current_year": volume,
            "assessments_disputed": filed_appeals, "receipts_gross": gross_posted, "posted_refunds": refunds,
            "prelaw_counterfactual_cash": prior_law, "program_incremental_net_cash": increment,
            "original_2034_35_receipts_net": sum(r.net for r in scoped),
            "health_earmark": earmark, "national_health_additional_disbursement": qualified_disbursement,
            "national_health_additional_disbursement_from_original_cohorts": attributable_disbursement,
            "administrative_cash_cost": round(operating + capex),
            "administrative_funding_requested": round(operating * (1 + settings["operating_reserve"]) + capex),
            "administrative_capex": round(capex), "robotics_operating": year >= case["robots_year"],
            "illustrative_balance_after_program_cost_and_health": increment - qualified_disbursement - round(operating + capex),
        })
    return retained


def fiscal_programs(settings):
    assessed, ledger, annual, summary = [], [], [], []
    for path, rates in settings["variants"].items():
        for name, case in scenarios(settings).items():
            prefix = {"variant": path, "scenario": name}
            pairs = list(actions(settings, case, path, rates))
            universe = [f for f, action in pairs if action is None]
            amounts = [action for _, action in pairs if action is not None]
            receipts = settle(amounts, {**rates, **case}, case.get("disabled_from_end_of_year", settings["last_year"]))
            years = spending(settings, rates, case, universe, receipts, path)
            funding = sum(y["national_health_additional_disbursement_from_original_cohorts"] for y in years if y["calendar_year"] <= END.year)
            operative = case["first_tax_year"] <= 2034 and "disabled_from_end_of_year" not in case
            gates = evaluate(path, case["law_year"], rates["rate"], operative, universe, receipts, funding)
            score = next(y for y in years if y["calendar_year"] == END.year)
            summary.append({
                **prefix, **gates, "calendar_2036_net_increment": score["program_incremental_net_cash"],
                "health_disbursement_calendar_2036": score["national_health_additional_disbursement"],
                "administrative_cost_2036": score["administrative_cash_cost"],
                "administrative_funding_requested_2036": score["administrative_funding_requested"],
                "2036_share_of_illustrative_health_budget": round(
                    score["national_health_additional_disbursement"] / settings["civil_administration"]["health_disbursement_denominator_example"], 6
                ),
                "ten_year_net_increment": sum(y["program_incremental_net_cash"] for y in years),
                "ten_year_admin_cash": sum(y["administrative_cash_cost"] for y in years),
                "ten_year_funding_request": sum(y["administrative_funding_requested"] for y in years),
                "pv_administration": round(sum(y["administrative_cash_cost"] / (1 + settings["real_rate"]) ** i for i, y in enumerate(years, 1))),
            })
            assessed.extend({**prefix, **item} for item in amounts)
            ledger.extend({**prefix, **vars(r), "net_posted": r.net} for r in receipts)
            annual.extend({**prefix, **row} for row in years)
    return assessed, ledger, annual, summary


def commercial(settings):
    term, offer = settings["term"], settings["offer"]
    target = END.year - term["first_year"] + 1
    annual, summary = [], []
    for name, case in settings["cases"].items():
        high = settings["high_target_accounts"] if name == "depicted_high" else None
        us, exports = plan_account_sales(offer, case, target, active_target=high, robotics_delay=name == "robotics_delay")
        years = list(simulate(term, offer, case, us, exports))
        now, last = years[target - 1], years[-1]
        annual.extend({"scenario": name, **y} for y in years)
        summary.append({
            "scenario": name, "us_active_2036": now["us_active_end"], "export_active_2036": now["non_us_active_end"],
            "revenue_2036": now["revenue_us"] + now["revenue_non_us"], "cash_2036": now["cash_flow_before_tax_debt"],
            "npv_10_years": last["npv_including_year_zero"], "peak_cash_deficit": last["peak_cash_deficit"],
        })
    return annual, summary


def main():
    settings = json.loads((HERE / "assumptions.json").read_text())
    cohorts, ledger, annual, summary = fiscal_programs(settings)
    vendor_annual, vendor_summary = commercial(settings["vendor"])
    for name, rows in {
        "assessed_tax_cohorts": cohorts, "fiscal_posting_ledger": ledger, "annual_fiscal": annual, "fiscal_summary": summary,
        "gates_fixture": list(fixture_scores()), "deflator_fixture": list(deflator_fixture()),
        "vendor_annual": vendor_annual, "vendor_summary": vendor_summary,
    }.items():
        write_rows(HERE / "projections" / f"{name}.csv", rows)
    print("Passing broad operating cases:", ", ".join(
        r["scenario"] for r in summary if r["variant"] == "broad_accrual" and r["broad_collection"]
    ))


if __name__ == "__main__":
    main()
