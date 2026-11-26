"""Reproduce E-023 qualification metrics and year-by-year commercial ledgers."""

import csv
import json
from math import ceil, floor
from pathlib import Path
from statistics import NormalDist
import sys

ROOT = Path(__file__).resolve().parent
PROJECTIONS = ROOT / "projections"
sys.path.insert(0, str(ROOT.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

from custody import authority_boundaries, custody
from qualification import score

PARENT = ROOT.parent / "E-020-compact-whole-face-makeup" / "projections"
INPUT = json.loads((ROOT / "assumptions.json").read_text())


def indexed(file, fields):
    with (PARENT / file).open(newline="") as stream:
        return {tuple(row[k] for k in fields): row for row in csv.DictReader(stream)}


def upstream_cases():
    source = indexed("annual.csv", ("case", "offer", "year"))
    schedules = {}
    for case in {c["parent"] for c in INPUT["cases"].values()}:
        schedules[case] = {
            int(year): (int(row["us_ready_at_season_start"]), int(row["us_expected_repeat_users"]), int(row["foreign_installed_end"]))
            for (name, offer, year), row in source.items()
            if (name, offer) == (case, "five_second_compact")
        }
    return schedules


def limit_sales(term, offer, case, pipeline, eligible_upstream):
    """Retain accounts, apply the current eligible cap to new subscriptions and record failed demand."""
    accepted = [[], []]
    records = []
    active = [0, 0]
    for offset, candidates in enumerate(zip(*pipeline)):
        year = term["first_year"] + offset
        parent_year = min(year, max(eligible_upstream))
        parent_ready, parent_repeat, parent_export = eligible_upstream.get(parent_year, (0, 0, 0))
        caps = (
            min(offer["us_sam"], floor(parent_repeat * offer["us_parent_eligible_fraction"])),
            min(offer["export_sam"], floor(parent_export * offer["export_parent_eligible_fraction"])),
        )
        row = {
            "year": year,
            "parent_projection_year": parent_year,
            "parent_us_ready_start": parent_ready,
            "parent_us_expected_repeat_users": parent_repeat,
            "parent_foreign_installed_end": parent_export,
            "eligible_us_accounts": caps[0],
            "eligible_foreign_accounts": caps[1],
        }
        for region, index in (("us", 0), ("foreign", 1)):
            retained = round(active[index] * (1 - case["churn"]))
            if retained > caps[index]:
                raise ValueError("A falling coverage ceiling needs explicit contract loss assumptions.")
            new_accounts = min(candidates[index], caps[index] - retained)
            accepted[index].append(new_accounts)
            active[index] = retained + new_accounts
            row.update({f"{region}_new_requested": candidates[index], f"{region}_new_eligible": new_accounts,
                        f"{region}_active_end": active[index]})
        records.append(row)
    return accepted, records


def financial_tables():
    annual, summary, parent_records, markets = [], [], [], []
    schedules = upstream_cases()
    target_year = INPUT["target_year"]
    for name, offer in INPUT["offers"].items():
        first = offer["first_year"]
        term = {**INPUT["finance"], "first_year": first}
        target_offset = target_year - first + 1
        physical = offer.get("requires_exact", False)
        markets.append({
            "offer": name, "account_unit": offer["unit"], "broad_us_tam": offer["us_tam"],
            "long_run_us_sam": offer["us_sam"], "foreign_sam": offer["export_sam"],
            "mechanical_us_tam_at_central_fee": offer["us_tam"] * offer["annual_us_fee"],
            "mechanical_us_sam_at_central_fee": offer["us_sam"] * offer["annual_us_fee"],
            "central_annual_us_receipt": offer["annual_us_fee"], "annual_direct_cost": offer["annual_account_cost"],
            "new_account_onboarding": offer["acquisition_and_onboarding_cost"],
            "requires_exact_e020": physical,
        })
        for case_name, case in INPUT["cases"].items():
            if case_name == "late_exact_device" and not physical:
                continue
            target = offer.get("high_us_target") if case_name == "high" else None
            pipeline = plan_account_sales(offer, case, target_offset, active_target=target, robotics_delay=case_name == "robotics_delay")
            if case_name == "robotics_delay" and physical:
                schedule_name = "high_primary_launch_after_2036"
            else:
                schedule_name = case["parent"]
            no_go = False
            if physical:
                pipeline, records = limit_sales(term, offer, case, pipeline, schedules[schedule_name])
                parent_records.extend({"offer": name, "case": case_name, "parent_case": schedule_name, **r} for r in records)
                no_go = not any(pipeline[0])
            modeled = offer if not no_go else {**offer, "initial_investment": 0, "first_year_fixed_opex": 0}
            rows = list(simulate(term, modeled, case, *pipeline))
            annual.extend({"offer": name, "case": case_name, **r} for r in rows)
            selected = rows[target_offset - 1]
            last = rows[-1]
            summary.append({
                "offer": name, "case": case_name, "2036_decision_no_go": no_go,
                "2036_us_active": selected["us_active_end"], "2036_non_us_active": selected["non_us_active_end"],
                "2036_us_new": selected["new_us_accounts"], "2036_total_revenue": selected["revenue_us"] + selected["revenue_non_us"],
                "2036_cost_before_working_capital": selected["variable_cash_cost"] + selected["fixed_cash_opex"] + selected["ongoing_cash_capex"],
                "2036_before_tax_cash": selected["cash_flow_before_tax_debt"],
                "approved_initial_investment": round(modeled["initial_investment"] * case["cost_multiplier"]),
                "peak_cash_requirement": last["peak_cash_deficit"], "ten_year_npv": last["npv_including_year_zero"],
                "first_calendar_positive_cumulative_cash": next((r["calendar_year"] for r in rows if r["cumulative_cash_including_year_zero"] > 0), ""),
                "case_enters_exact_active_target": target or "",
            })
    return {"annual":annual,"summary":summary,"parent_capacity":parent_records,"markets":markets}


def planning_math():
    normal = NormalDist()
    delta = .10
    for discordance in (.15, .25, .40):
        n = ceil((discordance - delta ** 2) * (normal.inv_cdf(.975) + normal.inv_cdf(.80)) ** 2 / delta ** 2)
        yield {"kind":"preference_effective_pairs","input":discordance,"output":n,"unit":"independent pairs","assumption":"10-point effect, 80% power, two-sided 5%, per contrast"}
    for n in (120, 300, 600):
        yield {"kind":"zero_wrong_identity_events","input":n,"output":round(100 * (1 - .05 ** (1 / n)), 4),"unit":"upper percent","assumption":"one-sided 95%, mutually independent original attempts"}
    for correlation in (.05, .10, .20):
        yield {"kind":"effective_12_homes_24_contexts","input":correlation,"output":round(288/(1+23*correlation),2),"unit":"effective pairs","assumption":"equal home sizes, single ICC illustration"}


def source_worlds():
    for name, central, lower, upper, scope in (
        ("independent_digital",87.70,70.05,97.51,"Two independently funded digital tools, separate from a device"),
        ("exact_compact",2.30,.06,25.47,"Any verified exact E-020 launch"),
        ("same_paid_saved_physical",2.13,.04,24.99,"Original approved look physically retained"),
        ("same_paid_physical_and_persona",1.66,.02,23.32,"Original retained physical and helpful paired recommendation"),
        ("same_paid_physical_persona_and_custody",1.30,.01,21.81,"Additional independent holder-control gate"),
        ("ordered_local_alternative",.45,.014,1.63,"Same physical fallback only where persona gate fails"),
    ):
        yield {"source_event":name,"central_percent":central,"scenario_low_percent":lower,
               "scenario_high_percent":upper,"scope":scope}


def main():
    homes = indexed("home_gates.csv", ("case", "supplier", "home"))
    offers = indexed("offer_gates.csv", ("case", "supplier"))
    outcomes = score(homes, offers, custody)
    outcomes.update(financial_tables())
    outcomes.update(authority_boundaries=list(authority_boundaries()), sizing=list(planning_math()), worlds=list(source_worlds()))
    for name, rows in outcomes.items():
        write_rows(PROJECTIONS / f"{name}.csv", rows)


if __name__ == "__main__":
    main()
